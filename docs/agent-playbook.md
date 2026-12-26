# Playbook для AI-агентов: Infinix Hot 40i X6528B + crDroid GSI

[English version](en/agent-playbook.md)

Этот документ — пошаговый рабочий процесс для агента, который продолжает работу с телефоном **Infinix Hot 40i X6528B** (Unisoc UMS9230, UFS, слот `a`) после восстановления и установки **crDroid GSI 11.17 (Android 15, microG)**. Сначала прочитай `AGENTS.md` и `README.md`.

## 1. Жёсткие правила (не нарушать)

1. **Любая запись в блочный раздел — только после свежего явного подтверждения человека на русском языке.** В подтверждении должны быть названы: раздел, образ/файл, размер, MD5. Одно подтверждение = одна запись. Не переноси подтверждение со старой задачи.
2. **Никогда не писать** NV/калибровки и критические разделы: `prodnv`, `fixnv*`, `runtimenv*`, `deltanv*`, `l_fixnv*`, `l_runtimenv*`, `l_deltanv*`, `persist`, `miscdata`, `calinv`, `tranfs`, `tkv*`. Также не трогать `splloader`, `uboot*`, `trustos*`, `sml*`, `teecfg*`, `fbootlogo`, `vbmeta*`, `misc`, `userdata`, `metadata`, `blackbox`, `sysdumpdb` без отдельного решения. `scripts/flash_partition_brom.sh` блокирует эти имена.
3. **`vbmeta_a/b` и все пять цепочек `vbmeta_*_a/b` остаются стоковыми:** `flags=0`, подпись `SHA256_RSA4096`. Не прошивать самодельные vbmeta и не менять `flags`.
4. **Не выкладывать в git/интернет:** прошивки (`super.img`, `boot.img`, `vendor_boot.img`, `logo.bin`, GSI), `spd_dump`, FDL, бэкапы NV/IMEI, `adbkey*`, `adb_debug.prop` с реальным ключом, дампы с серийниками/MAC. См. `.gitignore`.
5. **Кабель не трогать во время BROM-сессии.** Физические действия (полностью выключить, зажать Vol+, подключить USB, держать до перезагрузки) делает человек. При аномалии — стоп и отчёт.
6. **Не заявлять об успехе без доказательства из вывода команд:** `MD5_MATCH` + `DONE_OK` для BROM; совпадение sha256 для разделов; `PQ/enable = 00 00 00 00` и живой PID сторожа для дисплея.

## 2. Быстрая диагностика состояния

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

- `1782:4d00` с `bcdDevice=0202` — настоящий BROM.
- `bcdDevice=2416` (`Sprd Gadget Serial`) — это не BROM, а USB-gadget загруженной/полузагруженной системы; ждать его исчезновения.
- Если ADB online — система загружена. Слот должен быть `_a`, `verifiedbootstate=green`.

## 3. Root helper

В `vendor_boot_a` (payload из `init/adb_debug.prop.template`) работает root-helper: он слушает `/data/local/tmp/root_cmd.sh`, переносит его в `root_cmd.run`, выполняет через `/system/bin/sh` от root (`u:r:phhsu_daemon:s0`) и пишет вывод в `/data/local/tmp/root_out.txt`, добавляя `DONE`.

Запуск своего device-скрипта:

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
```

Скрипт сам удаляет старый `root_out.txt`, атомарно кладёт новый `root_cmd.sh`, ждёт `DONE` и печатает вывод. Не запускай интерактивные/бесконечные команды через helper (для сторожа используй `nohup`/`exec_background`).

Рабочая папка runtime-скриптов: `/data/local/tmp/x6528b/` (`mkdir -p`, `chmod 0777` при необходимости). У старых экземпляров на устройстве может встречаться `/data/local/tmp/v12/` — это просто прежнее имя папки.

## 4. Аудит разделов (read-only)

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
cat /tmp/x6528b_audit/parts_audit.txt
```

Ожидаемые значения для X6528B-OP-250917V573 — в `docs/avb-partitions.md`. Ключевое:

- `vbmeta_a` и `vbmeta_b` sha256 = `ec13d9e8...811ec`;
- все `vbmeta_*_a/b` попарно равны, `flags=0`, `SHA256_RSA4096`;
- `boot_a = boot_b` = стоковый `boot.img`;
- `vendor_boot_b` = стоковый `vendor_boot.img`; `vendor_boot_a` — патченный (хеш зависит от вашей сборки V13b/новой);
- `fbootlogo` = сток; `misc` не содержит `boot-recovery`;
- `logo` — ваш пользовательский образ (или сток, если не меняли).

Если хеши `vbmeta*` не совпали со стоком — **стоп**, не прошивать ничего, разбираться.

## 5. Дисплей: проверка и сторож

Читать `PQ/enable` только через `od` (не `cat`):

```bash
scripts/root_helper/push_and_run.sh scripts/display/pq_disable_once.sh
# или проверить без записи:
# adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'
```

Запуск/перезапуск runtime-сторожа после каждой перезагрузки:

```bash
scripts/display/start_watch_host.sh
```

