#!/usr/bin/env bash
# Write exactly ONE partition through Unisoc BROM (spd_dump), verify the full
# partition readback by MD5, and only then send reset.
#
# Safety properties:
#   * refuses NV/calibration/bootloader/vbmeta/fbootlogo/misc/userdata names;
#   * requires --confirm-write;
#   * checks image size == --size and image MD5 == --md5 before touching USB;
#   * waits for any existing 1782:4d00 to disappear first (WAIT_UNPLUG);
#   * waits for real BROM (bcdDevice=0202), ignoring Sprd Gadget Serial (24.16);
#   * retries FDL1/FDL2 handshake up to 5 times;
#   * never sends reset on readback mismatch.
#
# The human must power the phone off, hold Vol+ (sometimes Vol-/both), plug USB
# and keep holding until the phone reboots. Do not touch the cable mid-session.
set -u

usage() {
  cat <<'EOF'
Usage:
  flash_partition_brom.sh --partition NAME --image FILE --size 0xHEX --md5 MD5 \
      --confirm-write [options]

Options:
  --spd-dump PATH     spd_dump binary (or env SPD_DUMP)
  --fdl1 PATH         patched fdl1-dl.bin (or env FDL1)
  --fdl2 PATH         patched fdl2-dl.bin (or env FDL2)
  --work-dir DIR      session directory for FIFO/log/readback (default: mktemp)
  --exec-addr ADDR    BROM custom_exec address (default: 0x65015f08)
  --brom-timeout SEC  seconds to wait for BROM (default: 900)
  --confirm-write     required acknowledgement; ask the human first

The image must be padded to the exact partition size (--size, e.g. 0x800000
for the 8 MiB logo partition).
EOF
}

PARTITION=""
IMAGE=""
EXPECT_MD5=""
SIZE_ARG=""
SPD_DUMP="${SPD_DUMP:-}"
FDL1="${FDL1:-}"
FDL2="${FDL2:-}"
WORK_DIR=""
EXEC_ADDR="${EXEC_ADDR:-0x65015f08}"
FDL1_ADDR="${FDL1_ADDR:-0x65000800}"
FDL2_ADDR="${FDL2_ADDR:-0x9EFFFE00}"
BROM_TIMEOUT="${BROM_TIMEOUT:-900}"
CONFIRM=0

die() { echo "ERROR: $*" >&2; exit 1; }

while [ "$#" -gt 0 ]; do
  case "$1" in
    --partition) PARTITION="${2:-}"; shift 2 ;;
    --image) IMAGE="${2:-}"; shift 2 ;;
    --size) SIZE_ARG="${2:-}"; shift 2 ;;
    --md5) EXPECT_MD5="${2:-}"; shift 2 ;;
    --spd-dump) SPD_DUMP="${2:-}"; shift 2 ;;
    --fdl1) FDL1="${2:-}"; shift 2 ;;
    --fdl2) FDL2="${2:-}"; shift 2 ;;
    --work-dir) WORK_DIR="${2:-}"; shift 2 ;;
    --exec-addr) EXEC_ADDR="${2:-}"; shift 2 ;;
    --brom-timeout) BROM_TIMEOUT="${2:-}"; shift 2 ;;
    --confirm-write) CONFIRM=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[ "$CONFIRM" = 1 ] || die "--confirm-write is required; get explicit human confirmation for this exact partition/image/hash first"
[ -n "$PARTITION" ] || die "--partition is required"
[ -n "$IMAGE" ] || die "--image is required"
[ -n "$SIZE_ARG" ] || die "--size is required (exact partition size, e.g. 0x800000)"
[ -n "$EXPECT_MD5" ] || die "--md5 is required"
[ -n "$SPD_DUMP" ] || die "--spd-dump or SPD_DUMP is required"
[ -n "$FDL1" ] || die "--fdl1 or FDL1 is required"
[ -n "$FDL2" ] || die "--fdl2 or FDL2 is required"

printf '%s' "$PARTITION" | grep -Eq '^[a-z0-9_]+$' || die "invalid partition name: $PARTITION"

# Hard blocklist: never write NV/calibration, loaders, vbmeta, fbootlogo, misc,
# or data partitions from this tool. Add new exceptions only by editing code
# after a reviewed decision.
case "$PARTITION" in
  prodnv|fixnv*|runtimenv*|deltanv*|l_fixnv*|l_runtimenv*|l_deltanv*|\
  persist|miscdata|calinv|tranfs|tkv*|\
  misc|userdata|metadata|blackbox|sysdumpdb|fbootlogo|logo_backup|\
  vbmeta|vbmeta_*|splloader|uboot*|trustos*|sml*|teecfg*)
    die "REFUSED: protected partition '$PARTITION' is blocklisted" ;;
