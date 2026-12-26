# Чёрный экран на crDroid GSI: причина и фикс

[English version](en/display-fix.md)

## Симптом

После загрузки в crDroid GSI 11.17 (Android 15 microG) на Infinix Hot 40i X6528B экран чёрный (подсветка/матрица могут быть живы, изображения нет). Перезагрузка помогает не всегда и не навсегда; после включения некоторых настроек яркости/цвета экран снова гаснет.

## Причина

Стоковый `hwcomposer.unisoc.so` вместе с включённым PQ/CM (`PQ/enable = 08 00 00 00`, color management / enhance) на GSI приводит к чёрному экрану. Признаки в логах ядра: сообщения `enhance module`, состояние `/sys/class/display/dispc0/PQ/enable` становится `08 00 00 00` вместо `00 00 00 00`.

Триггерами повторного включения PQ/CM являются настройки, дергающие color transform:
- «Уменьшение яркости» / Reduce bright colors (`reduce_bright_colors_activated`);
- Extra dim;
- Night Light / LiveDisplay;
- цветовые фильтры, инверсия.

**Auto-brightness** на этом GSI фактически не работает: датчик света `stk33562` присутствует, но `DisplayPowerController` сообщает `mAutoBrightnessAvailable=false`, `lux=-1`. Доступна только ручная яркость. Это не причина чёрного экрана, а отдельное ограничение GSI.

## Фикс 1: HWC no-op для `SET_COLOR_TRANSFORM`

В `/vendor/lib64/hw/hwcomposer.unisoc.so` по смещению файла **264816** (`0x40a70`) заменить 8 байт на:

```asm
mov w0, #0
ret
```

Байты: `00 00 80 52 c0 03 5f d6`, в base64: `AACAUsADX9Y=`.

Ожидаемый sha256 итоговой патченной библиотеки (V13b): `a2f70dff1173724f97b1884afab9ba404e3b0811c4f8c7cf39e456e34050f84f`.

Проверка применения в runtime:

```bash
echo 'AACAUsADX9Y=' | base64 -d | xxd          # 0000 8052 c003 5fd6
sha256sum /data/local/tmp/x6528b/hwcomposer.unisoc.so
grep hwcomposer /proc/mounts
```

Payload `init/adb_debug.prop.template` копирует стоковую библиотеку в `/data/local/tmp/x6528b/`, патчит её и делает bind-mount поверх `/vendor/lib64/hw/hwcomposer.unisoc.so` на `post-fs-data` и повторно на `early-boot`. Файлу назначается контекст `u:object_r:vendor_file:s0`, владелец `0:0`, режим `0644`.

## Фикс 2: raw-запись в `PQ/disable`

Отключение PQ/CM — запись **сырых 4 байт** `08 00 00 00` в `/sys/class/display/dispc0/PQ/disable`:

```sh
echo 'CAAAAA==' | base64 -d > /sys/class/display/dispc0/PQ/disable
```

- Не используй обычный `echo 08 00 00 00` как текст: нужен именно бинарный `08 00 00 00` без перевода строки.
- Читать состояние `PQ/enable` безопасно только через `od -An -tx1`; **не** используй `cat` для чтения PQ-узлов (лишние чтения PQ могут иметь побочные эффекты).
- Boot-payload делает 9 сбросов PQ с задержками 1,1,1,2,4,8,16,32,64 с (около 128 с) после старта, пишет `cm_ok` в `/data/local/tmp/x6528b/cm_disable.log`.

Однократно сбросить вручную через root-helper:

```bash
scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh
```

## Фикс 3: runtime-сторож

Boot-payload перестаёт сбрасывать PQ через ~2 минуты, а пользователь может позже включить «уменьшение яркости»/ночной режим. Поэтому в текущей загрузке работает watchdog:

```bash
scripts/display/start_watch_host.sh
```

Он кладёт `scripts/display/pq_watch.sh` в `/data/local/tmp/x6528b/`, запускает через root-helper и выводит PID + текущий `PQ/enable`. Сторож каждые 2 секунды читает `PQ/enable` через `od`; если значение не `00000000`, пишет `CAAAAA==` (raw `08 00 00 00`) в `PQ/disable` и добавляет в лог строку `fixed from 08000000`.

**Ограничение:** сторож живёт только до перезагрузки. После каждого ребута его нужно запускать заново. Boot-payload в ramdisk автоматически его не поднимает (V13b проверен именно с ручным запуском после ребута).

## Проверка состояния

```bash
adb shell 'settings get secure reduce_bright_colors_activated'   # 0
adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'      # 00 00 00 00
adb shell 'cat /data/local/tmp/x6528b/pq_watchdog.pid; cat /data/local/tmp/x6528b/pq_watchdog.log'
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'sha256sum /vendor/lib64/hw/hwcomposer.unisoc.so'
```

Если экран погас из-за «уменьшения яркости»: выключи настройку (`reduce_bright_colors_activated=0`), выполни `pq_disable_once.sh` или дождись сторожа (≤2 с), проверь `PQ/enable`.

## Что не делать

- Не включать Reduce bright colors / Extra dim / Night Light / LiveDisplay / цветовые фильтры.
- Не менять `PQ/*` вслепую другими значениями и не писать в несвязанные display-узлы.
- Не пытаться «починить» это прошивкой vbmeta/bootloaders: фикс локален для vendor HWC + sysfs.
