"""Latency benchmark: 20 fixed widget questions in five classes against a running API, three runs each by default.

Reports p50/p95 per class, phase times, time to first status and database round trips per turn from the `done` event.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))

QUESTIONS: list[tuple[str, str]] = [
    ("greeting", "hi"),
    ("greeting", "hello there"),
    ("greeting", "good morning"),
    ("greeting", "hey team"),
    ("kb", "How long do I have to return an item?"),
    ("kb", "How much does standard shipping cost?"),
    ("kb", "Do you ship internationally?"),
    ("kb", "What payment methods do you accept?"),
    ("kb", "How long is the warranty on your products?"),
    ("kb", "Can I change my order after placing it?"),
    ("product", "How much is the Alpine Down Jacket?"),
    ("product", "What sizes does the Trail Runner shoe come in?"),
    ("product", "Is the Alpine Down Jacket waterproof?"),
    ("product", "What is the Summit Backpack made of?"),
    ("multi_part", "What is your return window, and do you ship internationally?"),
    ("multi_part", "How much is the Alpine Down Jacket and what is the warranty?"),
    ("multi_part", "Do you accept PayPal and how long does express shipping take?"),
    ("not_in_kb", "Do you offer gift wrapping?"),
    ("not_in_kb", "Can I book a fitting appointment?"),
    ("not_in_kb", "Do you have a loyalty rewards program?"),
]

EXPECTED = {"greeting": "greeting", "kb": "answer", "product": "answer", "multi_part": "answer", "not_in_kb": "escalate"}
CLASSES = tuple(EXPECTED)
PHASES = ("received", "preflight", "hydrate", "agent_loop", "verify", "persist")

_AFTER_RESPONSE = re.compile(r"chat after response: conversation=(\S+) statements=(\d+) round_trips=(\d+)")


@dataclass
class Turn:
    klass: str
    question: str
    run: int
    response_type: str = ""
    total_ms: float = 0.0
    first_status_ms: float | None = None
    first_draft_ms: float | None = None
    server_first_visible_ms: int | None = None
    phases: dict[str, int] = field(default_factory=dict)
    statements: int | None = None
    round_trips: int | None = None
    side_lane_round_trips: int | None = None
    statements_by_phase: dict[str, int] = field(default_factory=dict)
    after_statements: int | None = None
    after_round_trips: int | None = None
    proxy_round_trips: int | None = None
    proxy_after_round_trips: int | None = None
    conversation_id: str = ""
    citations: int = 0
    error: str = ""


def percentile(values: list[float], q: float) -> float | None:
    """Linear interpolation between closest ranks, as numpy's default."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


async def _session(client: httpx.AsyncClient, api: str, origin: str, key: str) -> str:
    response = await client.post(
        f"{api}/public/session", json={"key": key, "visitor": f"bench-{uuid.uuid4().hex[:16]}"},
        headers={"Origin": origin},
    )
    response.raise_for_status()
    return response.json()["token"]


async def _proxy_count(client: httpx.AsyncClient, fake: str | None, *, reset: bool = False) -> int | None:
    """Round trips the fake server's Postgres proxy forwarded: an independent check of the in-process counter."""
    if not fake:
        return None
    response = await (client.post if reset else client.get)(f"{fake}/_stats")
    return int(response.json()["pg_requests"])


async def _chat(client: httpx.AsyncClient, api: str, origin: str, token: str, turn: Turn,
                conversation_id: str | None = None, fake: str | None = None) -> None:
    headers = {"Origin": origin, "Authorization": f"Bearer {token}", "Accept": "text/event-stream"}
    body = {"message": turn.question, **({"conversation_id": conversation_id} if conversation_id else {})}
    started = time.perf_counter()
    event = ""
    async with client.stream("POST", f"{api}/public/chat", json=body, headers=headers, timeout=120) as response:
        if response.status_code != 200:
            turn.error = f"HTTP {response.status_code}: {(await response.aread())[:200]!r}"
            return
        async for line in response.aiter_lines():
            if line.startswith("event:"):
                event = line[6:].strip()
                continue
            if not line.startswith("data:"):
                continue
            data = json.loads(line[5:].strip())
            now = (time.perf_counter() - started) * 1000
            if event == "status" and turn.first_status_ms is None:
                turn.first_status_ms = now
            elif event == "draft" and turn.first_draft_ms is None:
                turn.first_draft_ms = now
            elif event == "token":
                turn.total_ms = now
                turn.proxy_round_trips = await _proxy_count(client, fake)
            elif event == "metadata":
                turn.response_type = data.get("response_type") or ""
                turn.conversation_id = data.get("conversation_id") or ""
                turn.citations = len(data.get("citations") or [])
            elif event == "done":
                _read_done(turn, data)
            elif event == "error":
                turn.error = str(data)


