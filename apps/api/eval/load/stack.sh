#!/bin/bash
# Postgres and Redis stay up; restart flushes Redis so stages start cold.
set -u
LT="$(cd "$(dirname "$0")" && pwd)"
API_DIR="${API_DIR:-$LT/api}"
PIDS="$LT/pids"
stop() {
  if [ -f "$PIDS" ]; then
    while read -r pid; do kill "$pid" 2>/dev/null; done < "$PIDS"
    sleep 3
    while read -r pid; do kill -9 "$pid" 2>/dev/null; done < "$PIDS"
    rm -f "$PIDS"
  fi
}
start() {
  set -a; . "$LT/env.sh"; set +a
  cd "$API_DIR"
  "$API_DIR/.venv/bin/python" "$LT/fakes/lt_fakes.py" --procs 3 > "$LT/fakes.log" 2>&1 &
  echo $! >> "$PIDS"
  sleep 2
  "$API_DIR/.venv/bin/uvicorn" main:app --host 127.0.0.1 --port 8800 --workers "${WORKERS:-2}" \
      --timeout-graceful-shutdown 5 --no-access-log --backlog 4096 > "$LT/api.log" 2>&1 &
  echo $! >> "$PIDS"
  "$API_DIR/.venv/bin/arq" app.workers.main.WorkerSettings > "$LT/worker.log" 2>&1 &
  echo $! >> "$PIDS"
  for i in $(seq 1 60); do
    curl -sf -o /dev/null http://127.0.0.1:8800/health && break
    sleep 1
  done
  curl -s -o /dev/null -w "api health %{http_code}\n" http://127.0.0.1:8800/health
}
case "${1:-}" in
  stop) stop ;;
  start) start ;;
  restart) stop; /opt/homebrew/opt/redis/bin/redis-cli -p 6390 flushall >/dev/null; start ;;
  *) echo "usage: stack.sh start|stop|restart"; exit 1 ;;
esac
