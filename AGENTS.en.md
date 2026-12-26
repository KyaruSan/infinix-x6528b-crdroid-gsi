# AGENTS.en.md — rules for AI agents

**Русский: [AGENTS.md](AGENTS.md) | English**

This repository contains tools and notes for Infinix Hot 40i **X6528B** (Unisoc UMS9230) running crDroid GSI 11.17 (Android 15 microG). Detailed playbook: [`docs/en/agent-playbook.md`](docs/en/agent-playbook.md).

## Hard prohibitions

1. **No partition writes without fresh explicit human confirmation.** Each new write needs a separate confirmation naming the partition, size, and image hash.
2. **Never write** NV/calibration partitions: `prodnv`, `fixnv*`, `runtimenv*`, `deltanv*`, `l_fixnv1_a`, `l_fixnv2_a`, `persist`, `miscdata`, `calinv`, `tranfs`, `tkv*`, or bootloaders `splloader`, `uboot*`, `trustos*`, `sml*`, `teecfg*`. `scripts/flash_partition_brom.sh` blocks them by default.
3. **Do not touch `fbootlogo` or the top-level/chained `vbmeta_*`**: they must remain stock (`flags=0`, stock signature). Verify hashes after operations.
4. **Do not publish/commit** proprietary binaries (firmware, `spd_dump`, FDL, `vendor_boot.img`, GSI, stock `logo.bin`), personal ADB keys, `adb_keys`, serial numbers, IMEI, MAC addresses, NV dumps, or logs with identifiers.
5. **Cable and BROM:** physical actions (power off, hold Vol+, plug USB, keep holding) are performed by the human. Do not touch the cable during a session. On any anomaly — stop and report.
6. **No “experiments” that write partitions.** For runtime checks use the root helper and `/data/local/tmp`, live bind mounts, without writing block devices.

## Mandatory technical rules

- **`adb_debug.prop`:** the payload must **not contain a `$` character** — Android init expands `$...` as properties and breaks commands. Generate the file only through `tools/render_adb_debug_prop.py`, and check `grep -F '$' adb_debug.prop` (must be empty).
- **Display:** read `PQ/enable` only via `od -An -tx1` (not `cat`). Reset by writing raw `08 00 00 00` to `/sys/class/display/dispc0/PQ/disable` (in scripts: `echo 'CAAAAA==' | base64 -d > ...`). Do not enable Reduce bright colors, night mode, color filters, or inversion — they re-enable CM and black out the screen.
- **PQ watchdog** (`scripts/display/pq_watch.sh`) lives only until reboot. After every reboot it must be started again through the root helper; the ramdisk boot payload only does 9 resets during the first ~2 minutes.
- **BROM:** the script must first wait until any `1782:4d00` disappears (`WAIT_UNPLUG`), then catch real BROM by `bcdDevice=0202` (not `Sprd Gadget Serial` `24.16`), retry FDL1/FDL2 automatically, and perform a **full readback with MD5 check** before `reset`.
- **Logo:** the `logo` partition contains 5 gzip-BMP frames, 720×1612 24-bit bottom-up; the boot logo is frame 3, frames 0/1/2/4 (charging) must not be changed. The image must always be zero-padded to 8 MiB. Before a new write, back up the current image (partition dump + `tools/logo_builder.py extract`). Every logo rewrite needs a separate confirmation.
- **Root helper:** put the script at `/data/local/tmp/root_cmd.sh`; the helper (started from ramdisk) moves it to `root_cmd.run`, writes output to `/data/local/tmp/root_out.txt`, and appends `DONE`. Do not run long interactive commands; check `root_out.txt`.
- **Verification:** never claim success without command output: `MD5_MATCH`/`DONE_OK` for BROM, matching sha256 for partitions, `PQ/enable = 00 00 00 00` and a live watchdog PID for the display. Before finishing, run `bash -n`, `python3 -m py_compile`, and the checks from `docs/en/agent-playbook.md`.

## Agent workflow

1. Read `README.en.md`, `docs/en/agent-playbook.md`, and the relevant doc for display/logo work.
2. Start with read-only diagnostics through the root helper (`scripts/root_helper/push_and_run.sh`).
3. If a partition write is needed: prepare the image, compute MD5/sha256, save a backup, briefly describe in the user's language what is being written where, and **request confirmation**. Do not perform the write before the human replies.
4. After confirmation — run the BROM script with readback, wait for boot, restart the display watchdog, verify `PQ/enable`, `sys.boot_completed`, slot, and hashes.
5. Report briefly: what was done, which checks passed, where backups are stored, which limitations remain.