def _read_done(turn: Turn, data: dict) -> None:
    turn.server_first_visible_ms = data.get("first_visible_ms")
    for phase in data.get("phases") or []:
        if phase.get("phase") in PHASES:
            turn.phases.setdefault(phase["phase"], phase["at_ms"])
    database = data.get("db") or {}
    critical = database.get("critical_path") or {}
    turn.statements = critical.get("statements")
    turn.round_trips = critical.get("round_trips")
    turn.side_lane_round_trips = critical.get("side_lane_round_trips")
    turn.statements_by_phase = database.get("statements") or {}


async def run_turn(client, api, origin, key, klass, question, run, follow_up, fake=None, settle=0.3) -> Turn:
    turn = Turn(klass=klass, question=question, run=run)
    try:
        token = await _session(client, api, origin, key)
        conversation_id = None
        if follow_up:
            opener = Turn(klass="greeting", question="hi", run=run)
            await _chat(client, api, origin, token, opener)
            conversation_id = opener.conversation_id or None
            await asyncio.sleep(settle)
        await _proxy_count(client, fake, reset=True)
        await _chat(client, api, origin, token, turn, conversation_id, fake)
        await asyncio.sleep(settle)
        total = await _proxy_count(client, fake)
        if total is not None and turn.proxy_round_trips is not None:
            turn.proxy_after_round_trips = total - turn.proxy_round_trips
    except httpx.HTTPError as exc:
        turn.error = f"{type(exc).__name__}: {exc}"
    return turn


def attach_after_response(turns: list[Turn], server_log: Path) -> None:
    late = {m.group(1): (int(m.group(2)), int(m.group(3)))
            for m in _AFTER_RESPONSE.finditer(server_log.read_text(errors="replace"))}
    for turn in turns:
        if turn.conversation_id in late:
            turn.after_statements, turn.after_round_trips = late[turn.conversation_id]


def summarise(turns: list[Turn]) -> dict:
    report: dict = {}
    for klass in (*CLASSES, "all"):
        rows = [t for t in turns if (klass == "all" or t.klass == klass) and not t.error]
        if not rows:
            continue

        def column(name: str) -> list[float]:
            return [getattr(t, name) for t in rows if getattr(t, name) is not None]

        totals = column("total_ms")
        report[klass] = {
            "runs": len(rows),
            "wrong_outcome": sum(1 for t in rows if t.response_type != EXPECTED.get(t.klass)),
            "total_ms_p50": percentile(totals, 0.5),
            "total_ms_p95": percentile(totals, 0.95),
            "first_status_ms_p50": percentile(column("first_status_ms"), 0.5),
            "first_status_ms_p95": percentile(column("first_status_ms"), 0.95),
            "statements_p50": percentile(column("statements"), 0.5),
            "round_trips_p50": percentile(column("round_trips"), 0.5),
            "side_lane_round_trips_p50": percentile(column("side_lane_round_trips"), 0.5),
            "after_statements_p50": percentile(column("after_statements"), 0.5),
            "after_round_trips_p50": percentile(column("after_round_trips"), 0.5),
            "proxy_round_trips_p50": percentile(column("proxy_round_trips"), 0.5),
            "proxy_after_round_trips_p50": percentile(column("proxy_after_round_trips"), 0.5),
            "phase_start_ms_p50": {
                phase: percentile([t.phases[phase] for t in rows if phase in t.phases], 0.5) for phase in PHASES
            },
            "statements_by_phase_p50": {
                phase: percentile([t.statements_by_phase.get(phase, 0) for t in rows], 0.5)
                for phase in sorted({p for t in rows for p in t.statements_by_phase})
            },
        }
    report["errors"] = [f"{t.klass} {t.question!r}: {t.error}" for t in turns if t.error]
    return report


