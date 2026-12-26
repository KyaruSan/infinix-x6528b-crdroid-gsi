# Partitions and AVB (reference for X6528B-OP-250917V573)

**Русская версия: [../avb-partitions.md](../avb-partitions.md) | English**

The values below were captured from a working Infinix Hot 40i **X6528B** after recovery to stock firmware `X6528B-OP-250917V573` (Android 13) and installation of crDroid GSI. GPT layout / `sda*` numbers may differ on another firmware version — always check the actual `/dev/block/by-name/*` and the output of `scripts/audit_partitions.sh`.

## Active slot and boot state

- `ro.boot.slot_suffix = _a`
- `ro.boot.verifiedbootstate = green`
- `ro.boot.flash.locked = 1`

## Key partitions (observed nodes)

| Partition | Node | Size | Purpose / state |
|---|---|---:|---|
| `misc` | `/dev/block/sda3` | 1 MiB (2048 sectors) | BCB/slot metadata; not mounted; must not contain `boot-recovery` |
| `logo` | `/dev/block/sda11` | 8 MiB (16384 sectors) | 5 gzip-BMP frames; frame 3 is the boot logo; not mounted |
| `fbootlogo` | `/dev/block/sda12` | 8 MiB (16384 sectors) | Stock splash; **do not touch** |
| `boot_a` / `boot_b` | `/dev/block/sda36` / `sda37` | 64 MiB (131072 sectors) | Stock `boot.img` |
| `vendor_boot_a` / `_b` | `/dev/block/sda38` / `sda39` | 100 MiB (204800 sectors) | `_b` stock; `_a` patched ramdisk (V13b: PQ + HWC + root helper) |
| `init_boot_a` / `_b` | `/dev/block/sda40` / `sda41` | 8 MiB (16384 sectors) | Stock |
| `dtbo_a` / `_b` | `/dev/block/sda44` / `sda45` | 8 MiB (16384 sectors) | Stock |
| `vbmeta_a` / `_b` | `/dev/block/sda49` / `sda50` | 1 MiB (2048 sectors) | Top-level AVB, stock |
| `vbmeta_system_a` / `_b` | `/dev/block/sda53` / `sda54` | 1 MiB | AVB chain, stock |
| `vbmeta_vendor_a` / `_b` | `/dev/block/sda55` / `sda56` | 1 MiB | AVB chain, stock |
| `vbmeta_system_ext_a` / `_b` | `/dev/block/sda57` / `sda58` | 1 MiB | AVB chain, stock |
| `vbmeta_product_a` / `_b` | `/dev/block/sda59` / `sda60` | 1 MiB | AVB chain, stock |
| `vbmeta_odm_a` / `_b` | `/dev/block/sda61` / `sda62` | 1 MiB | AVB chain, stock |

`logo`, `fbootlogo`, and `misc` are not mounted (absent from `/proc/mounts`).

## Reference sha256 (full partitions)

All `vbmeta` images have magic `AVB0`, version `1.0`, algorithm `2 (SHA256_RSA4096)`, `rollback_index=5`, `flags=0`, release string `avbtool 1.2.0`.

| Partition | sha256 |
|---|---|
| `vbmeta_a`, `vbmeta_b` | `ec13d9e8f9e1b7ae427239dd4c93552c99d5648217df7332196e5b233f5811ec` |
| `vbmeta_system_a`, `_b` | `a445e827965c6d721fe0e8e340566b76828f12d786891d33655e35afff23caa8` |
| `vbmeta_vendor_a`, `_b` | `0568936c223ae0b7e658aa6573f5f7504c0e1c14c53a03338c5fd0946756d6ca` |
| `vbmeta_product_a`, `_b` | `c30e593339b423d68f41daf94826c096523db77f9a8720cae5707fda6f8f870b` |
| `vbmeta_odm_a`, `_b` | `3167a3751f3624259e8a8ccf44b047dcedd86453e3706db09ce3144420a8e696` |
| `vbmeta_system_ext_a`, `_b` | `2ddf411caee10231a915a014ae7169a8e1ec0ea6068bf6e6474b7870a3aed9db` |

Important: each `_a`/`_b` pair is **identical**. If `_a != _b` on the device or `flags != 0` — stop and investigate before any writes.

### Boot partitions and logos

| Partition | sha256 | Comment |
|---|---|---|
| `boot_a`, `boot_b` | `cea2753ec58110a5cd004853b0663133cf119370f7d4dc9ee90d427951646d76` | matches stock `boot.img` |
| `vendor_boot_b` | `4cc186ed8f5029d804a9ae681d76ce7b43c188fc54c8345bedee9ff07b1b76b0` | stock `vendor_boot.img` |
| `vendor_boot_a` | depends on build | V13b: `865c1260120a1c69f3e6772c120f59ad4399d70546ed619feb92644d70c5c3e8` |
| `init_boot_a`, `init_boot_b` | `2daeb1f36095b44b318410b3f4e8b5d989dcc7bb023d1426c492dab0a3053e74` | stock, identical |
| `fbootlogo` | `674f4ba9b0553b9a1756f1233b8d1c9714bfc68afb5cf619fb6c54bc813390ad` | stock 720×1640 BMP; zero tail |
| `logo` | depends on your image | stock `logo.bin` has 5 frames; custom variants are described in `docs/en/logo-format.md` |

`vendor_boot_a` is the only intentionally modified boot partition. Its hash must **not** match stock; save the current image and verify the expected hash of your build before reflashing.

## `misc`

In a healthy state, `misc` contains only normal metadata for the current slot/BCB (a few non-zero bytes at page starts; in the observed dump — 19 bytes, including `_a` and `BCAB`, with no `boot-recovery`). The `misc` hash may change after boots, so it is not a fixed reference. Verify that the string `boot-recovery` is absent and there is no garbage.

## Storage

On the working device after installing GSI and apps:

- `/data` (dm-49, 112G): ~2.6G used, ~109G free;
- `/cache` (sda47, 62M): ~59M used, ~3.4M free (95%, normal for this layout).

## Running the audit

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh 180
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
```

`audit_partitions.sh` is read-only (`dd`/`sha256sum`/`od`/`df`) and writes nothing to block devices. `vbmeta` headers are saved to `/data/local/tmp/x6528b/vbmeta_hdr/*.hdr` for `avb_header_info.py`.
