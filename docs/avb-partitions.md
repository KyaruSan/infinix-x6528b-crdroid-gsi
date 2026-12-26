# Разделы и AVB (эталон для X6528B-OP-250917V573)

[English version](en/avb-partitions.md)

Значения ниже сняты с рабочего Infinix Hot 40i **X6528B** после восстановления на стоковой прошивке `X6528B-OP-250917V573` (Android 13) и установки crDroid GSI. Разметка GPT/номера `sda*` могут отличаться в другой версии прошивки — всегда сверяйтесь с фактическим `/dev/block/by-name/*` и выводом `scripts/audit_partitions.sh`.

## Активный слот и состояние загрузки

- `ro.boot.slot_suffix = _a`
- `ro.boot.verifiedbootstate = green`
- `ro.boot.flash.locked = 1`

## Ключевые разделы (наблюдаемые узлы)

| Раздел | Узел | Размер | Назначение / состояние |
|---|---|---:|---|
| `misc` | `/dev/block/sda3` | 1 MiB (2048 сект.) | BCB/метаданные слота; не монтируется; не должен содержать `boot-recovery` |
| `logo` | `/dev/block/sda11` | 8 MiB (16384 сект.) | 5 gzip-BMP кадров; кадр 3 — boot-логотип; не монтируется |
| `fbootlogo` | `/dev/block/sda12` | 8 MiB (16384 сект.) | Стоковая заставка; **не трогать** |
| `boot_a` / `boot_b` | `/dev/block/sda36` / `sda37` | 64 MiB (131072 сект.) | Стоковый `boot.img` |
| `vendor_boot_a` / `_b` | `/dev/block/sda38` / `sda39` | 100 MiB (204800 сект.) | `_b` сток; `_a` — патченный ramdisk (V13b: PQ + HWC + root-helper) |
| `init_boot_a` / `_b` | `/dev/block/sda40` / `sda41` | 8 MiB (16384 сект.) | Сток |
| `dtbo_a` / `_b` | `/dev/block/sda44` / `sda45` | 8 MiB (16384 сект.) | Сток |
| `vbmeta_a` / `_b` | `/dev/block/sda49` / `sda50` | 1 MiB (2048 сект.) | Верхнеуровневый AVB, сток |
| `vbmeta_system_a` / `_b` | `/dev/block/sda53` / `sda54` | 1 MiB | Цепочка AVB, сток |
| `vbmeta_vendor_a` / `_b` | `/dev/block/sda55` / `sda56` | 1 MiB | Цепочка AVB, сток |
| `vbmeta_system_ext_a` / `_b` | `/dev/block/sda57` / `sda58` | 1 MiB | Цепочка AVB, сток |
| `vbmeta_product_a` / `_b` | `/dev/block/sda59` / `sda60` | 1 MiB | Цепочка AVB, сток |
| `vbmeta_odm_a` / `_b` | `/dev/block/sda61` / `sda62` | 1 MiB | Цепочка AVB, сток |

`logo`, `fbootlogo`, `misc` не смонтированы (`/proc/mounts` их не содержит).

## Эталонные sha256 (полные разделы)

Все `vbmeta` имеют заголовок `AVB0`, версию `1.0`, алгоритм `2 (SHA256_RSA4096)`, `rollback_index=5`, `flags=0`, release string `avbtool 1.2.0`.

| Раздел | sha256 |
|---|---|
| `vbmeta_a`, `vbmeta_b` | `ec13d9e8f9e1b7ae427239dd4c93552c99d5648217df7332196e5b233f5811ec` |
| `vbmeta_system_a`, `_b` | `a445e827965c6d721fe0e8e340566b76828f12d786891d33655e35afff23caa8` |
| `vbmeta_vendor_a`, `_b` | `0568936c223ae0b7e658aa6573f5f7504c0e1c14c53a03338c5fd0946756d6ca` |
| `vbmeta_product_a`, `_b` | `c30e593339b423d68f41daf94826c096523db77f9a8720cae5707fda6f8f870b` |
| `vbmeta_odm_a`, `_b` | `3167a3751f3624259e8a8ccf44b047dcedd86453e3706db09ce3144420a8e696` |
| `vbmeta_system_ext_a`, `_b` | `2ddf411caee10231a915a014ae7169a8e1ec0ea6068bf6e6474b7870a3aed9db` |

Важно: пары `_a` и `_b` **идентичны** между собой. Если на устройстве `_a != _b` или `flags != 0` — стоп, разбираться до любых записей.

### Загрузочные разделы и логотипы

| Раздел | sha256 | Комментарий |
|---|---|---|
| `boot_a`, `boot_b` | `cea2753ec58110a5cd004853b0663133cf119370f7d4dc9ee90d427951646d76` | совпадает со стоковым `boot.img` |
| `vendor_boot_b` | `4cc186ed8f5029d804a9ae681d76ce7b43c188fc54c8345bedee9ff07b1b76b0` | стоковый `vendor_boot.img` |
| `vendor_boot_a` | зависит от сборки | V13b: `865c1260120a1c69f3e6772c120f59ad4399d70546ed619feb92644d70c5c3e8` |
| `init_boot_a`, `init_boot_b` | `2daeb1f36095b44b318410b3f4e8b5d989dcc7bb023d1426c492dab0a3053e74` | сток, одинаковые |
| `fbootlogo` | `674f4ba9b0553b9a1756f1233b8d1c9714bfc68afb5cf619fb6c54bc813390ad` | стоковый BMP 720×1640; хвост нулевой |
| `logo` | зависит от вашего образа | стоковый `logo.bin` — 5 кадров; пользовательские варианты описаны в `docs/logo-format.md` |

`vendor_boot_a` — единственный намеренно изменённый загрузочный раздел. Его хеш **не** должен совпадать со стоком; перед перепрошивкой сохраняйте текущий образ и сверяйте ожидаемый хеш вашей сборки.

## `misc`

В рабочем состоянии `misc` содержит только штатные метаданные текущего слота/BCB (единичные ненулевые байты в начале страниц; в наблюдаемом дампе — 19 байт, включая `_a` и `BCAB`, без `boot-recovery`). Хеш `misc` может меняться после загрузок, поэтому он не является фиксированным эталоном. Проверяйте отсутствие строки `boot-recovery` и отсутствие мусора.

## Хранилище

На рабочем устройстве после установки GSI и приложений:

- `/data` (dm-49, 112G): занято ~2.6G, свободно ~109G;
- `/cache` (sda47, 62M): занято ~59M, свободно ~3.4M (95%, штатно для этой разметки).

## Запуск аудита

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
```

`audit_partitions.sh` только читает (`dd`/`sha256sum`/`od`/`df`), ничего не пишет в блочные устройства. Заголовки `vbmeta` сохраняются в `/data/local/tmp/x6528b/vbmeta_hdr/*.hdr` для `avb_header_info.py`.
