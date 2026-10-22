"""Fake paid providers on one port: OpenAI-style chat (streamed in ~4-char chunks or not) and Cohere v1 embed/rerank.

The same port proxies Postgres with an added round-trip delay (db_rtt_ms) and counts round trips; see --print-env.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from dataclasses import asdict, dataclass, fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import fake_llm  # noqa: E402


@dataclass
class Control:
    llm_ttft_ms: float = 0.0
    llm_chunk_ms: float = 0.0
    llm_chunk_chars: int = 4
    embed_ms: float = 0.0
    rerank_ms: float = 0.0
    db_rtt_ms: float = 0.0
    dimension: int = fake_llm.DIMENSION


class FakeProviders:
    def __init__(self, control: Control, pg_upstream: tuple[str, int], log_path: Path | None) -> None:
        self.control = control
        self.pg_upstream = pg_upstream
        self.log_path = log_path
        self.counts: dict[str, int] = {}
        self.unexpected: list[str] = []
        self.pg_requests = 0
        self.pg_connections = 0

    def _log(self, entry: dict) -> None:
        key = entry["path"]
        self.counts[key] = self.counts.get(key, 0) + 1
        if self.log_path is not None:
            with self.log_path.open("a") as handle:
                handle.write(json.dumps(entry) + "\n")

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            first = await reader.read(65536)
            if not first:
                return
            # A Postgres SSLRequest or StartupMessage opens with a big-endian length, so its first byte is 0.
            if first[0] == 0:
                await self._proxy_postgres(reader, writer, first)
            else:
                await self._serve_http(reader, writer, bytearray(first))
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()

    async def _serve_http(self, reader, writer, buffer: bytearray) -> None:
        while True:
            while b"\r\n\r\n" not in buffer:
                chunk = await reader.read(65536)
                if not chunk:
                    return
                buffer.extend(chunk)
            head, _, rest = bytes(buffer).partition(b"\r\n\r\n")
            lines = head.decode("latin-1").split("\r\n")
            method, path, _ = lines[0].split(" ", 2)
            headers = {
                name.strip().lower(): value.strip()
                for name, _, value in (line.partition(":") for line in lines[1:])
            }
            length = int(headers.get("content-length") or 0)
            body = bytearray(rest)
            while len(body) < length:
                chunk = await reader.read(65536)
                if not chunk:
                    return
                body.extend(chunk)
            buffer[:] = body[length:]
            await self._dispatch(method, path.split("?", 1)[0], bytes(body[:length]), writer)

    async def _dispatch(self, method: str, path: str, body: bytes, writer) -> None:
        started = time.perf_counter()
        payload = json.loads(body or b"{}") if body else {}
        entry = {"t": round(time.time(), 3), "method": method, "path": path}
        if path.endswith("/chat/completions") and method == "POST":
            entry |= await self._chat(payload, writer)
        elif path.endswith("/v1/embed") and method == "POST":
            await asyncio.sleep(self.control.embed_ms / 1000)
            texts = list(payload.get("texts") or [])
            entry["texts"] = len(texts)
            _json(writer, 200, {
                "id": uuid.uuid4().hex, "response_type": "embeddings_floats", "texts": texts,
                "embeddings": [fake_llm.embed(t, self.control.dimension) for t in texts],
                "meta": {"api_version": {"version": "1"}, "billed_units": {"input_tokens": 0}},
            })
        elif path.endswith("/v1/rerank") and method == "POST":
            await asyncio.sleep(self.control.rerank_ms / 1000)
            query = str(payload.get("query") or "")
            documents = [d if isinstance(d, str) else str((d or {}).get("text", "")) for d in payload.get("documents") or []]
            scored = sorted(
                ({"index": i, "relevance_score": fake_llm.relevance(query, d)} for i, d in enumerate(documents)),
                key=lambda r: -r["relevance_score"],
            )
            entry["documents"] = len(documents)
            _json(writer, 200, {"id": uuid.uuid4().hex, "results": scored[: int(payload.get("top_n") or len(scored))],
                                "meta": {"api_version": {"version": "1"}}})
        elif path == "/_control":
            if method == "POST":
                for item in fields(Control):
                    if item.name in payload:
                        setattr(self.control, item.name, type(getattr(self.control, item.name))(payload[item.name]))
            _json(writer, 200, asdict(self.control))
            return
        elif path == "/_stats":
            if method == "POST":
                self.counts, self.unexpected, self.pg_requests = {}, [], 0
            _json(writer, 200, {"counts": self.counts, "unexpected": self.unexpected,
                                "pg_requests": self.pg_requests, "pg_connections": self.pg_connections})
            return
        else:
            self.unexpected.append(f"{method} {path}")
            _json(writer, 404, {"error": {"message": f"fake providers do not serve {path}"}})
        entry["ms"] = round((time.perf_counter() - started) * 1000, 1)
        self._log(entry)

    async def _chat(self, payload: dict, writer) -> dict:
        messages = list(payload.get("messages") or [])
        tools = [(t.get("function") or {}).get("name", "") for t in payload.get("tools") or []]
        if tools:
            turn = fake_llm.plan_turn(messages, tools)
        else:
            turn = {"content": fake_llm.plain_reply(messages)}
        model = str(payload.get("model") or "fake")
        call_id = f"call_{uuid.uuid4().hex[:12]}"
        arguments = json.dumps(turn["arguments"]) if "tool" in turn else ""
        completion = max(1, len(arguments or turn.get("content") or "") // 4)
        usage = {"prompt_tokens": sum(len(str(m.get("content") or "")) for m in messages) // 4,
                 "completion_tokens": completion}
        usage["total_tokens"] = usage["prompt_tokens"] + completion
        finish = "tool_calls" if "tool" in turn else "stop"
        entry = {"kind": "tools" if tools else "plain", "stream": bool(payload.get("stream")),
                 "answer_tool": turn.get("tool")}

        if not payload.get("stream"):
            await asyncio.sleep(self.control.llm_ttft_ms / 1000)
            message: dict = {"role": "assistant", "content": turn.get("content")}
            if "tool" in turn:
                message["tool_calls"] = [{"id": call_id, "type": "function",
                                          "function": {"name": turn["tool"], "arguments": arguments}}]
            _json(writer, 200, {"id": call_id, "object": "chat.completion", "created": int(time.time()),
                                "model": model, "provider": "Fake",
                                "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                                "usage": usage})
            return entry

        def chunk(delta: dict, finish_reason: str | None = None, **extra) -> dict:
            return {"id": call_id, "object": "chat.completion.chunk", "created": int(time.time()),
                    "model": model, "provider": "Fake",
                    "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}], **extra}

        size = max(1, int(self.control.llm_chunk_chars))
        events = [chunk({"role": "assistant", "content": None})]
        if "tool" in turn:
            events.append(chunk({"tool_calls": [{"index": 0, "id": call_id, "type": "function",
                                                 "function": {"name": turn["tool"], "arguments": ""}}]}))
            events += [chunk({"tool_calls": [{"index": 0, "function": {"arguments": arguments[i:i + size]}}]})
                       for i in range(0, len(arguments), size)]
        else:
            text = turn.get("content") or ""
            events += [chunk({"content": text[i:i + size]}) for i in range(0, len(text), size)]
        events.append(chunk({}, finish))
        events.append({**chunk({}), "choices": [], "usage": usage})
        await _stream(writer, events, self.control.llm_ttft_ms, self.control.llm_chunk_ms)
        return entry

    async def _proxy_postgres(self, client_reader, client_writer, first: bytes) -> None:
        self.pg_connections += 1
        upstream_reader, upstream_writer = await asyncio.open_connection(*self.pg_upstream)
        loop = asyncio.get_running_loop()

        async def upward() -> None:
            data = first
            while data:
                self.pg_requests += 1
                upstream_writer.write(data)
                await upstream_writer.drain()
                data = await client_reader.read(65536)
            upstream_writer.close()

        async def downward() -> None:
            queue: asyncio.Queue = asyncio.Queue()

            async def deliver() -> None:
                while (item := await queue.get())[1] is not None:
                    wait = item[0] - loop.time()
                    if wait > 0:
                        await asyncio.sleep(wait)
                    client_writer.write(item[1])
                    await client_writer.drain()

            sender = asyncio.create_task(deliver())
            while data := await upstream_reader.read(65536):
                queue.put_nowait((loop.time() + self.control.db_rtt_ms / 1000, data))
            queue.put_nowait((0.0, None))
            await sender

        await asyncio.gather(upward(), downward(), return_exceptions=True)


_REASONS = {200: "OK", 404: "Not Found"}


def _json(writer, status: int, payload: dict) -> None:
    body = json.dumps(payload).encode()
    writer.write(
        f"HTTP/1.1 {status} {_REASONS.get(status, 'OK')}\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\nConnection: keep-alive\r\n\r\n".encode() + body
    )


async def _stream(writer, events: list[dict], ttft_ms: float, gap_ms: float) -> None:
    writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
                 b"Transfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n")
    frames = [f"data: {json.dumps(e)}\n\n".encode() for e in events] + [b"data: [DONE]\n\n"]
    for index, frame in enumerate(frames):
        delay = ttft_ms if index == 1 else gap_ms if index > 1 else 0.0
        if delay:
            await asyncio.sleep(delay / 1000)
        writer.write(f"{len(frame):x}\r\n".encode() + frame + b"\r\n")
        await writer.drain()
    writer.write(b"0\r\n\r\n")
    await writer.drain()


def scratch_env(base: str) -> dict[str, str]:
    """Every paid-provider key and base URL an API process reads, pointed at this server."""
    return {
        "LLM_PROVIDER": "openrouter",
        "OPENROUTER_BASE_URL": f"{base}/v1",
        "OPENROUTER_API_KEY": "sk-or-fake-providers",
        "OPENAI_API_KEY": "sk-fake-providers",
        "GEMINI_API_KEY": "fake-providers",
        "ANTHROPIC_API_KEY": "",
        "COHERE_API_KEY": "fake-providers",
        "CO_API_URL": base,
        "FIRECRAWL_API_KEY": "",
        "POLAR_API_KEY": "",
        "POLAR_BASE_URL": f"{base}/polar",
        "SHOPIFY_API_KEY": "",
        "SHOPIFY_API_SECRET": "",
        "SHOPIFY_TEST_ACCESS_TOKEN": "",
        "SHOPIFY_TEST_SHOP_DOMAIN": "",
        "CLERK_ISSUER": "",
        "PLATFORM_ADMIN_EMAILS": "",
    }


async def _main(args: argparse.Namespace) -> None:
    host, _, port = args.postgres.partition(":")
    server = FakeProviders(Control(), (host, int(port or 5432)), Path(args.log) if args.log else None)
    listener = await asyncio.start_server(server.handle, args.host, args.port)
    print(f"fake providers on http://{args.host}:{args.port} (Postgres proxy to {args.postgres})", flush=True)
    async with listener:
        await listener.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8102)
    parser.add_argument("--postgres", default="127.0.0.1:5432", help="where proxied Postgres connections go")
    parser.add_argument("--log", help="append one JSON line per provider request here")
    parser.add_argument("--print-env", action="store_true", help="print the env overrides for a scratch API")
    parsed = parser.parse_args()
    if parsed.print_env:
        for name, value in scratch_env(f"http://{parsed.host}:{parsed.port}").items():
            print(f"export {name}={value!r}")
    else:
        asyncio.run(_main(parsed))
