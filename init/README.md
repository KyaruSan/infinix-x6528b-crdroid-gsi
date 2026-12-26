# Init payload (`adb_debug.prop`) для `vendor_boot_a`

[English version](README.en.md)

`adb_debug.prop` лежит в корне ramdisk образа `vendor_boot_a` и подхватывается Android init (crDroid GSI). Он не зависит от `ro.debuggable=1`: команды запускаются от root через `u:r:phhsu_daemon:s0 root --`.

## Что делает payload

1. **ADB keys** на `post-fs-data` и `on boot`: создаёт `/data/misc/adb/adb_keys` с вашим публичным ключом, выставляет владельца `1000:2000`, режимы `2750/0640`, контекст `u:object_r:adb_keys_file:s0`.
2. **Патч HWC + bind-mount** на `post-fs-data` и повтор на `early-boot`: копирует `/vendor/lib64/hw/hwcomposer.unisoc.so` в `/data/local/tmp/x6528b/`, пишет 8 байт no-op по смещению `264816` (`AACAUsADX9Y=` = `mov w0,#0; ret`), ставит контекст `u:object_r:vendor_file:s0`, монтирует поверх vendor-файла. Пишет `status.txt` / `retry_status.txt` с sha256 и строкой mount.
3. **9 сбросов PQ/CM** в фоне после старта: raw `08 00 00 00` в `/sys/class/display/dispc0/PQ/disable` с задержками 1,1,1,2,4,8,16,32,64 с (~128 с), лог `/data/local/tmp/x6528b/cm_disable.log`.
4. **Root helper** на `on boot`: бесконечный цикл, который при появлении `/data/local/tmp/root_cmd.sh` переносит его в `root_cmd.run`, выполняет `/system/bin/sh`, пишет вывод в `/data/local/tmp/root_out.txt` и добавляет `DONE`.
5. **Диагностика** на `on boot`: `diag.txt` (id, uname, cmdline, caps, backlight) и `dmesg.txt` в `/data/local/tmp/x6528b/`.

> Runtime-сторож `pq_watch.sh` **не** запускается этим payload автоматически (так проверялась V13b). После каждой перезагрузки запускайте `scripts/display/start_watch_host.sh`.

## Сборка `adb_debug.prop`

```bash
python3 tools/render_adb_debug_prop.py \
  --key-file ~/.android/adbkey.pub \
  --out adb_debug.prop

grep -F '$' adb_debug.prop && echo 'BAD: dollar sign found' || echo OK
grep -F '__ADB_KEY__' adb_debug.prop && echo 'BAD: placeholder left' || echo OK
```

Скрипт:
- подставляет полную строку `adbkey.pub` (base64 + комментарий) в единственный плейсхолдер в теле шаблона;
- отклоняет ключ с переводом строки, одинарной кавычкой или `$`;
- проверяет, что в итоговом файле нет `$` и не осталось незаполненных плейсхолдеров `__...__`.

**Почему нельзя `$`:** Android init раскрывает `$...` как ссылку на свойство ещё до передачи строки в shell, поэтому случайный `$` в команде ломает весь payload.

## Как встроить в `vendor_boot_a`

Готовый `adb_debug.prop` кладётся в **корень ramdisk** (рядом с `init`, `default.prop`, `first_stage_ramdisk`). Порядок в общем виде:

1. Взять **свой** стоковый `vendor_boot.img` от X6528B (100 MiB AVB-образ, не менять `vbmeta`).
2. Распаковать `vendor_boot` используемым в вашей прошивке инструментом (unpack vendor_boot + распаковать ramdisk: lz4 → cpio).
3. Добавить `adb_debug.prop` в корень распакованного ramdisk, сохранить права/владельца и cpio-формат.
4. Собрать ramdisk обратно, упаковать vendor_boot, сохранив ожидаемый размер 100 MiB (`0x6400000`) и корректный AVB footer/структуру образа.
5. Проверить, что `vendor_boot_b` и все `vbmeta*` остались стоковыми (`scripts/audit_partitions.sh`), и только затем прошивать `vendor_boot_a` через BROM с readback-проверкой после подтверждения человека.

В репозитории нет готового скрипта распаковки/упаковки vendor_boot: конкретные смещения и формат footer зависят от образа и версии прошивки, а проприетарные бинарники сюда не входят. Используйте проверенный инструмент и обязательно сравнивайте размер/struct и проверяйте загрузку; при сомнениях сохраняйте текущий `vendor_boot_a` для отката.

Ориентир: проверенный V13b `vendor_boot_a` имел размер 100 MiB и md5 `088784456c8dd4012a7df9ba7a7d0295`, sha256 `865c1260120a1c69f3e6772c120f59ad4399d70546ed619feb92644d70c5c3e8`; ваш образ с другим ключом/изменениями будет иметь другие хеши — фиксируйте их в отчёте.

## Если root-helper не появился

- Проверить, что загружен слот `_a` и ядро/ramdisk действительно из пропатченного `vendor_boot_a`: `getprop ro.boot.slot_suffix`, `uname -a`.
- Проверить наличие `phhsu_daemon`/контекста: `adb shell 'ps -ef | grep -i phhsu'`, `ls -la /data/local/tmp/x6528b/`.
- Посмотреть `status.txt`, `retry_status.txt`, `mount.err`, `chcon.err`, `dmesg`.
- Убедиться, что `vendor_boot_a` не побился при упаковке (размер ровно 100 MiB).
