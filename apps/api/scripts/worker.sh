#!/usr/bin/env sh
# No migration here: only start.sh migrates, so two processes never race one revision.
# exec lets SIGTERM reach arq for a graceful drain; stop_grace_period must exceed JOB_COMPLETION_WAIT.

set -eu

cd "$(dirname "$0")/.."

# No uv in the runtime image (venv on PATH), so call console scripts directly there.
if command -v uv >/dev/null 2>&1; then
    RUN="uv run"
else
    RUN=""
fi

if [ "${1:-}" = "--check" ]; then
    exec ${RUN} python -c "
import asyncio, sys
from app.workers.jobs import get_queue, PING

async def main():
    queue = await get_queue()
    job = await queue.enqueue_job(PING, 'worker.sh --check')
    if job is None:
        print('could not enqueue: a check is already in flight')
        return 1
    try:
        result = await job.result(timeout=15)
    except asyncio.TimeoutError:
        print('FAIL: no worker consumed the ping within 15s')
        return 1
    print('OK:', result)
    return 0

sys.exit(asyncio.run(main()))
"
fi

echo "Starting the background worker..."
exec ${RUN} arq --custom-log-dict app.workers.main.ARQ_LOG_CONFIG app.workers.main.WorkerSettings
