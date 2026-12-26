#!/usr/bin/env bash
# Run a device-side script as root through the root helper installed by
# init/adb_debug.prop on the crDroid GSI.
#
# Usage:
#   scripts/root_helper/push_and_run.sh DEVICE_SCRIPT.sh [TIMEOUT_SECONDS]
#
# The helper watches /data/local/tmp/root_cmd.sh, moves it to root_cmd.run,
# executes it with /system/bin/sh, writes output to /data/local/tmp/root_out.txt
# and appends DONE. Requires ADB to be online.
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "Usage: $0 DEVICE_SCRIPT.sh [TIMEOUT_SECONDS]" >&2
  exit 2
fi

SCRIPT="$1"
TIMEOUT="${2:-180}"
if [ ! -f "$SCRIPT" ]; then
  echo "Local script not found: $SCRIPT" >&2
  exit 2
fi

if ! adb get-state >/dev/null 2>&1; then
  echo "ADB device is not online" >&2
  exit 3
fi

# Remove stale outputs so we wait for the result of this run.
adb shell 'rm -f /data/local/tmp/root_out.txt /data/local/tmp/root_cmd.run /data/local/tmp/root_cmd.sh' >/dev/null 2>&1 || true

# Push to a temp name, then rename atomically so the helper cannot read a
# half-written script. /data/local/tmp is writable by the shell user.
adb push "$SCRIPT" /data/local/tmp/root_cmd.push >/dev/null
adb shell 'mv /data/local/tmp/root_cmd.push /data/local/tmp/root_cmd.sh'

deadline=$(( $(date +%s) + TIMEOUT ))
while :; do
  if adb shell 'cat /data/local/tmp/root_out.txt 2>/dev/null' | grep -q '^DONE$'; then
    break
  fi
  if [ "$(date +%s)" -ge "$deadline" ]; then
    echo "Timed out waiting for root helper output (${TIMEOUT}s)" >&2
    adb shell 'cat /data/local/tmp/root_out.txt 2>/dev/null' >&2 || true
    exit 4
  fi
  sleep 0.5
done

adb shell 'cat /data/local/tmp/root_out.txt'
