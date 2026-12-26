# Патч `hwcomposer.unisoc.so`: `SET_COLOR_TRANSFORM` → no-op

[English version](hwc_set_color_transform_noop.en.md)

## Зачем

На crDroid GSI 11.17 (Android 15 microG) стоковый HWC Unisoc при включённом PQ/CM (`PQ/enable = 08 00 00 00`) гасит дисплей в чёрный экран. Один из двух компонентов фикса — сделать `SET_COLOR_TRANSFORM` безвредным no-op, чтобы HWC не активировал color transform/PQ при включении соответствующих настроек.

## Что менять

Файл на устройстве: `/vendor/lib64/hw/hwcomposer.unisoc.so` (стоковый из вашей прошивки X6528B-OP-250917V573).

По смещению файла **264816** (`0x40A70`) заменить 8 байт на:

```text
00 00 80 52 c0 03 5f d6
```

Это AArch64:

```asm
mov w0, #0
ret
```

В base64 (для `echo ... | base64 -d`): `AACAUsADX9Y=`

Ожидаемый sha256 **патченной** библиотеки V13b: `a2f70dff1173724f97b1884afab9ba404e3b0811c4f8c7cf39e456e34050f84f`.

> Смещение проверено на конкретной стоковой библиотеке X6528B-OP-250917V573. Если версия прошивки/библиотеки другая, не патчить вслепую по тому же смещению — сначала проверить дизассемблером, что там действительно `SET_COLOR_TRANSFORM`, либо использовать только sysfs-фикс PQ.

## Как применяется

Payload `init/adb_debug.prop.template` делает это при загрузке:

```sh
cp /vendor/lib64/hw/hwcomposer.unisoc.so /data/local/tmp/x6528b/hwcomposer.unisoc.so
echo 'AACAUsADX9Y=' | base64 -d | dd of=/data/local/tmp/x6528b/hwcomposer.unisoc.so bs=1 seek=264816 conv=notrunc
chown 0:0 /data/local/tmp/x6528b/hwcomposer.unisoc.so
chmod 0644 /data/local/tmp/x6528b/hwcomposer.unisoc.so
chcon u:object_r:vendor_file:s0 /data/local/tmp/x6528b/hwcomposer.unisoc.so
mount --bind /data/local/tmp/x6528b/hwcomposer.unisoc.so /vendor/lib64/hw/hwcomposer.unisoc.so
```

`post-fs-data` делает это основной попыткой, `early-boot` — повторной, если bind-mount ещё не активен.

## Проверка

```bash
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'sha256sum /vendor/lib64/hw/hwcomposer.unisoc.so /data/local/tmp/x6528b/hwcomposer.unisoc.so'
adb shell 'cat /data/local/tmp/x6528b/status.txt; cat /data/local/tmp/x6528b/retry_status.txt'
```

- В `/proc/mounts` должна быть строка bind-mount `.../hwcomposer.unisoc.so` поверх `/vendor/lib64/hw/hwcomposer.unisoc.so`.
- Оба sha256 должны совпадать с `a2f70dff...050f84f` (для V13b), если используете ту же стоковую библиотеку.

## Откат

Перезагрузить телефон: bind-mount живёт только в текущей загрузке; при загрузке без payload используется стоковая библиотека из vendor. Если пропатченный файл на диске не нужен — удалить `/data/local/tmp/x6528b/hwcomposer.unisoc.so` и перезагрузиться. Раздел `vendor` при этом не изменяется.
