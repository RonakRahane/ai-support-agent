"""Widget-like load generator: N concurrent visitors against the isolated API, split over P processes.

Each visitor behaves like packages/widget-core: a session handshake from the shop's origin, an SSE chat
turn, 3-4 follow-ups in the same conversation (carrying conversation_id) with reading time between them,
then a new visitor takes its place. A shed turn (503) is retried once after Retry-After, as the widget
does; so is a refused session start, after which the visitor pauses for reading time before trying again.
With --channels each conversation also holds the reply channel open, backing off and falling back
to 5 s polling like widget-core/transport/live.ts. Every request outcome is written as one JSON line.

Run with: uv run --no-project --with aiohttp --with uvloop python load.py --vus 2000 ...
"""

from __future__ import annotations

import argparse
import asyncio
import json
import multiprocessing
import os
import random
import time
import uuid
from pathlib import Path

HERE = Path(__file__).parent

QUESTIONS = [
    "What is your return window", "How long does standard shipping take", "Do you ship to Canada",
    "Which payment methods do you accept", "How long is the warranty", "Can I change my order",
    "How much does the Alpine Down Jacket cost", "What sizes does the Trail Runner shoe come in",
    "How big is the Summit Backpack", "When is your support team available",
    "How do I wash a down jacket", "How much is express shipping", "Do orders over 75 dollars ship free",
    "Can I cancel my order", "How do refunds work", "Do you ship to Australia",
]
FOLLOW_UPS = [
    "And how long do refunds take", "Is express shipping faster", "Can I pay with PayPal",
    "Do you ship to the United Kingdom", "Is the warranty 2 years", "What does international shipping cost",
]
OFF_TOPIC = ["Do you sell gift cards", "Can I book a fitting appointment", "Is there a loyalty programme"]
# Lead-ins of words the search ignores: wording varies (scores are cached by text) without changing the question.
LEAD_INS = ["so", "and", "could you", "would you", "if you can", "is it so that", "can you", "and if",
            "would it be", "and so", "is it that", "is there"]


def question(first: bool, rng: random.Random) -> str:
    if rng.random() < 0.06:
        base = rng.choice(OFF_TOPIC)
    else:
        base = rng.choice(QUESTIONS) if first else rng.choice(FOLLOW_UPS + QUESTIONS)
    if rng.random() < 0.6:
        lead = " ".join(rng.sample(LEAD_INS, rng.randint(1, 3)))
        base = f"{lead.capitalize()}, {base[0].lower()}{base[1:]}"
    return base + "?"


