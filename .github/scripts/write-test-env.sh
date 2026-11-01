#!/usr/bin/env sh
# A file rather than job environment, so tests using Settings(_env_file=None) do not see these values.
# CI only: DEV_AUTH_BYPASS accepts tokenless requests and must never reach a deployed environment.

set -eu

root="$(cd "$(dirname "$0")/../.." && pwd)"
api="$root/apps/api"

key="$(cd "$api" && uv run --frozen python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"

cat > "$api/.env" <<EOF
APP_ENV=development
DEV_AUTH_BYPASS=true
ENCRYPTION_KEY=$key
EOF

echo "Wrote apps/api/.env: APP_ENV=development, DEV_AUTH_BYPASS=true, a fresh ENCRYPTION_KEY."
