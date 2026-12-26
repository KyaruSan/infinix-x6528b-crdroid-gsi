#!/usr/bin/env bash
# Push and start the runtime PQ watchdog after boot, via the root helper.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
DIR=/data/local/tmp/x6528b

if ! adb get-state >/dev/null 2>&1; then
  echo "ADB device is not online" >&2
  exit 3
fi

adb shell "mkdir -p '$DIR' && chmod 0777 '$DIR'"
adb push "$HERE/pq_watch.sh" "$DIR/pq_watch.sh" >/dev/null
adb shell "chmod 0755 '$DIR/pq_watch.sh'"

"$REPO/scripts/root_helper/push_and_run.sh" "$HERE/start_pq_watch_root.sh" 60
