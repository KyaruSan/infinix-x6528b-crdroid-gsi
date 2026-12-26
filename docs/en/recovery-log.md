# Recovery timeline (sanitized)

**Русская версия: [../recovery-log.md](../recovery-log.md) | English**

Device: **Infinix Hot 40i X6528B** (Unisoc UMS9230 / T606, UFS, slot `a`). Donor firmware: stock OP `X6528B-OP-250917V573` (Android 13). Goal: a working **crDroid GSI 11.17 (Android 15, microG)** with NV/IMEI preserved, working display, camera/flash/Bluetooth, and a custom boot logo.

This timeline has been cleaned of personal paths, PC names, keys, IMEI/MAC, and serial numbers. Exact dates/times are MSK, December 2026.

## Stage 1. Tooling preparation

- `adb`/`fastboot`, `libusb`, `python-pyusb`, `p7zip`, compiler.
- Built `spd_dump` from [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash).
- udev rule for `1782:4d00/4d10/4d11` (uaccess), dmesg/lsusb/udevadm loggers.

## Stage 2. Diagnostics (December 24, ~03:00–06:30)

- The phone bootlooped and initially did not enumerate over USB.
- Testing with another cable/port/phone confirmed the cable and PC port were fine.
- After charging and timing attempts, the phone enumerated as `1782:4d00`, `bcdDevice=2.02` — **BROM**.
- Important observation: a booted system/bootloader may expose `1782:4d00` with `bcdDevice=2416` (`Sprd Gadget Serial`); this is **not** BROM and must disappear first.

## Stage 3. Stock firmware and loaders (December 24–25)

- Found and downloaded stock firmware `X6528B-OP-250917V573` (~4.5 GB 7z, PAC ~6.28 GB) and extracted it (48 files).
- FDL addresses: FDL1 `0x65000800`, FDL2 `0x9EFFFE00`.
- Stock FDL2 hit the SLA gate (`0x00FE`). Following TomKing062's recipe, patched loaders were built from **our own** stock files:
  - `fdl1-dl.bin`: NOP the `data_exec` check at file `0x9e98`;
  - `fdl2-dl.bin`: NOP 12 instructions of the SLA gate (`0x12cdc`) + change the partition-list helper branch (`0x5f318`: `b 0x5f328` → `b 0x5f340`).
- A read-only session dumped the GPT (73 partitions) and NV/calibration backups (~137 MB, 17 partitions): `prodnv`, `miscdata`, `misc`, `l_fixnv1/2_a/b`, `l_runtimenv1/2`, `l_deltanv_a/b`, `persist`, `calinv`, `tkv_a/b`, `tranfs`. **NV was never flashed.**
- Flashed only slot `a` (plus `_b` for boot/AVB partitions): `super`, `boot`, `vendor_boot`, `dtbo`, `vbmeta*`, modem/DSP. `logo`/`fbootlogo` were not touched. `misc` — only the BCB command was cleared, slot `a` preserved.
- After `reset`, the device booted into recovery due to old `userdata`; factory reset → booted stock Android 13. `vbmeta_a/b` matched stock; all writes completed with `Write Part Done`/`Force Write ... Done`.

## Stage 4. crDroid GSI and display (December 25–26)

- Installed crDroid GSI 11.17 (Android 15 microG) into `super`/system.
- Flashed `vendor_boot_a` with a patched ramdisk. Through V1–V13b the following were solved:
  - black screen: NOP `SET_COLOR_TRANSFORM` in `hwcomposer.unisoc.so` (offset `264816`, bytes `00 00 80 52 c0 03 5f d6`);
  - PQ/CM: raw `08 00 00 00` to `PQ/disable`, 9 boot resets, and a runtime watchdog;
  - ADB access with `ro.debuggable=0`: `adb_debug.prop` with `adb_keys` and a root helper;
  - verified: V13b (`vendor_boot_a` sha256 `865c1260...70c5c3e8`, md5 `088784456c8dd4012a7df9ba7a7d0295`) — stable boot, `verifiedbootstate=green`, slot `_a`.
- Found the trigger for the recurring black screen: enabling “Reduce bright colors” (`reduce_bright_colors_activated=1`) → `PQ/enable=08 00 00 00`. Fixed by disabling the setting + resetting PQ + starting the watchdog.
- Auto-brightness does not work on GSI: the `stk33562` sensor exists, but `mAutoBrightnessAvailable=false`, `lux=-1`.

## Stage 5. Software and peripherals (December 26)

- microG: `com.google.android.gms` is microG `0.3.15.250932`, `com.android.vending` is FakeStore `0.3.15.40226`; F-Droid installed.
- Installed: Aurora Store 4.8.6, F-Droid 2.0.3, Firefox 162.0.2 arm64, Hiddify 5.9.15 arm64, Gboard 16.5.2 beta arm64; Gboard enabled as the default IME.
- Bluetooth verified: adapter with a local MAC address, WCN/ttyBT firmware starts, headphones connect and play. LE timeouts with some models are due to the remote device.

## Stage 6. Custom logo (December 26)

- Dumped `logo` (8 MiB) and `fbootlogo` read-only; the previous custom logo was saved (sha256 `d041ccc6...e926cdc`).
- Reverse-engineered the format: 44-byte header, 5 gzip-BMP 720×1612 frames, frame 3 is the boot logo.
- Built and flashed via BROM (readback MD5 matched) a 100%-width variant, then, at the user's request, an **80%** variant (576×599 centered; MD5 `1f7e2127010a72e85ba3c645a119d71f`, sha256 `d2928ee3...07da448`). The PQ watchdog was restarted after each reboot.

## Result

- The phone boots crDroid GSI Android 15 microG, slot `a`, `green`.
- IMEI/NV/calibrations preserved (backups kept on HDD, not in the repository).
- Display works reliably: HWC bind mount + PQ boot payload + runtime watchdog (restart after reboot).
- Camera, flash, Bluetooth, APK installation, microphone/audio verified.
- All vbmeta images and chains are stock, `flags=0`; `fbootlogo` and bootloaders untouched.
- Total calendar time was ~58 hours (December 24–26), with roughly 20–25 hours of active work.
