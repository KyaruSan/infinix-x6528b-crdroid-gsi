# Infinix Hot 40i (X6528B) — crDroid GSI bring-up toolkit

[English version](README.en.md)

Практические наработки по запуску **crDroid GSI 11.17 (Android 15, microG)** на **Infinix Hot 40i X6528B** (Unisoc UMS9230 / T606), включая:
- восстановление через BROM (`spd_dump`) с патченными FDL1/FDL2 и проверкой readback;
- сохранение NV/IMEI и аудит чистоты разделов/AVB;
- фикс чёрного экрана (PQ/CM + HWC color transform) и runtime-сторож;
- root-helper через `adb_debug.prop` без разблокированного ADB;
- сборку/разбор и замену boot-логотипа (`logo` partition, 5 gzip-BMP кадров);
- заметки по граблям и playbook для AI-агентов.

> **English summary:** Notes and scripts for running crDroid 11.17 microG GSI on Infinix Hot 40i X6528B (UMS9230). Includes BROM flashing with readback verification, NV/partition audit, display black-screen fix (PQ/HWC), root helper, and logo.bin tooling. No proprietary blobs or personal data are included.

## ⚠️ Важно перед использованием

- Все операции записи в разделы — на ваш риск. **Перед каждой записью требуется явное подтверждение человека** (для агентов — на русском, отдельно на каждую запись).
- **Никогда не пишите** NV/калибровки и критические разделы: `prodnv`, `fixnv*`, `runtimenv*`, `deltanv*`, `l_fixnv1_a`, `l_fixnv2_a`, `persist`, `miscdata`, `calinv`, `tranfs`, `tkv*`, `splloader`, `uboot*`, `trustos*`, `sml*`, `teecfg*`.
- Не трогайте `fbootlogo` и загрузчики без отдельной необходимости. В этом проекте менялись только:
  - `super` (GSI/сток), `boot_a`, `vendor_boot_a`, `dtbo_a`, `l_modem_a`, `l_ldsp_a`, `l_gdsp_a`, `l_agdsp_a`, `pm_sys_a`, `vbmeta*_a` (стоковые);
  - `vendor_boot_a` — патченный ramdisk (фикс дисплея + root-helper);
  - `logo` — пользовательский логотип.
- Внешние бинарники (стоковая прошивка, `spd_dump`, FDL, GSI-образ) **не входят в репозиторий**. Скачайте их из официальных/проверенных источников.
- В репозитории нет IMEI, MAC, серийников, ADB-ключей и проприетарных файлов.

## Структура

```text
.
├── AGENTS.md                     # краткие правила для AI-агентов (RU)
├── AGENTS.en.md                  # краткие правила для AI-агентов (EN)
├── README.md                     # этот файл (RU)
├── README.en.md                  # English README (EN)
├── docs/
│   ├── agent-playbook.md         # подробный playbook для агентов (RU)
│   ├── avb-partitions.md         # аудит разделов/AVB и эталонные хеши (RU)
│   ├── display-fix.md            # причина чёрного экрана и фикс (RU)
│   ├── logo-format.md            # формат logo-раздела и замена (RU)
│   ├── recovery-log.md           # хронология восстановления (sanitized, RU)
│   ├── troubleshooting.md        # симптомы и решения (RU)
│   └── en/                       # English translations of all docs (EN)
├── init/
│   ├── README.md                 # как собрать adb_debug.prop (RU)
│   ├── README.en.md              # how to build adb_debug.prop (EN)
│   └── adb_debug.prop.template   # шаблон payload (без личного ключа)
├── scripts/
│   ├── audit_partitions.sh       # read-only аудит на устройстве (root helper)
│   ├── avb_header_info.py        # разбор AVB-заголовка vbmeta
│   ├── flash_partition_brom.sh   # BROM-запись одного раздела + readback
│   ├── display/
│   │   ├── pq_watch.sh           # сторож PQ/enable (raw 08 00 00 00)
│   │   ├── pq_disable_once.sh    # однократное отключение PQ/CM
│   │   ├── start_pq_watch_root.sh
│   │   └── start_watch_host.sh   # запуск сторожа с ПК через root helper
│   ├── patches/
│   │   ├── hwc_set_color_transform_noop.md
│   │   └── hwc_set_color_transform_noop.en.md
│   └── root_helper/
│       └── push_and_run.sh       # выполнить скрипт через root-helper
└── tools/
    ├── logo_builder.py           # extract / build / validate logo-раздела
    ├── make_patched_loaders.py   # патч FDL1/FDL2 из своей стоковой прошивки
    └── render_adb_debug_prop.py  # подстановка ADB-ключа в шаблон init
```

## Зависимости

