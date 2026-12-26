#!/system/bin/sh
# Read-only partition / AVB audit for Infinix Hot 40i X6528B.
# Run through the root helper: scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh
export PATH=/system/bin

DIR=/data/local/tmp/x6528b
OUT=$DIR/parts_audit.txt
HDR=$DIR/vbmeta_hdr
mkdir -p "$DIR" "$HDR" 2>/dev/null

chmod 0777 "$DIR" 2>/dev/null
chmod 0777 "$HDR" 2>/dev/null

{
  echo "=== date / slot / boot state ==="
  date
  echo "slot=$(getprop ro.boot.slot_suffix)"
  echo "verifiedbootstate=$(getprop ro.boot.verifiedbootstate)"
  echo "flash.locked=$(getprop ro.boot.flash.locked)"
  echo "boot_completed=$(getprop sys.boot_completed)"
  echo "debuggable=$(getprop ro.debuggable)"

  echo "=== block devices ==="
  for p in vbmeta_a vbmeta_b \
           vbmeta_system_a vbmeta_system_b \
           vbmeta_vendor_a vbmeta_vendor_b \
           vbmeta_product_a vbmeta_product_b \
           vbmeta_odm_a vbmeta_odm_b \
           vbmeta_system_ext_a vbmeta_system_ext_b \
           boot_a boot_b vendor_boot_a vendor_boot_b \
           init_boot_a init_boot_b dtbo_a dtbo_b \
           logo fbootlogo misc; do
    f=/dev/block/by-name/$p
    if [ -e "$f" ]; then
      dev=$(readlink -f "$f")
      sz=$(cat /sys/class/block/$(basename "$dev")/size 2>/dev/null)
      echo "$p -> $dev sectors=$sz"
    else
      echo "$p MISSING"
    fi
  done

  echo "=== vbmeta sha256 (full partitions) ==="
  for p in vbmeta_a vbmeta_b \
           vbmeta_system_a vbmeta_system_b \
           vbmeta_vendor_a vbmeta_vendor_b \
           vbmeta_product_a vbmeta_product_b \
           vbmeta_odm_a vbmeta_odm_b \
           vbmeta_system_ext_a vbmeta_system_ext_b; do
    f=/dev/block/by-name/$p
    if [ -e "$f" ]; then
      echo "$p $(dd if="$f" bs=4096 2>/dev/null | sha256sum | cut -d' ' -f1)"
      dd if="$f" of="$HDR/$p.hdr" bs=256 count=1 2>/dev/null
    fi
  done

  echo "=== boot / init_boot sha256 (up to 100 MiB) ==="
  for p in boot_a boot_b init_boot_a init_boot_b; do
    f=/dev/block/by-name/$p
    [ -e "$f" ] && echo "$p $(dd if="$f" bs=1M count=100 2>/dev/null | sha256sum | cut -d' ' -f1)"
  done

  echo "=== vendor_boot sha256 (up to 100 MiB) ==="
  for p in vendor_boot_a vendor_boot_b; do
    f=/dev/block/by-name/$p
    [ -e "$f" ] && echo "$p $(dd if="$f" bs=1M count=100 2>/dev/null | sha256sum | cut -d' ' -f1)"
  done

  echo "=== logo / fbootlogo / misc sha256 ==="
  for p in logo fbootlogo misc; do
    f=/dev/block/by-name/$p
    [ -e "$f" ] && echo "$p $(dd if="$f" bs=1M 2>/dev/null | sha256sum | cut -d' ' -f1)"
  done

  echo "=== misc non-zero bytes (expect only slot BCB metadata, no boot-recovery) ==="
  f=/dev/block/by-name/misc
  if [ -e "$f" ]; then
    dd if="$f" bs=1M 2>/dev/null | od -An -v -tx1 -w1 | awk '$1 != "00" {print NR-1, $1}' | head -64
    if dd if="$f" bs=1M 2>/dev/null | grep -aq "boot-recovery"; then
      echo "misc_has_boot_recovery=yes"
    else
      echo "misc_has_boot_recovery=no"
    fi
  fi

  echo "=== fbootlogo / logo not mounted ==="
  grep -E 'logo|fboot|misc' /proc/mounts || echo none

  echo "=== storage ==="
  df -h /data /cache 2>&1
} > "$OUT" 2>&1

chmod 0666 "$OUT" "$HDR"/*.hdr 2>/dev/null
chmod 0777 "$HDR" 2>/dev/null
echo AUDIT_DONE
