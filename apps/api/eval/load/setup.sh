#!/bin/bash
set -eu
WS="$1"
HERE="$(cd "$(dirname "$0")" && pwd)"
API="$(cd "$HERE/../.." && pwd)"
PG=/opt/homebrew/opt/postgresql@17/bin
REDIS=/opt/homebrew/opt/redis/bin
case "$WS" in "$API"*) echo "The workspace must be outside the repo."; exit 1 ;; esac

mkdir -p "$WS/fakes" "$WS/runs"
# Never copy .env: the API reads it from its working directory, so a copy would carry real keys.
rsync -a --delete --exclude .venv --exclude __pycache__ --exclude var --exclude tests --exclude eval \
      --exclude .pytest_cache --exclude '.env' --exclude '.env.*' "$API/" "$WS/api/"
(cd "$WS/api" && UV_PROJECT_ENVIRONMENT="$WS/api/.venv" uv sync --frozen --no-dev)
cp "$API/eval/fake_llm.py" "$API/eval/fake_providers.py" "$API/eval/latency_seed.py" "$HERE/lt_fakes.py" "$WS/fakes/"
cp "$HERE"/env.sh "$HERE"/stack.sh "$HERE"/run_stage.sh "$HERE"/ladder.sh "$HERE"/heat_guard.sh \
   "$HERE"/load.py "$HERE"/monitor.py "$HERE"/report.py "$HERE"/seed_many.py "$WS/"

if [ ! -d "$WS/pgdata" ]; then
  "$PG/initdb" -D "$WS/pgdata" -U lt --auth=trust -E UTF8 >/dev/null
  # No unix socket: the scratch path is too long for one on macOS.
  printf "port = 5544\nlisten_addresses = '127.0.0.1'\nunix_socket_directories = ''\nmax_connections = 500\nshared_buffers = 256MB\n" \
    >> "$WS/pgdata/postgresql.conf"
fi
"$PG/pg_ctl" -D "$WS/pgdata" status >/dev/null 2>&1 || "$PG/pg_ctl" -D "$WS/pgdata" -l "$WS/pg.log" start
sleep 2
"$PG/psql" -h 127.0.0.1 -p 5544 -U lt -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='lt'" | grep -q 1 \
  || "$PG/psql" -h 127.0.0.1 -p 5544 -U lt -d postgres -c "CREATE DATABASE lt;"
"$PG/psql" -h 127.0.0.1 -p 5544 -U lt -d lt -c "CREATE EXTENSION IF NOT EXISTS vector;" >/dev/null
"$REDIS/redis-cli" -p 6390 ping >/dev/null 2>&1 \
  || "$REDIS/redis-server" --port 6390 --save '' --appendonly no --daemonize yes --logfile "$WS/redis.log"

(cd "$WS/api" && set -a && . "$WS/env.sh" && set +a && .venv/bin/alembic upgrade head && .venv/bin/python ../seed_many.py)
# The seeded database is kept as a template; run_stage.sh copies it back before every stage.
"$PG/dropdb" -h 127.0.0.1 -p 5544 -U lt --if-exists lt_seed
"$PG/createdb" -h 127.0.0.1 -p 5544 -U lt -T lt lt_seed
chmod +x "$WS"/*.sh
echo "Workspace ready at $WS. Next: cd $WS && WORKERS=2 ./ladder.sh \"v02k 2000 3\" \"v05k 5000 4\""
