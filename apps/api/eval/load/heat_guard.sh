#!/bin/bash
LT="$(cd "$(dirname "$0")" && pwd)"
UNTIL="$1"
LOG="$LT/heat.log"
echo "$(date +%H:%M:%S) heat guard on" >> "$LOG"
while [ ! -e "$UNTIL" ]; do
  STATE="$(pmset -g therm 2>&1)"
  BATT="$(pmset -g batt 2>&1)"
  LEVEL="$(echo "$BATT" | command grep -oE '[0-9]+%' | head -1 | tr -d '%')"
  if echo "$BATT" | command grep -q "discharging" && [ -n "$LEVEL" ] && [ "$LEVEL" -lt 15 ]; then
    echo "$(date +%H:%M:%S) BATTERY: ${LEVEL}% on battery" >> "$LOG"
    pkill -f "python load.py" && echo "$(date +%H:%M:%S) load stopped for low battery" >> "$LOG"
    touch "$LT/HEAT_STOP"
  fi
  if echo "$STATE" | command grep -qiE "warning level (set|is)|CPU_Speed_Limit[^0-9]*([0-8][0-9]|9[0-9])\b|thermal pressure"; then
    echo "$(date +%H:%M:%S) HEAT: $STATE" | tr '\n' ' ' >> "$LOG"; echo >> "$LOG"
    pkill -f "python load.py" && echo "$(date +%H:%M:%S) load stopped for heat" >> "$LOG"
    touch "$LT/HEAT_STOP"
  fi
  sleep 10
done
echo "$(date +%H:%M:%S) heat guard off" >> "$LOG"