Он выведет `watchdog_pid=...` и `pq_enable= 00 00 00 00`. Дополнительно проверь:

```bash
adb shell 'settings get secure reduce_bright_colors_activated'
adb shell 'grep hwcomposer /proc/mounts'
adb shell 'tail -5 /data/local/tmp/x6528b/pq_watchdog.log'
```

Ожидается `reduce_bright_colors_activated=0`, строка bind-mount `hwcomposer.unisoc.so`, в логе сторожа записи `start` и при срабатывании `fixed from 08000000`. Если PID сторожа умер после ребута — это нормально, его надо запустить заново. Подробности и причина — в `docs/display-fix.md`.

**Не включать** в UI: «Уменьшение яркости» / Reduce bright colors, Extra dim, Night Light, LiveDisplay, цветовые фильтры/инверсию — они снова включают PQ/CM и могут погасить экран.

## 6. Запись одного раздела через BROM

### 6.1 Before-flight (read-only)

1. Убедиться, что телефон загружен в Android, ADB online, слот `_a`, `verifiedbootstate=green`.
2. Сохранить бэкап текущего содержимого раздела (root-helper `dd` в `/data/local/tmp/x6528b/backup_<part>.img` и `adb pull`), либо BROM `read_part` в отдельной read-only сессии.
3. Подготовить образ, **дополненный нулями до полного размера раздела** (например `logo` = 8 MiB = `0x800000`).
4. Посчитать `md5sum` и `sha256sum`, проверить `validate` для логотипа.
5. Проверить, что имя раздела не в блоклисте.
6. Написать человеку по-русски: что за раздел, какой образ, размер, MD5, что будет readback-проверка, и запросить явное подтверждение. **Ждать ответа.**

### 6.2 Запуск после подтверждения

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

Скрипт:

1. проверяет имя раздела, размер и MD5 образа;
2. ждёт исчезновения любого `1782:4d00` (`WAIT_UNPLUG`), пока человек выключает телефон и отключает USB;
3. ждёт настоящий BROM (`bcdDevice=0202`) до `--brom-timeout` секунд;
4. запускает `spd_dump` через FIFO и до 5 раз повторяет handshake FDL1/FDL2;
5. пишет **только указанный раздел**, ждёт `Write Part Done: <part>`;
6. читает весь раздел обратно и сверяет MD5;
7. отправляет `reset` только при `MD5_MATCH`.

Телефон: **полностью выключить**, зажать **Vol+** (иногда Vol− или обе), подключить USB и держать кнопку, пока телефон сам не перезагрузится. Кабель не трогать до `DONE_OK`.

### 6.3 После BROM

1. Дождаться ADB (`adb get-state`), проверить `sys.boot_completed=1`, слот `_a`, `verifiedbootstate=green`.
2. Запустить сторож дисплея: `scripts/display/start_watch_host.sh`.
3. Проверить целевой раздел (хеш через root-helper или BROM readback).
4. При ошибке:
   - `MD5_MISMATCH` — **reset не отправлен**, сессия оставлена для разбора; не выдёргивать кабель, сообщить человеку, смотреть лог сессии;
   - `NO_BROM`/`FDL2_FAILED` — проверить `lsusb`, `dmesg`, попросить человека повторить вход в BROM; не менять скрипт вслепую;
   - `WRITE_FAILED`/`READ_FAILED` — смотреть `session.log`, не писать ничего повторно без плана.

## 7. Логотип

```bash
# разобрать текущий образ
python3 tools/logo_builder.py extract current_logo.img /tmp/logo_frames

# собрать новый: кадр 3 (boot), 80% ширины, по центру
python3 tools/logo_builder.py build \
  --base current_logo.img \
  --image art.png \
  --out logo_new.img \
  --width-ratio 0.80

python3 tools/logo_builder.py validate logo_new.img
md5sum logo_new.img
```

Перед записью обязательно сохранить текущий `logo` (read-only дамп). Менять только кадр 3; кадры 0/1/2/4 (зарядка) не трогать. После записи проверить readback MD5 и попросить человека посмотреть заставку. Подробности формата — в `docs/logo-format.md`.

## 8. Проверка перед отчётом

Минимальный набор доказательств:

```bash
bash -n scripts/flash_partition_brom.sh scripts/root_helper/push_and_run.sh scripts/display/start_watch_host.sh
python3 -m py_compile scripts/avb_header_info.py tools/logo_builder.py tools/make_patched_loaders.py tools/render_adb_debug_prop.py
```

На устройстве:

```bash
adb shell 'getprop sys.boot_completed; getprop ro.boot.slot_suffix; getprop ro.boot.verifiedbootstate'
adb shell 'od -An -tx1 /sys/class/display/dispc0/PQ/enable'
adb shell 'cat /data/local/tmp/x6528b/pq_watchdog.pid; cat /data/local/tmp/x6528b/pq_watchdog.log'
```

В отчёте человеку: что записано (или не записано), какие проверки прошли (с цифрами/хешами), где бэкапы, что осталось ограничением. Отчёт — кратко, по-русски.
