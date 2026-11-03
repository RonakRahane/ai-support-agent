#!/usr/bin/env bash
set -euo pipefail

INSTANCE_ID="${1:?usage: ssm-run-command.sh <instance-id> <script on stdin>}"
SCRIPT_CONTENT="$(cat)"
PARAMETERS="$(jq -cn --arg command "$SCRIPT_CONTENT" '{commands: [$command]}')"

COMMAND_ID="$(aws ssm send-command \
  --instance-ids "$INSTANCE_ID" \
  --document-name AWS-RunShellScript \
  --comment "Questo production deploy ${GITHUB_SHA:-manual}" \
  --parameters "$PARAMETERS" \
  --query 'Command.CommandId' \
  --output text)"

echo "SSM command: $COMMAND_ID" >&2
for _ in $(seq 1 180); do
  INVOCATION="$(aws ssm get-command-invocation \
    --command-id "$COMMAND_ID" \
    --instance-id "$INSTANCE_ID" \
    --output json 2>/dev/null || true)"
  STATUS="$(printf '%s' "$INVOCATION" | jq -r '.Status // empty' 2>/dev/null || true)"

  case "$STATUS" in
    Success)
      printf '%s\n' "$INVOCATION" | jq -r '.StandardOutputContent // empty'
      exit 0
      ;;
    Failed|Cancelled|TimedOut|Cancelling)
      printf '%s\n' "$INVOCATION" | jq -r '"SSM status: \(.Status)\n\(.StandardOutputContent // "")\n\(.StandardErrorContent // "")"' >&2
      exit 1
      ;;
  esac
  sleep 5
done

echo "Timed out waiting for SSM command $COMMAND_ID. Check Systems Manager Run Command for its status and output." >&2
exit 1
