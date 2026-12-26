# Patch `hwcomposer.unisoc.so`: `SET_COLOR_TRANSFORM` → no-op

**Русская версия: [hwc_set_color_transform_noop.md](hwc_set_color_transform_noop.md) | English**

## Why

On crDroid GSI 11.17 (Android 15 microG), the stock Unisoc HWC with PQ/CM enabled (`PQ/enable = 08 00 00 00`) blacks out the display. One of the two components of the fix is turning `SET_COLOR_TRANSFORM` into a harmless no-op so HWC does not activate color transform/PQ when the related settings are enabled.

## What to change

On-device file: `/vendor/lib64/hw/hwcomposer.unisoc.so` (stock from your X6528B-OP-250917V573 firmware).

At file offset **264816** (`0x40A70`), replace 8 bytes with:

```text
00 00 80 52 c0 03 5f d6
```

This is AArch64:

```asm
mov w0, #0
ret
```

Base64 (for `echo ... | base64 -d`): `AACAUsADX9Y=`

Expected sha256 of the **patched** library (V13b): `a2f70dff1173724f97b1884afab9ba404e3b0811c4f8c7cf39e456e34050f84f`.

> The offset was verified on the specific stock library from X6528B-OP-250917V573. If your firmware/library version differs, do not blind-patch the same offset — first verify with a disassembler that it really is `SET_COLOR_TRANSFORM`, or use only the sysfs PQ fix.

## How it is applied

The payload in `init/adb_debug.prop.template` does this at boot:

```sh
cp /vendor/lib64/hw/hwcomposer.unisoc.so /data/local/tmp/x6528b/hwcomposer.unisoc.so
echo 'AACAUsADX9Y=' | base64 -d | dd of=/data/local/tmp/x6528b/hwcomposer.unisoc.so bs=1 seek=264816 conv=notrunc
chown 0:0 /data/local/tmp/x6528b/hwcomposer.unisoc.so
chmod 0644 /data/local/tmp/x6528b/hwcomposer.unisoc.so
chcon u:object_r:vendor_file:s0 /data/local/tmp/x6528b/hwcomposer.unisoc.so
mount --bind /data/local/tmp/x6528b/hwcomposer.unisoc.so /vendor/lib64/hw/hwcomposer.unisoc.so
```

`post-fs-data` performs the main attempt; `early-boot` retries if the bind mount is not active yet.

## Verification

```bash
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'sha256sum /vendor/lib64/hw/hwcomposer.unisoc.so /data/local/tmp/x6528b/hwcomposer.unisoc.so'
adb shell 'cat /data/local/tmp/x6528b/status.txt; cat /data/local/tmp/x6528b/retry_status.txt'
```

- `/proc/mounts` must contain a bind-mount line for `.../hwcomposer.unisoc.so` over `/vendor/lib64/hw/hwcomposer.unisoc.so`.
- Both sha256 values must match `a2f70dff...050f84f` (V13b) if you use the same stock library.

## Rollback

Reboot the phone: the bind mount lives only in the current boot; without the payload, the stock library from vendor is used. If the patched file on disk is not needed, remove `/data/local/tmp/x6528b/hwcomposer.unisoc.so` and reboot. The `vendor` partition itself is not modified.
