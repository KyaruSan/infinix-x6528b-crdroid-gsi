#!/system/bin/sh
# Runtime watchdog for the X6528B display black-screen bug.
# Checks PQ/enable with od (safe) every 2 seconds and writes the raw disable
# command (08 00 00 00) if PQ/CM was re-enabled.
export PATH=/system/bin

DIR=/data/local/tmp/x6528b
LOG=$DIR/pq_watchdog.log
mkdir -p "$DIR" 2>/dev/null

echo "$(date) start" >> "$LOG"
while true; do
  v=$(od -An -tx1 /sys/class/display/dispc0/PQ/enable 2>/dev/null | tr -d ' \n')
  if [ -n "$v" ] && [ "$v" != "00000000" ]; then
    echo 'CAAAAA==' | base64 -d > /sys/class/display/dispc0/PQ/disable 2>/dev/null
    echo "$(date) fixed from $v" >> "$LOG"
  fi
  sleep 2
done
