# AI agent playbook: Infinix Hot 40i X6528B + crDroid GSI

**Русская версия: [../agent-playbook.md](../agent-playbook.md) | English**

This document is a step-by-step workflow for an agent continuing work on an **Infinix Hot 40i X6528B** (Unisoc UMS9230, UFS, slot `a`) after recovery and installation of **crDroid GSI 11.17 (Android 15, microG)**. Read `AGENTS.en.md` and `README.en.md` first.

## 1. Hard rules (never violate)

1. **Any block-partition write requires fresh explicit human confirmation.** The confirmation must name the partition, image/file, size, and MD5. One confirmation = one write. Never carry a confirmation over from a previous task.
2. **Never write** NV/calibration or critical partitions: `prodnv`, `fixnv*`, `runtimenv*`, `deltanv*`, `l_fixnv*`, `l_runtimenv*`, `l_deltanv*`, `persist`, `miscdata`, `calinv`, `tranfs`, `tkv*`. Also do not touch `splloader`, `uboot*`, `trustos*`, `sml*`, `teecfg*`, `fbootlogo`, `vbmeta*`, `misc`, `userdata`, `metadata`, `blackbox`, `sysdumpdb` without a separate decision. `scripts/flash_partition_brom.sh` blocks these names.
3. **`vbmeta_a/b` and all five `vbmeta_*_a/b` chains remain stock:** `flags=0`, `SHA256_RSA4096` signature. Do not flash custom vbmeta images or change `flags`.
4. **Never publish/commit:** firmware (`super.img`, `boot.img`, `vendor_boot.img`, `logo.bin`, GSI), `spd_dump`, FDL, NV/IMEI backups, `adbkey*`, `adb_debug.prop` with a real key, or dumps with serial numbers/MAC addresses. See `.gitignore`.
5. **Do not touch the cable during a BROM session.** Physical actions (power off completely, hold Vol+, plug USB, keep holding until reboot) are performed by the human. On any anomaly — stop and report.
6. **Never claim success without command evidence:** `MD5_MATCH` + `DONE_OK` for BROM; matching sha256 for partitions; `PQ/enable = 00 00 00 00` and a live watchdog PID for the display.

## 2. Quick state diagnostics

```bash
adb devices
adb shell 'getprop sys.boot_completed; getprop ro.boot.slot_suffix; getprop ro.boot.verifiedbootstate'
lsusb -d 1782:4d00
for d in /sys/bus/usb/devices/*; do
  [ -f "$d/idVendor" ] || continue
  [ "$(cat "$d/idVendor")" = 1782 ] && \
    echo "$d $(cat "$d/idProduct") bcd=$(cat "$d/bcdDevice")"
done
```

- `1782:4d00` with `bcdDevice=0202` is real BROM.
- `bcdDevice=2416` (`Sprd Gadget Serial`) is not BROM; it is a USB gadget from the booted/half-booted system. Wait for it to disappear.
- If ADB is online, the system is booted. The slot must be `_a`, `verifiedbootstate=green`.

## 3. Root helper

The payload from `init/adb_debug.prop.template` in `vendor_boot_a` runs a root helper: it watches `/data/local/tmp/root_cmd.sh`, moves it to `root_cmd.run`, executes it via `/system/bin/sh` as root (`u:r:phhsu_daemon:s0`), writes stdout/stderr to `/data/local/tmp/root_out.txt`, and appends `DONE`.

To run your own device-side script:

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
```

The script removes the old `root_out.txt`, atomically places the new `root_cmd.sh`, waits for `DONE`, and prints the output. Do not run interactive/infinite commands through the helper (for the watchdog use `nohup`/`exec_background`).

Runtime script directory: `/data/local/tmp/x6528b/` (`mkdir -p`, `chmod 0777` if needed). Older device setups may still use `/data/local/tmp/v12/` — it is just the previous directory name.

## 4. Partition audit (read-only)

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
cat /tmp/x6528b_audit/parts_audit.txt
```

Expected values for X6528B-OP-250917V573 are in `docs/en/avb-partitions.md`. Key points:

- `vbmeta_a` and `vbmeta_b` sha256 = `ec13d9e8...811ec`;
- all `vbmeta_*_a/b` pairs match each other, `flags=0`, `SHA256_RSA4096`;
- `boot_a = boot_b` = stock `boot.img`;
- `vendor_boot_b` = stock `vendor_boot.img`; `vendor_boot_a` is patched (hash depends on your V13b/new build);
- `fbootlogo` = stock; `misc` has no `boot-recovery`;
- `logo` is your custom image (or stock if unchanged).

If any `vbmeta*` hash does not match stock — **stop**, do not flash anything, investigate.

## 5. Display: verification and watchdog

Read `PQ/enable` only through `od` (never `cat`):

```bash
scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh
# or check without writing:
# adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'
```

Start/restart the runtime watchdog after every reboot:

```bash
scripts/display/start_watch_host.sh
```

It prints `watchdog_pid=...` and `pq_enable= 00 00 00 00`. Also verify:

```bash
adb shell 'settings get secure reduce_bright_colors_activated'
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'tail -5 /data/local/tmp/x6528b/pq_watchdog.log'
```

Expected: `reduce_bright_colors_activated=0`, a bind-mount line for `hwcomposer.unisoc.so`, and `start` / `fixed from 08000000` lines in the watchdog log. If the watchdog PID dies after a reboot, that is expected; start it again. Details and root cause: `docs/en/display-fix.md`.

**Do not enable** in the UI: Reduce bright colors, Extra dim, Night Light, LiveDisplay, color filters/inversion — they re-enable PQ/CM and can black out the screen.

## 6. Writing one partition through BROM

### 6.1 Pre-flight (read-only)

1. Make sure the phone booted into Android, ADB is online, slot is `_a`, `verifiedbootstate=green`.
2. Save a backup of the current partition content (root-helper `dd` to `/data/local/tmp/x6528b/backup_<part>.img` and `adb pull`), or BROM `read_part` in a separate read-only session.
3. Prepare the image, **zero-padded to the full partition size** (e.g. `logo` = 8 MiB = `0x800000`).
4. Compute `md5sum` and `sha256sum`; run `validate` for the logo image.
5. Check that the partition name is not in the blocklist.
6. Tell the human (in Russian, if that is the user's language) what partition, image, size, and MD5 will be written, that readback verification will be performed, and request explicit confirmation. **Wait for the reply.**

### 6.2 Launch after confirmation

```bash
export SPD_DUMP=/path/to/spd_dump
export FDL1=/path/to/fdl1-dl.bin
export FDL2=/path/to/fdl2-dl.bin

scripts/flash_partition_brom.sh \
  --partition logo \
  --image /path/to/logo_new.img \
  --size 0x800000 \
  --md5 <EXPECTED_MD5> \
  --confirm-write
```

The script:

1. validates partition name, image size and MD5;
2. waits for any `1782:4d00` to disappear (`WAIT_UNPLUG`) while the human powers off the phone and unplugs USB;
3. waits for real BROM (`bcdDevice=0202`) up to `--brom-timeout` seconds;
4. starts `spd_dump` via a FIFO and retries the FDL1/FDL2 handshake up to 5 times;
5. writes **only the specified partition**, waits for `Write Part Done: <part>`;
6. reads the whole partition back and compares MD5;
7. sends `reset` only on `MD5_MATCH`.

Phone procedure: **fully power off**, hold **Vol+** (sometimes Vol− or both), plug in USB, and keep holding until the phone reboots by itself. Do not touch the cable until `DONE_OK`.

### 6.3 After BROM

1. Wait for ADB (`adb get-state`), verify `sys.boot_completed=1`, slot `_a`, `verifiedbootstate=green`.
2. Start the display watchdog: `scripts/display/start_watch_host.sh`.
3. Verify the target partition (hash via root helper or BROM readback).
4. On failure:
   - `MD5_MISMATCH` — **reset was not sent**, the session is kept for inspection; do not unplug the cable, report to the human, inspect the session log;
   - `NO_BROM`/`FDL2_FAILED` — check `lsusb`, `dmesg`, ask the human to re-enter BROM; do not change the script blindly;
   - `WRITE_FAILED`/`READ_FAILED` — inspect `session.log`; do not write anything again without a plan.

## 7. Boot logo

```bash
# extract the current image
python3 tools/logo_builder.py extract current_logo.img /tmp/logo_frames

# build a new one: frame 3 (boot), 80% width, centered
python3 tools/logo_builder.py build \
  --base current_logo.img \
  --image art.png \
  --out logo_new.img \
  --width-ratio 0.80

python3 tools/logo_builder.py validate logo_new.img
md5sum logo_new.img
```

Always save the current `logo` (read-only dump) before writing. Change only frame 3; do not touch frames 0/1/2/4 (charging). After writing, verify readback MD5 and ask the human to look at the boot screen. Format details: `docs/en/logo-format.md`.

## 8. Pre-report verification

Minimum evidence:

```bash
bash -n scripts/flash_partition_brom.sh scripts/root_helper/push_and_run.sh scripts/display/start_watch_host.sh
python3 -m py_compile scripts/avb_header_info.py tools/logo_builder.py tools/make_patched_loaders.py tools/render_adb_debug_prop.py
```

On the device:

```bash
adb shell 'getprop sys.boot_completed; getprop ro.boot.slot_suffix; getprop ro.boot.verifiedbootstate'
adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'
adb shell 'cat /data/local/tmp/x6528b/pq_watchdog.pid; cat /data/local/tmp/x6528b/pq_watchdog.log'
```

In the report: what was written (or not written), which checks passed (with numbers/hashes), where backups are, what limitations remain. Keep it brief, in the user's language.
