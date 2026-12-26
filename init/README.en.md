# Init payload (`adb_debug.prop`) for `vendor_boot_a`

**Русский: [README.md](README.md) | English**

`adb_debug.prop` lives at the root of the `vendor_boot_a` ramdisk and is picked up by Android init (crDroid GSI). It does not depend on `ro.debuggable=1`: commands are run as root via `u:r:phhsu_daemon:s0 root --`.

## What the payload does

1. **ADB keys** on `post-fs-data` and `on boot`: creates `/data/misc/adb/adb_keys` with your public key, sets owner `1000:2000`, modes `2750/0640`, context `u:object_r:adb_keys_file:s0`.
2. **HWC patch + bind mount** on `post-fs-data` and again on `early-boot`: copies `/vendor/lib64/hw/hwcomposer.unisoc.so` to `/data/local/tmp/x6528b/`, writes an 8-byte no-op at offset `264816` (`AACAUsADX9Y=` = `mov w0,#0; ret`), sets context `u:object_r:vendor_file:s0`, and bind-mounts it over the vendor file. Writes `status.txt` / `retry_status.txt` with sha256 and the mount line.
3. **9 PQ/CM resets** in the background after boot: raw `08 00 00 00` to `/sys/class/display/dispc0/PQ/disable` with delays 1,1,1,2,4,8,16,32,64 s (~128 s total), log `/data/local/tmp/x6528b/cm_disable.log`.
4. **Root helper** on `on boot`: an infinite loop that, when `/data/local/tmp/root_cmd.sh` appears, moves it to `root_cmd.run`, executes it with `/system/bin/sh`, writes output to `/data/local/tmp/root_out.txt`, and appends `DONE`.
5. **Diagnostics** on `on boot`: `diag.txt` (id, uname, cmdline, caps, backlight) and `dmesg.txt` in `/data/local/tmp/x6528b/`.

> The runtime watchdog `pq_watch.sh` is **not** started automatically by this payload (this is how V13b was verified). After every reboot, run `scripts/display/start_watch_host.sh`.

## Building `adb_debug.prop`

```bash
python3 tools/render_adb_debug_prop.py \
  --key-file ~/.android/adbkey.pub \
  --out adb_debug.prop

grep -F '$' adb_debug.prop && echo 'BAD: dollar sign found' || echo OK
grep -F '__ADB_KEY__' adb_debug.prop && echo 'BAD: placeholder left' || echo OK
```

The script:
- substitutes the full `adbkey.pub` line (base64 + comment) into the single placeholder in the template body;
- rejects keys containing newlines, single quotes, or `$`;
- verifies that the final file has no `$` and no leftover `__...__` placeholders.

**Why no `$`:** Android init expands `$...` as a property reference before passing the string to the shell, so a stray `$` breaks the whole payload.

## Embedding into `vendor_boot_a`

Put the rendered `adb_debug.prop` at the **root of the ramdisk** (next to `init`, `default.prop`, `first_stage_ramdisk`). General outline:

1. Take **your own** stock `vendor_boot.img` for X6528B (a 100 MiB AVB image; do not modify `vbmeta`).
2. Unpack `vendor_boot` with the tool used by your firmware (unpack vendor_boot + unpack ramdisk: lz4 → cpio).
3. Add `adb_debug.prop` to the root of the unpacked ramdisk while preserving permissions/ownership and the cpio format.
4. Repack the ramdisk and vendor_boot, preserving the expected 100 MiB size (`0x6400000`) and a valid AVB footer/image structure.
5. Verify that `vendor_boot_b` and all `vbmeta*` remain stock (`scripts/audit_partitions.sh`), then flash `vendor_boot_a` via BROM with readback verification after human confirmation.

This repository does not include a vendor_boot unpack/repack script: the exact offsets and footer format depend on the image and firmware version, and proprietary binaries are not included. Use a proven tool, compare size/structure, and verify boot; when in doubt, save the current `vendor_boot_a` for rollback.

Reference: the verified V13b `vendor_boot_a` was 100 MiB with md5 `088784456c8dd4012a7df9ba7a7d0295`, sha256 `865c1260120a1c69f3e6772c120f59ad4399d70546ed619feb92644d70c5c3e8`; your image with a different key/changes will have different hashes — record them in your report.

## If the root helper does not appear

- Check that slot `_a` is active and the kernel/ramdisk actually comes from the patched `vendor_boot_a`: `getprop ro.boot.slot_suffix`, `uname -a`.
- Check that `phhsu_daemon`/its context exists: `adb shell 'ps -ef | grep -i phhsu'`, `ls -la /data/local/tmp/x6528b/`.
- Inspect `status.txt`, `retry_status.txt`, `mount.err`, `chcon.err`, `dmesg`.
- Make sure `vendor_boot_a` was not corrupted during packing (size exactly 100 MiB).