class Visitor:
    def __init__(self, gid: int, args, keys: dict, session, out: list, stop_at: float) -> None:
        self.gid, self.args, self.session, self.out, self.stop_at = gid, args, session, out, stop_at
        agent = keys["agents"][gid % len(keys["agents"])]
        self.key, self.origin = agent["key"], keys["origin"]
        self.rng = random.Random(gid * 7919 + int(time.time()))
        self.ip = f"10.{(gid >> 16) & 255}.{(gid >> 8) & 255}.{gid & 255}"
        self.token: str | None = None
        self.conversation_id: str | None = None
        self.cursor: str | None = None
        self.channel: asyncio.Task | None = None

    def log(self, **event) -> None:
        event["t"] = round(time.time(), 3)
        self.out.append(event)

    def headers(self, sse: bool = False) -> dict:
        h = {"Origin": self.origin, "X-Forwarded-For": self.ip}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        if sse:
            h["Accept"] = "text/event-stream"
        return h

    async def handshake(self, attempt: int) -> bool:
        visitor = uuid.uuid4().hex[:20]
        started = time.perf_counter()
        try:
            async with self.session.post(f"{self.args.base}/api/v1/public/session", headers=self.headers(),
                                         json={"key": self.key, "visitor": visitor}) as res:
                body = await res.json(content_type=None) if res.status == 200 else None
                self.log(kind="session", status=res.status, attempt=attempt,
                         ms=round((time.perf_counter() - started) * 1000))
                if res.status == 200 and body and body.get("token"):
                    self.token = body["token"]
                    return True
                retry = float(res.headers.get("Retry-After") or 5)
        except Exception as exc:  # noqa: BLE001 - every failure is a measured outcome
            self.log(kind="session", status=0, attempt=attempt, error=type(exc).__name__,
                     ms=round((time.perf_counter() - started) * 1000))
            retry = 5
        await asyncio.sleep(min(retry, max(0.0, self.stop_at - time.time())))
        return False

    async def chat(self, text: str) -> str:
        """One turn. Returns 'ok', 'busy', 'limited', 'expired' or 'error'."""
        for attempt in (1, 2):
            started = time.perf_counter()
            ttft = None
            first_text = None
            outcome = None
            meta = {}
            try:
                async with self.session.post(
                    f"{self.args.base}/api/v1/public/chat", headers=self.headers(sse=True),
                    json={"message": text, "conversation_id": self.conversation_id},
                ) as res:
                    if res.status == 503 and attempt == 1:
                        self.log(kind="chat", status=503, attempt=1, ms=round((time.perf_counter() - started) * 1000))
                        await asyncio.sleep(float(res.headers.get("Retry-After") or 5))
                        continue
                    if res.status != 200:
                        self.log(kind="chat", status=res.status, attempt=attempt,
                                 ms=round((time.perf_counter() - started) * 1000))
                        if res.status == 401:
                            return "expired"
                        if res.status == 429:
                            await asyncio.sleep(float(res.headers.get("Retry-After") or 10))
                            return "limited"
                        return "busy" if res.status == 503 else "error"
                    event = ""
                    async for raw in res.content:
                        line = raw.decode("utf-8", "replace").rstrip("\n")
                        if line.startswith("event:"):
                            event = line[6:].strip()
                            continue
                        if not line.startswith("data:"):
                            continue
                        if event in ("draft", "token") and first_text is None:
                            first_text = time.perf_counter() - started
                        if event == "token" and ttft is None:
                            ttft = time.perf_counter() - started
                        elif event == "metadata":
                            try:
                                meta = json.loads(line[5:])
                            except ValueError:
                                meta = {}
                        elif event in ("done", "error"):
                            # Read on to the end of the stream, as widget-core does, rather than hanging up.
                            outcome = event
                total = time.perf_counter() - started
                cid = meta.get("conversation_id")
                if cid:
                    self.conversation_id = cid
                self.log(kind="chat", status=200, attempt=attempt, end=outcome or "cut",
                         response_type=meta.get("response_type"), ttft=round(ttft, 3) if ttft else None,
                         first_text=round(first_text, 3) if first_text else None,
                         total=round(total, 3))
                return "ok" if outcome == "done" else "error"
            except Exception as exc:  # noqa: BLE001
                self.log(kind="chat", status=0, attempt=attempt, error=type(exc).__name__,
                         ms=round((time.perf_counter() - started) * 1000))
                return "error"
        return "busy"

    async def hold_channel(self) -> None:
        """widget-core openReplyChannel: stream, back off on failure, poll every 5 s after two failures."""
        failures = 0
        cid = self.conversation_id
        while time.time() < self.stop_at and cid == self.conversation_id:
            opened = time.time()
            try:
                query = f"?after={self.cursor}" if self.cursor else ""
                async with self.session.get(
                    f"{self.args.base}/api/v1/public/conversations/{cid}/messages/stream{query}",
                    headers=self.headers(sse=True), timeout=None,
                ) as res:
                    self.log(kind="channel", status=res.status)
                    if res.status != 200:
                        raise RuntimeError(res.status)
                    async for raw in res.content:
                        line = raw.decode("utf-8", "replace")
                        if line.startswith("event: busy") or line.startswith("event: error"):
                            failures += 1
                        if time.time() >= self.stop_at:
                            break
                if time.time() - opened >= 30:
                    failures = 0
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                failures += 1
            polling = failures >= 2
            if polling and time.time() < self.stop_at:
                started = time.perf_counter()
                try:
                    async with self.session.get(
                        f"{self.args.base}/api/v1/public/conversations/{cid}/messages", headers=self.headers(),
                    ) as res:
                        self.log(kind="poll", status=res.status, ms=round((time.perf_counter() - started) * 1000))
                except Exception as exc:  # noqa: BLE001
                    self.log(kind="poll", status=0, error=type(exc).__name__)
            delay = 5.0 if polling else (0.25 if failures == 0 else min(2 ** (failures - 1), 30))
            await asyncio.sleep(min(delay, max(0.0, self.stop_at - time.time())))

    async def run(self, start_delay: float) -> None:
        await asyncio.sleep(start_delay)
        while time.time() < self.stop_at:
            # A new visitor: fresh session and conversation, then 4-5 turns with reading time between them.
            self.token, self.conversation_id, self.cursor = None, None, None
            attempt = 0
            while time.time() < self.stop_at:
                attempt += 1
                if await self.handshake(attempt):
                    break
                if attempt % 2 == 0:
                    # After its one retry the widget shows "busier than usual"; the person tries again later.
                    await asyncio.sleep(min(self.rng.uniform(self.args.think_min, self.args.think_max),
                                            max(0.0, self.stop_at - time.time())))
            turns = self.rng.randint(4, 5)
            for turn in range(turns):
                if time.time() >= self.stop_at:
                    break
                result = await self.chat(question(turn == 0, self.rng))
                if result == "expired":
                    break
                if self.args.channels and self.conversation_id and self.channel is None:
                    self.channel = asyncio.create_task(self.hold_channel())
                await asyncio.sleep(self.rng.uniform(self.args.think_min, self.args.think_max))
            if self.channel:
                self.channel.cancel()
                self.channel = None


