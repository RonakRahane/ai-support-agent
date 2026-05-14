#!/usr/bin/env sh
# set -e is deliberate: a failed migration must exit the container and fail the deploy, not serve.
# exec hands SIGTERM to uvicorn, so its graceful drain actually happens.

set -eu

# Replicas serialise on a Postgres advisory lock held by alembic/env.py for the whole upgrade;
# ALEMBIC_LOCK_TIMEOUT stops a blocked migration queueing live traffic, and set -e fails the start.
echo "Applying database migrations..."
alembic upgrade head

# Drain window after SIGTERM, deliberately below AGENT_MAX_SECONDS; the rare longest turn is cut off.
# stop_grace_period in docker-compose.prod.yml must stay above it; raise both together.
GRACEFUL_TIMEOUT="${GRACEFUL_TIMEOUT_SECONDS:-30}"

echo "Starting API on port ${PORT:-8000} with ${WEB_CONCURRENCY:-1} worker(s)," \
     "graceful shutdown timeout ${GRACEFUL_TIMEOUT}s..."
exec uvicorn main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}" \
    --timeout-graceful-shutdown "${GRACEFUL_TIMEOUT}" \
    --no-access-log
