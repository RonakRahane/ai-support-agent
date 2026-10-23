"""Load-test fakes: several processes of eval/fake_providers.py sharing one port (SO_REUSEPORT), so the
fake AI providers are never the bottleneck. Latency is fixed per run from the command line.

Defaults approximate a fast hosted model: 700 ms to the first token, then 4 characters every 12 ms
(about 330 characters a second), 80 ms per embedding call and 120 ms per rerank call.
"""

from __future__ import annotations

import argparse
import asyncio
import multiprocessing
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import fake_providers  # noqa: E402


def serve(args: argparse.Namespace) -> None:
    try:
        import uvloop
        uvloop.install()
    except ImportError:
        pass
    control = fake_providers.Control(
        llm_ttft_ms=args.ttft_ms, llm_chunk_ms=args.chunk_ms, llm_chunk_chars=4,
        embed_ms=args.embed_ms, rerank_ms=args.rerank_ms,
    )
    server = fake_providers.FakeProviders(control, ("127.0.0.1", 5544), None)

    async def main() -> None:
        listener = await asyncio.start_server(server.handle, "127.0.0.1", args.port, reuse_port=True, backlog=4096)
        async with listener:
            await listener.serve_forever()

    asyncio.run(main())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8102)
    parser.add_argument("--procs", type=int, default=3)
    parser.add_argument("--ttft-ms", type=float, default=700)
    parser.add_argument("--chunk-ms", type=float, default=12)
    parser.add_argument("--embed-ms", type=float, default=80)
    parser.add_argument("--rerank-ms", type=float, default=120)
    parsed = parser.parse_args()
    print(f"lt fakes: {parsed.procs} processes on :{parsed.port} (pid {os.getpid()})", flush=True)
    workers = [multiprocessing.Process(target=serve, args=(parsed,)) for _ in range(parsed.procs)]

    def stop(*_: object) -> None:
        for w in workers:
            w.terminate()

    for w in workers:
        w.start()
    # stack.sh stops this with SIGTERM; pass it on or the workers keep the port. Set after start() so none inherits it.
    signal.signal(signal.SIGTERM, stop)
    for w in workers:
        w.join()