- Linux, `adb`, `python3` (3.9+), `Pillow` — только для `tools/logo_builder.py` при работе с PNG.
- `spd_dump` — собранный из [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash) (в репозиторий не входит).
- Патченные `fdl1-dl.bin` / `fdl2-dl.bin` для своей версии прошивки (см. `tools/make_patched_loaders.py`; оригинальные файлы берите из своей стоковой прошивки).

## Быстрый старт

### 1. BROM-запись раздела с проверкой readback

```bash
export SPD_DUMP=/path/to/spd_dump
export FDL1=/path/to/fdl1-dl.bin
export FDL2=/path/to/fdl2-dl.bin

scripts/flash_partition_brom.sh \
  --partition logo \
  --image logo_new.img \
  --size 0x800000 \
  --md5 1f7e2127010a72e85ba3c645a119d71f \
  --confirm-write
```

Скрипт сам:
1. ждёт исчезновения уже подключённого `1782:4d00` (BROM или gadget);
2. ждёт настоящий BROM по `bcdDevice=0202` (отсекая `Sprd Gadget Serial` `24.16`);
3. делает FDL1/FDL2 handshake с авто-ретраем до 5 раз (лечит сброс после FDL1);
4. пишет раздел, читает его обратно целиком и сверяет MD5;
5. отправляет `reset` только при совпадении MD5.

Телефон нужно **полностью выключить**, зажать **Vol+** (иногда помогает Vol- или обе), подключить USB и **держать кнопку до перезагрузки**. Кабель во время сессии не трогать.

### 2. Root-helper и аудит разделов

После загрузки в систему с payload из `init/adb_debug.prop.template`:

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
cat /tmp/x6528b_audit/parts_audit.txt
```

Ожидаемые признаки «чистого» устройства и эталонные хеши — в `docs/avb-partitions.md`.

### 3. Сторож дисплея (runtime)

```bash
scripts/display/start_watch_host.sh
```

После перезагрузки сторож нужно запускать снова: вшитый в ramdisk boot-payload делает 9 сбросов PQ в первые ~2 минуты, но постоянный цикл живёт только в текущей загрузке (если не добавить его запуск в ramdisk отдельно).

### 4. Логотип

```bash
# посмотреть кадры существующего логотипа
python3 tools/logo_builder.py extract old_logo.img old_frames/

# собрать новый образ: PNG/JPEG/BMP → 720x1612, 80% ширины, по центру
python3 tools/logo_builder.py build \
  --base old_logo.img \
  --image art.png \
  --out logo_new.img \
  --width-ratio 0.80

# проверить контейнер и кадры
python3 tools/logo_builder.py validate logo_new.img
```

Перед заменой всегда сохраняйте старый образ: `adb` через root-helper или BROM `read_part` (см. `docs/logo-format.md`).

### 5. Подготовка `adb_debug.prop` под свой ADB-ключ

```bash
python3 tools/render_adb_debug_prop.py \
  --key-file ~/.android/adbkey.pub \
  --out adb_debug.prop
```

Скрипт проверит, что в итоговом файле нет `$` (Android init раскрывает `$...` как свойства и ломает команды) и незаполненных placeholder-ов. Готовый `adb_debug.prop` кладётся в корень ramdisk образа `vendor_boot_a` (см. `init/README.md`).

## Ключевые находки

- **Чёрный экран:** стоковый `hwcomposer.unisoc.so` + включённый PQ/CM (`PQ/enable = 08 00 00 00`) дают чёрный экран; помогает NOP-патч `SET_COLOR_TRANSFORM` в HWC (`mov w0,#0; ret` по смещению `264816`) и запись raw `08 00 00 00` в `/sys/class/display/dispc0/PQ/disable`. Подробности: `docs/display-fix.md`.
- **«Уменьшение яркости» (Reduce bright colors)** снова включает CM — экран гаснет. Не включайте; сторож сбрасывает PQ в течение ~2 с.
- **Auto-brightness** в GSI фактически не работает: датчик света есть (`stk33562`), но `mAutoBrightnessAvailable=false`, `lux=-1`.
- **`logo` partition** (8 МБ на X6528B): заголовок `0x2c` байта, 5 gzip-сжатых 24-bit BMP `720×1612`; boot-логотип — кадр **3** (индекс с 0), остальные 4 — кадры зарядки. Подробности: `docs/logo-format.md`.
- **AVB:** все `vbmeta_a/b` и цепочка `vbmeta_*` стоковые, `flags=0`, `SHA256_RSA4096`; `vbmeta_a` совпадает со стоковым `vbmeta-sign.img`. Не меняйте `flags` и не прошивайте самодельные vbmeta.

## Благодарности

- [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash) — `spd_dump` и исследования UMS9230.
- crDroid / PHH Treble / microG — GSI и совместимый слой.

## Лицензия

MIT — см. `LICENSE`. Материалы предоставляются «как есть», без гарантий; вы отвечаете за сохранность своих данных и NV/IMEI.
