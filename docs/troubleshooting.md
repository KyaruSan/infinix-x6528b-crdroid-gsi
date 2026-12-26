# Troubleshooting / грабли

[English version](en/troubleshooting.md)

## BROM и `spd_dump`

### `1782:4d00` есть, но handshake не идёт / `LIBUSB_ERROR_TIMEOUT`

- Проверь `bcdDevice`: настоящий BROM — `0202`. `2416` — `Sprd Gadget Serial`, это не BROM.
- Скрипт записи сначала ждёт исчезновения любого `1782:4d00`, затем нового BROM `0202`.
- Если EP0 не отвечает — попроси человека переткнуть кабель/поправить контакт и заново войти в BROM: полностью выключить, зажать **Vol+** (иногда Vol− или обе), подключить USB, держать до перезагрузки.
- Кабель не трогать во время записи.

### FDL1 загрузился, FDL2 не стартует / телефон перезагружается

- `scripts/flash_partition_brom.sh` делает до 5 попыток handshake и ждёт повторного появления BROM. Если `FDL2_FAILED` — смотреть `session.log`, проверить, что используются правильные патченные FDL из **своей** прошивки X6528B.
- Ошибка `0x00FE` на чтении/записи — сработал SLA-гейт стокового FDL2; нужны патченные загрузчики.

### `NO_UNPLUG`

Скрипт видит `1782:4d00` (BROM или gadget) и не начинает ждать новый BROM. Попроси человека отключить USB и полностью выключить телефон; если устройство зависло в gadget — выключить долгим удержанием Power.

### `MD5_MISMATCH`

Скрипт **не отправляет reset**, сессия остаётся открытой. Не выдёргивать кабель, не перезагружать телефон, сообщить человеку; проверить `session.log`, `readback.bin`, размер образа (должен совпадать с размером раздела), `--size`.

### `IMGFILE` не той длины

Образ должен быть дополнен нулями до полного размера раздела. Для `logo` — ровно 8 388 608 байт (`0x800000`).

## Root helper и ADB

### ADB не видит телефон / `unauthorized`

- Проверить `adb devices`, `sys.boot_completed`, слот.
- ADB-ключ должен быть в payload `adb_debug.prop` (`/data/misc/adb/adb_keys`, owner `1000:2000`, mode `0640`, контекст `adb_keys_file`).
- После рендера `adb_debug.prop` обязательно `grep -F '$' adb_debug.prop` — пусто. Символ `$` в payload ломает init-команды.

### `root_cmd.sh` не выполняется

- Root helper запускается из ramdisk payload; проверить, что активен слот `a` с пропатченным `vendor_boot_a`, и в системе есть `phhsu_daemon`/контекст `u:r:phhsu_daemon:s0`.
- Посмотреть `/data/local/tmp/root_out.txt`, `/data/local/tmp/root_cmd.run`, `ps -ef | grep -E 'root_cmd|phhsu'`, `dmesg`.
- `push_and_run.sh` удаляет старый `root_out.txt`, кладёт `root_cmd.sh` через `root_cmd.push` + `mv` и ждёт строку `DONE`.

### Root helper есть, а прямой `dd` в блочное устройство не пишет

Это нормально: SELinux enforcing и контекст `phhsu_daemon` могут не иметь прав на запись блочных разделов. Запись разделов — только через BROM; root-helper использовать для read-only диагностики, sysfs и `/data/local/tmp`.

## Дисплей

### Чёрный экран после загрузки

- Проверить `od -An -tx1 /sys/class/display/dispc0/PQ/enable`: должно быть `00 00 00 00`. Если `08 00 00 00` — выполнить `pq_disable_once.sh`/запустить сторож.
- Проверить bind-mount: `grep hwcomposer /proc/mounts`; в `/data/local/tmp/x6528b/status.txt` и `retry_status.txt` — sha256 и строка mount.
- Проверить, что в `/vendor/lib64/hw/hwcomposer.unisoc.so` патч применён (sha256 патченной библиотеки V13b: `a2f70dff...050f84f`).

### Экран погас после включения настройки

Почти наверняка включилось «Уменьшение яркости» (`reduce_bright_colors_activated=1`), Extra dim, Night Light, LiveDisplay или цветовой фильтр. Выключить настройку:

```bash
adb shell 'settings put secure reduce_bright_colors_activated 0'
```

и сбросить PQ (`scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh`). Сторож делает это автоматически в течение ~2 с, если запущен.

### Сторож не работает после перезагрузки

Так и задумано в проверенной V13b: runtime-сторож не прописан в boot-payload. Запустить `scripts/display/start_watch_host.sh`; убедиться, что PID жив и в логе есть `start`. Boot-payload делает только 9 сбросов за ~128 с.

### Auto-brightness не работает

Ограничение GSI: датчик `stk33562` есть, но `DisplayPowerController` сообщает `mAutoBrightnessAvailable=false`, `lux=-1`. Ручная яркость работает.

### Слишком большая/маленькая заставка

Меняется `--width-ratio` в `tools/logo_builder.py build` (например 0.65–0.80) и при необходимости `--x/--y`. После сборки — `validate`, новый MD5 и отдельное подтверждение записи.

## Камера, фонарь, Bluetooth, звук

- Камера/фонарь проверяются после установки GSI; для некоторых сборок нужен перезапуск камеры/медиасервиса.
- Bluetooth: адаптер должен быть ON, WCN/ttyBT-прошивка стартует. Таймауты LE с конкретными наушниками могут быть проблемой удалённого устройства, а не телефона; проверять с другой гарнитурой.
- Если после GSI пропал звук/микрофон — проверить, что модем/DSP разделы прошиты из стокового PAC и не затёрты.

## microG и приложения

- В этой сборке нет настоящих Google Play Services/Play Store: `com.google.android.gms` — microG, `com.android.vending` — FakeStore. Это нормально.
- Для установки APK использовать Aurora Store/F-Droid или `adb install -r`. При ошибке подписи — удалить старую версию (данные потеряются).
- Gboard: включить в настройках ввода и выбрать IME по умолчанию; русская раскладка добавляется в настройках Gboard.

## Логотип

- `validate` должен показать 5 gzip-кадров 720×1612 24-bit и нулевой хвост; иначе не прошивать.
- `logo` не монтируется и не должен фигурировать в `/proc/mounts`.
- Не путать с `fbootlogo` (отдельный раздел, другой формат/размер картинки) — его не трогать.
