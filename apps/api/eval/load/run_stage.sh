#!/bin/bash
# usage: run_stage.sh <name> <visitors> <load processes> [extra load.py args]
set -u
LT="$(cd "$(dirname "$0")" && pwd)"
NAME="$1"; VUS="$2"; PROCS="$3"; shift 3
OUT="$LT/runs/$NAME"
rm -rf "$OUT"; mkdir -p "$OUT"
"$LT/stack.sh" stop
# Every stage starts from the same seeded database (lt_seed): one grown by earlier stages slows later ones.
PG=/opt/homebrew/opt/postgresql@17/bin
if "$PG/psql" -h 127.0.0.1 -p 5544 -U lt -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='lt_seed'" | grep -q 1; then
  "$PG/dropdb" -h 127.0.0.1 -p 5544 -U lt --if-exists --force lt
  "$PG/createdb" -h 127.0.0.1 -p 5544 -U lt -T lt_seed lt
fi
"$LT/stack.sh" restart
echo "$(cd "${API_DIR:-$LT/api}" && pwd)" > "$OUT/api_dir.txt"
cd "$LT"
uv run --no-project --with psutil python monitor.py "$OUT" > "$OUT/monitor.log" 2>&1 &
MON=$!
uv run --no-project --with aiohttp --with uvloop python load.py --vus "$VUS" --procs "$PROCS" --out "$OUT" "$@" > "$OUT/load.log" 2>&1
touch "$OUT/stop"; wait $MON
cp "$LT/api.log" "$OUT/api.log"; cp "$LT/worker.log" "$OUT/worker.log"
command grep -c " ERROR " "$OUT/api.log" > "$OUT/api_errors.txt"
uv run --no-project python report.py "$OUT"