esac

case "$SIZE_ARG" in
  0x*|0X*) printf '%s' "${SIZE_ARG#0[xX]}" | grep -Eq '^[0-9a-fA-F]+$' || die "bad --size: $SIZE_ARG"; SIZE_DEC=$((SIZE_ARG)) ;;
  *) printf '%s' "$SIZE_ARG" | grep -Eq '^[0-9]+$' || die "bad --size: $SIZE_ARG"; SIZE_DEC=$((10#$SIZE_ARG)) ;;
esac
[ "$SIZE_DEC" -gt 0 ] || die "--size must be > 0"
SIZE_HEX=$(printf '0x%x' "$SIZE_DEC")

EXPECT_MD5=$(printf '%s' "$EXPECT_MD5" | tr 'A-F' 'a-f')
printf '%s' "$EXPECT_MD5" | grep -Eq '^[0-9a-f]{32}$' || die "bad --md5 (expected 32 hex chars)"

command -v lsusb >/dev/null 2>&1 || die "lsusb not found"
command -v timeout >/dev/null 2>&1 || die "timeout not found"
command -v md5sum >/dev/null 2>&1 || die "md5sum not found"

[ -x "$SPD_DUMP" ] || die "spd_dump is not executable: $SPD_DUMP"
[ -r "$FDL1" ] || die "fdl1 not readable: $FDL1"
[ -r "$FDL2" ] || die "fdl2 not readable: $FDL2"
[ -f "$IMAGE" ] || die "image not found: $IMAGE"

SPD_DUMP=$(realpath "$SPD_DUMP")
FDL1=$(realpath "$FDL1")
FDL2=$(realpath "$FDL2")
IMAGE=$(realpath "$IMAGE")

IMG_SIZE=$(stat -c%s "$IMAGE")
[ "$IMG_SIZE" = "$SIZE_DEC" ] || die "image size $IMG_SIZE != --size $SIZE_DEC ($SIZE_HEX); pad the image to the full partition size"

GOT_IMG_MD5=$(md5sum "$IMAGE" | cut -d' ' -f1)
[ "$GOT_IMG_MD5" = "$EXPECT_MD5" ] || die "image MD5 mismatch: got $GOT_IMG_MD5 expected $EXPECT_MD5"

if [ -z "$WORK_DIR" ]; then
  WORK_DIR=$(mktemp -d "${TMPDIR:-/tmp}/x6528b-brom.XXXXXX")
else
  mkdir -p "$WORK_DIR"
  WORK_DIR=$(realpath "$WORK_DIR")
fi

LOG="$WORK_DIR/session.log"
FIFO="$WORK_DIR/cmd.fifo"
PIDFILE="$WORK_DIR/spd.pid"
HOLDERFILE="$WORK_DIR/holder.pid"
CHK="$WORK_DIR/readback.bin"
RUN_LOG="$WORK_DIR/run.log"

log() { echo "$(date +%T) $*" | tee -a "$RUN_LOG"; }

log "TARGET partition=$PARTITION image=$IMAGE size=$SIZE_HEX md5=$EXPECT_MD5"
log "work_dir=$WORK_DIR"
log "fdl1=$FDL1"
log "fdl2=$FDL2"
log "spd_dump=$SPD_DUMP"

HOLDER_PID=""
SPD_PID=""

on_signal() {
  log "INTERRUPTED - reset NOT sent automatically; inspect $WORK_DIR (no cable changes mid-write)"
  exit 130
}
trap on_signal INT TERM

is_brom() {
  local d v p b
  for d in /sys/bus/usb/devices/*; do
    [ -f "$d/idVendor" ] || continue
    v=$(cat "$d/idVendor" 2>/dev/null)
    p=$(cat "$d/idProduct" 2>/dev/null)
    b=$(cat "$d/bcdDevice" 2>/dev/null)
    if [ "$v" = "1782" ] && [ "$p" = "4d00" ] && [ "$b" = "0202" ]; then
      return 0
    fi
  done
  return 1
}

wait_brom() {
  local deadline=$(( $(date +%s) + $1 ))
  while ! is_brom; do
    [ "$(date +%s)" -ge "$deadline" ] && return 1
    sleep 0.1
  done
  return 0
}

start_session() {
  rm -f "$FIFO" "$LOG" "$PIDFILE" "$CHK"
  mkfifo "$FIFO"
  ( sleep 7200 > "$FIFO" ) &
  HOLDER_PID=$!
  echo "$HOLDER_PID" > "$HOLDERFILE"
  (
    cd "$WORK_DIR" || exit 1
    setsid bash -c 'exec "$1" --verbose 1 --wait 120 keep_charge 1 exec_addr "$2" fdl "$3" "$4" fdl "$5" "$6" exec' _ \
      "$SPD_DUMP" "$EXEC_ADDR" "$FDL1" "$FDL1_ADDR" "$FDL2" "$FDL2_ADDR" \
      < "$FIFO" > "$LOG" 2>&1 &
    echo $! > "$PIDFILE"
  )
  SPD_PID=$(cat "$PIDFILE")
  log "SPD_STARTED pid=$SPD_PID"
}

wait_done() {
  local pat="$1" tmo="$2" i sz before loops
  loops=$(( tmo * 2 ))
  before=$(stat -c%s "$LOG" 2>/dev/null || echo 0)
  for ((i = 0; i < loops; i++)); do
    sleep 0.5
    sz=$(stat -c%s "$LOG" 2>/dev/null || echo 0)
    if [ "$sz" -gt "$before" ]; then
      if tail -c +$((before + 1)) "$LOG" | grep -aFq -- "$pat"; then
        return 0
      fi
    fi
    if ! kill -0 "$SPD_PID" 2>/dev/null && ! pgrep -x spd_dump >/dev/null; then
      log "SPD_DIED while waiting [$pat]"
      tail -c 2000 "$LOG" 2>/dev/null | tr '\r' '\n' | tail -20 | tee -a "$RUN_LOG"
      return 1
    fi
  done
  log "TIMEOUT_WAITING[$pat]"
  tail -c 2000 "$LOG" 2>/dev/null | tr '\r' '\n' | tail -20 | tee -a "$RUN_LOG"
  return 1
}

send_cmd() {
  timeout 10 bash -c 'printf "%s\n" "$1" > "$2"' _ "$1" "$FIFO"
}

log "WAIT_UNPLUG: unplug USB and power OFF the phone"
unplug_deadline=$(( $(date +%s) + 300 ))
while lsusb -d 1782:4d00 >/dev/null 2>&1; do
  if [ "$(date +%s)" -ge "$unplug_deadline" ]; then
    log "NO_UNPLUG: still seeing 1782:4d00 after 300s"
    exit 2
  fi
  sleep 0.1
done
log "UNPLUGGED"

log "WAIT_BROM: power OFF phone, hold VOL+ and plug USB"
if ! wait_brom "$BROM_TIMEOUT"; then
  log "NO_BROM after ${BROM_TIMEOUT}s"
  exit 3
fi
log "BROM_APPEARED"

READY=0
for attempt in 1 2 3 4 5; do
  sleep 0.5
  start_session
  if wait_done "FDL2 >" 90; then
    READY=1
    break
  fi
  log "HANDSHAKE_RETRY attempt=$attempt"
  kill "$SPD_PID" 2>/dev/null || true
  kill "$HOLDER_PID" 2>/dev/null || true
  if ! wait_brom 15; then
    log "BROM_GONE"
    break
  fi
  log "BROM_REAPPEARED"
done

if [ "$READY" != 1 ]; then
  log "FDL2_FAILED"
  kill "$SPD_PID" 2>/dev/null || true
  kill "$HOLDER_PID" 2>/dev/null || true
  exit 4
fi
log "FDL2_READY"

rm -f "$CHK"
log "WRITE $PARTITION ..."
if ! send_cmd "write_part $PARTITION $IMAGE"; then
  log "SEND_WRITE_FAILED"
  exit 9
fi
if ! wait_done "Write Part Done: $PARTITION" 300; then
  log "WRITE_FAILED: reset NOT sent; inspect $LOG"
  exit 10
fi
log "WRITE_OK"

log "READBACK full ..."
if ! send_cmd "read_part $PARTITION 0 $SIZE_HEX $CHK"; then
  log "SEND_READ_FAILED"
  exit 11
fi
if ! wait_done "Read Part Done: $PARTITION+0x0, target: $SIZE_HEX, read: $SIZE_HEX" 300; then
  log "READ_FAILED"
  exit 11
fi
sleep 1

[ -f "$CHK" ] || { log "READBACK_FILE_MISSING"; exit 11; }
GOT=$(md5sum "$CHK" | cut -d' ' -f1)
log "readback md5: $GOT"
log "expected   : $EXPECT_MD5"
if [ "$GOT" = "$EXPECT_MD5" ]; then
  log "MD5_MATCH"
  send_cmd "reset" || true
  log "RESET_SENT"
  sleep 1
  kill "$HOLDER_PID" 2>/dev/null || true
  log "DONE_OK"
  exit 0
else
  log "MD5_MISMATCH - DO NOT BOOT, reset NOT sent; session kept for inspection"
  exit 12
fi
