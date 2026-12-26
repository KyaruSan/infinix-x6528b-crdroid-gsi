#!/system/bin/sh
# One-shot raw PQ/CM disable. Run as root via the root helper.
export PATH=/system/bin

# Raw 08 00 00 00. Never write via normal text echo without binary encoding.
echo 'CAAAAA==' | base64 -d > /sys/class/display/dispc0/PQ/disable 2>/dev/null
echo -n "pq_enable="
od -An -tx1 /sys/class/display/dispc0/PQ/enable 2>&1
