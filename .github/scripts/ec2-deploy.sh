#!/usr/bin/env bash
set -euo pipefail

IMAGE="${1:?usage: ec2-deploy.sh <image> [registry user]}"
REGISTRY="${IMAGE%%/*}"
cd "$(dirname "$0")"

if [ -n "${2:-}" ]; then
  # Logged in for this run only: the token is the workflow's own and expires with it.
  docker login "$REGISTRY" -u "$2" --password-stdin >/dev/null
  trap 'docker logout "$REGISTRY" >/dev/null 2>&1 || true' EXIT
fi

export API_IMAGE="$IMAGE"
compose() { docker compose --env-file .env.prod -f docker-compose.prod.yml "$@"; }

compose pull api worker
# The worker waits for a healthy API: only start.sh migrates, and jobs need the schema at head.
compose up -d --no-build --wait --wait-timeout 300 api
compose up -d --no-build --wait --wait-timeout 180 worker
printf 'API_IMAGE=%s\n' "$IMAGE" > release.env

# Unused images older than three days go, so a small disk does not fill; a rollback pulls its image again.
docker image prune -af --filter "until=72h" >/dev/null
echo "Serving $IMAGE"
