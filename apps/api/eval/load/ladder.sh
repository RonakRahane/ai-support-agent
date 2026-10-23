#!/bin/bash
# usage: WORKERS=2 ./ladder.sh "v02k 2000 3" "v05k 5000 4"   (each: name, visitors, load processes[, apps/api copy])
LT="$(cd "$(dirname "$0")" && pwd)"
rm -f "$LT/HEAT_STOP" "$LT/GUARD_OFF"
# Keep the Mac awake: an idle sleep mid-stage freezes the run.
caffeinate -i -w $$ &
"$LT/heat_guard.sh" "$LT/GUARD_OFF" &
for stage in "$@"; do
  set -- $stage
  [ -e "$LT/HEAT_STOP" ] && { echo "=== heat stop recorded: skipping the rest"; break; }
  echo "=== $(date +%H:%M:%S) cool-down ${COOLDOWN:-180}s"; sleep "${COOLDOWN:-180}"
  echo "=== $(date +%H:%M:%S) start $1 ($2 visitors, ${WORKERS:-2} workers${4:+, $4})"
  env ${4:+API_DIR=$4} "$LT/run_stage.sh" "$1" "$2" "$3" --ramp 60 --hold 150
done
"$LT/stack.sh" stop
touch "$LT/GUARD_OFF"
echo "=== finished $(date +%H:%M:%S)"
