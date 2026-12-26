#!/system/bin/sh
# Device-side root script: (re)start the runtime PQ watchdog.
# Usually pushed through scripts/root_helper/push_and_run.sh.
export PATH=/system/bin

DIR=/data/local/tmp/x6528b
WATCH=$DIR/pq_watch.sh

if [ ! -f "$WATCH" ]; then
  echo "missing $WATCH; push pq_watch.sh first" >&2
  exit 1
fi

pkill -f "$WATCH" 2>/dev/null
sleep 0.5
nohup /system/bin/sh "$WATCH" >/dev/null 2>&1 &
sleep 1
pid=$(pgrep -f "$WATCH" | head -n 1)
echo "$pid" > "$DIR/pq_watchdog.pid" 2>/dev/null
chmod 0666 "$DIR/pq_watchdog.pid" "$DIR/pq_watchdog.log" 2>/dev/null
echo "watchdog_pid=${pid:-none}"
echo -n "pq_enable="
od -An -tx1 /sys/class/display/dispc0/PQ/enable 2>&1