def projected_ms(overhead_ms: float | None, round_trips: float | None, rtt_ms: float) -> float | None:
    """An upper bound: side-lane round trips are counted though real retrieval latency can hide them."""
    if overhead_ms is None or round_trips is None:
        return None
    return overhead_ms + round_trips * rtt_ms


def _fmt(value: float | None, digits: int = 0) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def print_report(report: dict, rtts: tuple[float, ...]) -> None:
    head = f"{'class':<11}{'runs':>5}{'wrong':>6}{'p50 ms':>8}{'p95 ms':>8}{'status50':>9}{'stmts':>6}{'rtrips':>7}{'side':>5}{'after':>6}"
    head += "".join(f"{f'@{int(r)}ms':>9}" for r in rtts)
    print(head)
    for klass in (*CLASSES, "all"):
        row = report.get(klass)
        if row is None:
            continue
        line = (f"{klass:<11}{row['runs']:>5}{row['wrong_outcome']:>6}{_fmt(row['total_ms_p50']):>8}"
                f"{_fmt(row['total_ms_p95']):>8}{_fmt(row['first_status_ms_p50']):>9}{_fmt(row['statements_p50']):>6}"
                f"{_fmt(row['round_trips_p50']):>7}{_fmt(row['side_lane_round_trips_p50']):>5}"
                f"{_fmt(row['after_statements_p50']):>6}")
        line += "".join(
            f"{_fmt(projected_ms(row['total_ms_p50'], row['round_trips_p50'], r)):>9}"
            for r in rtts
        )
        print(line)
    for klass in CLASSES:
        row = report.get(klass)
        if row and row.get("proxy_round_trips_p50") is not None:
            print(f"  {klass:<11} proxy-counted round trips p50: critical {_fmt(row['proxy_round_trips_p50'])}, "
                  f"after the response {_fmt(row['proxy_after_round_trips_p50'])}")
    for klass in CLASSES:
        row = report.get(klass)
        if row:
            phases = " ".join(f"{p}={_fmt(v)}" for p, v in row["phase_start_ms_p50"].items())
            by_phase = " ".join(f"{p}:{_fmt(v)}" for p, v in row["statements_by_phase_p50"].items())
            print(f"  {klass:<11} phase starts p50 {phases} | statements p50 {by_phase}")
    for error in report["errors"]:
        print(f"  error: {error}")


async def main(args: argparse.Namespace) -> None:
    import latency_seed

    key = args.key or latency_seed.PUBLIC_KEY
    questions = [(k, q) for k, q in QUESTIONS if not args.only or q == args.only]
    turns: list[Turn] = []
    async with httpx.AsyncClient() as client:
        for run in range(1, args.runs + 1):
            for klass, question in questions:
                turns.append(await run_turn(client, args.api, args.origin or latency_seed.ORIGIN, key,
                                            klass, question, run, args.follow_up, args.fake, args.pause))
    await asyncio.sleep(1.0)
    if args.server_log:
        attach_after_response(turns, Path(args.server_log))
    report = summarise(turns)
    print_report(report, tuple(args.rtt))
    if args.out:
        Path(args.out).write_text(json.dumps({"report": report, "turns": [asdict(t) for t in turns]}, indent=1))
    if args.verbose:
        for turn in turns:
            print(json.dumps(asdict(turn)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8101/api/v1")
    parser.add_argument("--key", help="the agent's widget key; defaults to the seeded bench agent's")
    parser.add_argument("--origin", help="defaults to the seeded agent's registered origin")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--follow-up", action="store_true", help="open each conversation with a greeting first")
    parser.add_argument("--only", help="run just this question")
    parser.add_argument("--pause", type=float, default=0.3, help="seconds between turns, so after-response work ends")
    parser.add_argument("--fake", help="the fake providers' URL, when the API's database goes through its proxy")
    parser.add_argument("--server-log", help="the API's log, for the after-response round trips")
    parser.add_argument("--rtt", type=float, nargs="*", default=[2.0, 170.0], help="project at these round trips (ms)")
    parser.add_argument("--out", help="write the report and every turn as JSON here")
    parser.add_argument("--verbose", action="store_true")
    asyncio.run(main(parser.parse_args()))
