# Black screen on crDroid GSI: root cause and fix

**Русская версия: [../display-fix.md](../display-fix.md) | English**

## Symptom

After booting crDroid GSI 11.17 (Android 15 microG) on Infinix Hot 40i X6528B, the screen is black (backlight/panel may be alive, but there is no image). Rebooting does not always help and does not fix it permanently; enabling certain brightness/color settings blacks out the screen again.

## Root cause

The stock `hwcomposer.unisoc.so` combined with enabled PQ/CM (`PQ/enable = 08 00 00 00`, color management / enhance) produces a black screen on GSI. Kernel log signs: `enhance module` messages, and `/sys/class/display/dispc0/PQ/enable` becomes `08 00 00 00` instead of `00 00 00 00`.

Three things that re-enable PQ/CM:
- “Reduce bright colors” (`reduce_bright_colors_activated`);
- Extra dim;
- Night Light / LiveDisplay;
- color filters, inversion.

**Auto-brightness** does not actually work on this GSI: the `stk33562` light sensor exists, but `DisplayPowerController` reports `mAutoBrightnessAvailable=false`, `lux=-1`. Only manual brightness works. This is not the cause of the black screen, but a separate GSI limitation.

## Fix 1: HWC no-op for `SET_COLOR_TRANSFORM`

In `/vendor/lib64/hw/hwcomposer.unisoc.so`, at file offset **264816** (`0x40a70`), replace 8 bytes with:

```asm
mov w0, #0
ret
```

Bytes: `00 00 80 52 c0 03 5f d6`; base64: `AACAUsADX9Y=`.

Expected sha256 of the resulting patched library (V13b): `a2f70dff1173724f97b1884afab9ba404e3b0811c4f8c7cf39e456e34050f84f`.

Runtime verification:

```bash
echo 'AACAUsADX9Y=' | base64 -d | xxd          # 0000 8052 c003 5fd6
sha256sum /data/local/tmp/x6528b/hwcomposer.unisoc.so
grep hwcomposer /proc/mounts
```

The payload in `init/adb_debug.prop.template` copies the stock library to `/data/local/tmp/x6528b/`, patches it, and bind-mounts it over `/vendor/lib64/hw/hwcomposer.unisoc.so` on `post-fs-data` and again on `early-boot`. The file gets context `u:object_r:vendor_file:s0`, owner `0:0`, mode `0644`.

## Fix 2: raw write to `PQ/disable`

Disabling PQ/CM is a write of **raw 4 bytes** `08 00 00 00` to `/sys/class/display/dispc0/PQ/disable`:

```sh
echo 'CAAAAA==' | base64 -d > /sys/class/display/dispc0/PQ/disable
```

- Do not use plain `echo 08 00 00 00` as text: it must be binary `08 00 00 00` with no newline.
- Reading `PQ/enable` state is safe only via `od -An -tx1`; **do not** use `cat` on PQ nodes (unnecessary PQ reads may have side effects).
- The boot payload performs 9 PQ resets with delays 1,1,1,2,4,8,16,32,64 s (~128 s) after start and writes `cm_ok` to `/data/local/tmp/x6528b/cm_disable.log`.

One-shot manual reset through the root helper:

```bash
scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh
```

## Fix 3: runtime watchdog

The boot payload stops resetting PQ after ~2 minutes, and the user may later enable “reduce bright colors”/night mode. Therefore a watchdog runs during the current boot:

```bash
scripts/display/start_watch_host.sh
```

It places `scripts/display/pq_watch.sh` into `/data/local/tmp/x6528b/`, starts it through the root helper, and prints the PID + current `PQ/enable`. Every 2 seconds the watchdog reads `PQ/enable` via `od`; if the value is not `00000000`, it writes `CAAAAA==` (raw `08 00 00 00`) to `PQ/disable` and adds `fixed from 08000000` to the log.

**Limitation:** the watchdog lives only until reboot. It must be started again after every reboot. The V13b ramdisk boot payload does not start it automatically (V13b was verified with manual startup after reboot).

## State verification

```bash
adb shell 'settings get secure reduce_bright_colors_activated'   # 0
adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'      # 00 00 00 00
adb shell 'cat /data/local/tmp/x6528b/pq_watchdog.pid; cat /data/local/tmp/x6528b/pq_watchdog.log'
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'sha256sum /vendor/lib64/hw/hwcomposer.unisoc.so'
```

If the screen went black due to “reduce bright colors”: turn the setting off (`reduce_bright_colors_activated=0`), run `pq_disable_once.sh` or wait for the watchdog (≤2 s), and verify `PQ/enable`.

## What not to do

- Do not enable Reduce bright colors / Extra dim / Night Light / LiveDisplay / color filters.
- Do not blindly write other values to `PQ/*` or write to unrelated display nodes.
- Do not try to “fix” this by flashing vbmeta/bootloaders: the fix is local to vendor HWC + sysfs.