async def process_main(index: int, args, first_gid: int, count: int, start_at: float, stop_at: float) -> None:
    import aiohttp

    keys = json.loads((HERE / "keys.json").read_text())
    out: list = []
    connector = aiohttp.TCPConnector(limit=0, keepalive_timeout=30, enable_cleanup_closed=True)
    timeout = aiohttp.ClientTimeout(total=180, sock_connect=30)
    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        await asyncio.sleep(max(0.0, start_at - time.time()))
        visitors = [Visitor(first_gid + i, args, keys, session, out, stop_at) for i in range(count)]
        # Arrivals are spread evenly over the ramp, interleaved across processes.
        tasks = [asyncio.create_task(v.run(args.ramp * ((first_gid + i) / args.vus))) for i, v in enumerate(visitors)]
        await asyncio.wait(tasks, timeout=max(1.0, stop_at - time.time() + 200))
        for task in tasks:
            task.cancel()
    path = Path(args.out) / f"events_{index}.jsonl"
    with path.open("w") as handle:
        for event in out:
            handle.write(json.dumps(event) + "\n")


def child(index: int, args, first_gid: int, count: int, start_at: float, stop_at: float) -> None:
    try:
        import uvloop
        uvloop.install()
    except ImportError:
        pass
    asyncio.run(process_main(index, args, first_gid, count, start_at, stop_at))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vus", type=int, required=True)
    parser.add_argument("--procs", type=int, default=3)
    parser.add_argument("--ramp", type=float, default=60)
    parser.add_argument("--hold", type=float, default=150)
    parser.add_argument("--think-min", type=float, default=10)
    parser.add_argument("--think-max", type=float, default=25)
    parser.add_argument("--channels", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--base", default="http://127.0.0.1:8800")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    start_at = time.time() + 2
    stop_at = start_at + args.ramp + args.hold
    (Path(args.out) / "window.json").write_text(json.dumps({
        "vus": args.vus, "procs": args.procs, "ramp": args.ramp, "hold": args.hold, "channels": args.channels,
        "start": start_at, "hold_start": start_at + args.ramp, "stop": stop_at,
    }))
    share = [args.vus // args.procs + (1 if i < args.vus % args.procs else 0) for i in range(args.procs)]
    procs, first = [], 0
    for i, count in enumerate(share):
        p = multiprocessing.Process(target=child, args=(i, args, first, count, start_at, stop_at))
        p.start()
        procs.append(p)
        first += count
    print(f"load: {args.vus} visitors over {args.procs} processes, ramp {args.ramp}s, hold {args.hold}s, "
          f"channels {'on' if args.channels else 'off'} (pid {os.getpid()})", flush=True)
    for p in procs:
        p.join()
