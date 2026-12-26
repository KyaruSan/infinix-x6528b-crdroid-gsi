# Troubleshooting / pitfalls

**Русская версия: [../troubleshooting.md](../troubleshooting.md) | English**

## BROM and `spd_dump`

### `1782:4d00` is present, but handshake fails / `LIBUSB_ERROR_TIMEOUT`

- Check `bcdDevice`: real BROM is `0202`. `2416` is `Sprd Gadget Serial`, not BROM.
- The flash script first waits for any `1782:4d00` to disappear, then waits for a new BROM with `0202`.
- If EP0 does not respond, ask the human to replug/adjust the cable and re-enter BROM: power off completely, hold **Vol+** (sometimes Vol− or both), plug in USB, keep holding until reboot.
- Do not touch the cable during a write.

### FDL1 loads, but FDL2 does not start / the phone reboots

- `scripts/flash_partition_brom.sh` makes up to 5 handshake attempts and waits for BROM to reappear. On `FDL2_FAILED`, inspect `session.log` and verify that you are using the correct patched FDL loaders from **your own** X6528B firmware.
- Error `0x00FE` during read/write means the stock FDL2 SLA gate is active; use the patched loaders.

### `NO_UNPLUG`

The script still sees `1782:4d00` (BROM or gadget) and will not start waiting for a new BROM. Ask the human to unplug USB and power the phone off completely; if it is stuck in gadget mode, force power off with a long Power press.

### `MD5_MISMATCH`

The script **does not send reset**, and the session stays open for inspection. Do not unplug the cable, do not reboot the phone, report to the human; check `session.log`, `readback.bin`, and the image size (must equal the partition size) and `--size`.

### `IMGFILE` has the wrong length

The image must be zero-padded to the full partition size. For `logo`, that is exactly 8,388,608 bytes (`0x800000`).

## Root helper and ADB

### ADB does not see the phone / `unauthorized`

- Check `adb devices`, `sys.boot_completed`, and the slot.
- The ADB key must be present in the `adb_debug.prop` payload (`/data/misc/adb/adb_keys`, owner `1000:2000`, mode `0640`, context `adb_keys_file`).
- After rendering `adb_debug.prop`, always run `grep -F '$' adb_debug.prop` — it must be empty. A `$` in the payload breaks init commands.

### `root_cmd.sh` is not executed

- The root helper is started from the ramdisk payload; verify that slot `a` with the patched `vendor_boot_a` is active and that `phhsu_daemon`/context `u:r:phhsu_daemon:s0` exists in the system.
- Check `/data/local/tmp/root_out.txt`, `/data/local/tmp/root_cmd.run`, `ps -ef | grep -E 'root_cmd|phhsu'`, `dmesg`.
- `push_and_run.sh` removes the old `root_out.txt`, places `root_cmd.sh` via `root_cmd.push` + `mv`, and waits for the `DONE` line.

### Root helper works, but direct `dd` to a block device fails

This is expected: SELinux is enforcing and the `phhsu_daemon` context may lack block-write permission. Partition writes go only through BROM; use the root helper for read-only diagnostics, sysfs, and `/data/local/tmp`.

## Display

### Black screen after boot

- Check `od -An -tx1 /sys/class/display/dispc0/PQ/enable`: it must be `00 00 00 00`. If it is `08 00 00 00`, run `pq_disable_once.sh` or start the watchdog.
- Check the bind mount: `grep hwcomposer /proc/mounts`; `/data/local/tmp/x6528b/status.txt` and `retry_status.txt` contain sha256 and the mount line.
- Verify that the patch is applied in `/vendor/lib64/hw/hwcomposer.unisoc.so` (patched V13b library sha256: `a2f70dff...050f84f`).

### Screen went black after enabling a setting

Almost certainly “Reduce bright colors” (`reduce_bright_colors_activated=1`), Extra dim, Night Light, LiveDisplay, or a color filter was enabled. Turn it off:

```bash
adb shell 'settings put secure reduce_bright_colors_activated 0'
```

and reset PQ (`scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh`). The watchdog does this automatically within ~2 s if it is running.

### The watchdog does not work after reboot

This is by design in the verified V13b: the runtime watchdog is not started by the boot payload. Run `scripts/display/start_watch_host.sh`; verify the PID is alive and the log contains `start`. The boot payload only does 9 resets over ~128 s.

### Auto-brightness does not work

GSI limitation: the `stk33562` sensor exists, but `DisplayPowerController` reports `mAutoBrightnessAvailable=false`, `lux=-1`. Manual brightness works.

### Splash is too large/small

Change `--width-ratio` in `tools/logo_builder.py build` (for example 0.65–0.80) and optionally `--x/--y`. After building — run `validate`, compute the new MD5, and get separate confirmation for the write.

## Camera, flash, Bluetooth, audio

- Camera/flash are verified after GSI installation; some builds may need a camera/media service restart.
- Bluetooth: the adapter must be ON and the WCN/ttyBT firmware must start. LE timeouts with specific headphones may be a remote-device issue, not the phone; test with another headset.
- If audio/microphone is lost after GSI installation, verify that modem/DSP partitions were flashed from the stock PAC and were not overwritten.

## microG and apps

- This build has no real Google Play Services/Play Store: `com.google.android.gms` is microG, `com.android.vending` is FakeStore. This is expected.
- To install APKs use Aurora Store/F-Droid or `adb install -r`. On signature mismatch, uninstall the old version (data will be lost).
- Gboard: enable it in input settings and select it as the default IME; add the Russian layout in Gboard settings.

## Boot logo

- `validate` must report 5 gzip frames 720×1612 24-bit and a zero tail; otherwise do not flash.
- `logo` is not mounted and must not appear in `/proc/mounts`.
- Do not confuse it with `fbootlogo` (a separate partition with a different picture format/size) — do not touch it.
