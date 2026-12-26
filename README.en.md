# Infinix Hot 40i (X6528B) — crDroid GSI bring-up toolkit

**[Русский](README.md) | English**

Practical notes and scripts for running **crDroid GSI 11.17 (Android 15, microG)** on **Infinix Hot 40i X6528B** (Unisoc UMS9230 / T606), including:
- recovery/flashing through BROM (`spd_dump`) with patched FDL1/FDL2 and readback verification;
- NV/IMEI preservation and partition/AVB cleanliness audit;
- black-screen fix (PQ/CM + HWC color transform) and a runtime watchdog;
- root helper via `adb_debug.prop` without `ro.debuggable=1`;
- boot logo extraction, building and replacement (`logo` partition, 5 gzip-BMP frames);
- troubleshooting notes and an AI-agent playbook (Russian + English).

> **English:** Notes and scripts for running crDroid 11.17 microG GSI on Infinix Hot 40i X6528B (UMS9230). Includes BROM flashing with readback verification, NV/partition audit, display black-screen fix (PQ/HWC), root helper, and logo.bin tooling. No proprietary blobs or personal data are included.

## ⚠️ Important before use

- All partition writes are at your own risk. **Every write requires fresh explicit human confirmation** (for agents — in the user's language, Russian in this project, separately for each write).
- **Never write** NV/calibration or critical partitions: `prodnv`, `fixnv*`, `runtimenv*`, `deltanv*`, `l_fixnv1_a`, `l_fixnv2_a`, `persist`, `miscdata`, `calinv`, `tranfs`, `tkv*`, `splloader`, `uboot*`, `trustos*`, `sml*`, `teecfg*`.
- Do not touch `fbootlogo` or the bootloaders unless there is a separate reason. In this project only these were changed:
  - `super` (GSI/stock), `boot_a`, `vendor_boot_a`, `dtbo_a`, `l_modem_a`, `l_ldsp_a`, `l_gdsp_a`, `l_agdsp_a`, `pm_sys_a`, `vbmeta*_a` (stock);
  - `vendor_boot_a` — patched ramdisk (display fix + root helper);
  - `logo` — user boot logo.
- External binaries (stock firmware, `spd_dump`, FDL, GSI image) **are not included in this repository**. Download them from official/trusted sources.
- This repository contains no IMEI, MAC addresses, serial numbers, ADB keys, or proprietary files.

## Repository layout

```text
.
├── AGENTS.md                     # short rules for AI agents (Russian)
├── AGENTS.en.md                  # short rules for AI agents (English)
├── README.md                     # Russian README
├── README.en.md                  # English README
├── docs/
│   ├── agent-playbook.md         # detailed agent playbook (Russian)
│   ├── avb-partitions.md         # partition/AVB audit and reference hashes (Russian)
│   ├── display-fix.md            # black-screen root cause and fix (Russian)
│   ├── logo-format.md            # logo partition format and replacement (Russian)
│   ├── recovery-log.md           # sanitized recovery timeline (Russian)
│   ├── troubleshooting.md        # symptoms and solutions (Russian)
│   └── en/                       # English translations of all docs
├── init/
│   ├── README.md                 # how to build adb_debug.prop (Russian)
│   ├── README.en.md              # how to build adb_debug.prop (English)
│   └── adb_debug.prop.template   # payload template (no personal key)
├── scripts/
│   ├── audit_partitions.sh       # read-only on-device audit (root helper)
│   ├── avb_header_info.py        # parse vbmeta AVB header
│   ├── flash_partition_brom.sh   # BROM write of one partition + readback
│   ├── display/
│   │   ├── pq_watch.sh           # PQ/enable watchdog (raw 08 00 00 00)
│   │   ├── pq_disable_once.sh    # one-shot PQ/CM disable
│   │   ├── start_pq_watch_root.sh
│   │   └── start_watch_host.sh   # start watchdog from PC via root helper
│   ├── patches/
│   │   ├── hwc_set_color_transform_noop.md
│   │   └── hwc_set_color_transform_noop.en.md
│   └── root_helper/
│       └── push_and_run.sh       # run a script through the root helper
└── tools/
    ├── logo_builder.py           # extract / build / validate logo partition
    ├── make_patched_loaders.py   # patch FDL1/FDL2 from your own stock firmware
    └── render_adb_debug_prop.py  # inject your ADB key into the init template
```

## Dependencies

- Linux, `adb`, `python3` (3.9+), `Pillow` — only for `tools/logo_builder.py` when working with PNG/JPEG artwork.
- `spd_dump` — built from [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash) (not included in the repository).
- Patched `fdl1-dl.bin` / `fdl2-dl.bin` for your firmware version (see `tools/make_patched_loaders.py`; originals must come from your own stock firmware).

## Quick start

### 1. BROM write of one partition with readback verification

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

The script:
1. waits until any already connected `1782:4d00` (BROM or gadget) disappears;
2. waits for real BROM by `bcdDevice=0202` (ignoring `Sprd Gadget Serial` `24.16`);
3. performs the FDL1/FDL2 handshake with up to 5 retries (recovers from a reset after FDL1);
4. writes the partition, reads the whole partition back and compares MD5;
5. sends `reset` only if the MD5 matches.

The phone must be **fully powered off**; hold **Vol+** (sometimes Vol− or both), plug in USB and **keep holding until the phone reboots**. Do not touch the cable during the session.

### 2. Root helper and partition audit

After booting with the payload from `init/adb_debug.prop.template`:

```bash
scripts/root_helper/push_and_run.sh scripts/audit_partitions.sh
adb pull /data/local/tmp/x6528b /tmp/x6528b_audit
python3 scripts/avb_header_info.py /tmp/x6528b_audit/vbmeta_hdr
cat /tmp/x6528b_audit/parts_audit.txt
```

Expected signs of a “clean” device and reference hashes are in `docs/en/avb-partitions.md`.

### 3. Display watchdog (runtime)

```bash
scripts/display/start_watch_host.sh
```

The watchdog must be started again after every reboot: the ramdisk boot payload does 9 PQ resets during the first ~2 minutes, but the continuous loop lives only in the current boot (unless you add its startup to the ramdisk separately).

### 4. Boot logo

```bash
# inspect frames of an existing logo image
python3 tools/logo_builder.py extract old_logo.img old_frames/

# build a new image: PNG/JPEG/BMP → 720x1612, 80% width, centered
python3 tools/logo_builder.py build \
  --base old_logo.img \
  --image art.png \
  --out logo_new.img \
  --width-ratio 0.80

# validate the container and frames
python3 tools/logo_builder.py validate logo_new.img
```

Always back up the old image before replacement: `adb` via root helper or BROM `read_part` (see `docs/en/logo-format.md`).

### 5. Render `adb_debug.prop` with your own ADB key

```bash
python3 tools/render_adb_debug_prop.py \
  --key-file ~/.android/adbkey.pub \
  --out adb_debug.prop
```

The script checks that the resulting file contains no `$` (Android init expands `$...` as properties and breaks commands) and no leftover placeholders. Put the rendered `adb_debug.prop` at the root of the `vendor_boot_a` ramdisk (see `init/README.en.md`).

## Key findings

- **Black screen:** stock `hwcomposer.unisoc.so` together with enabled PQ/CM (`PQ/enable = 08 00 00 00`) produces a black screen. The fix is a NOP patch of `SET_COLOR_TRANSFORM` in HWC (`mov w0,#0; ret` at file offset `264816`) plus raw `08 00 00 00` written to `/sys/class/display/dispc0/PQ/disable`. Details: `docs/en/display-fix.md`.
- **Reduce bright colors** re-enables CM and blacks out the screen. Do not enable it; the watchdog resets PQ within ~2 s.
- **Auto-brightness** does not actually work on this GSI: the light sensor exists (`stk33562`), but `mAutoBrightnessAvailable=false`, `lux=-1`.
- **`logo` partition** (8 MiB on X6528B): 0x2c-byte header, five gzip-compressed 24-bit BMP frames 720×1612; boot logo is frame **3** (zero-based), the other four are charging frames. Details: `docs/en/logo-format.md`.
- **AVB:** all `vbmeta_a/b` and the `vbmeta_*` chains are stock, `flags=0`, `SHA256_RSA4096`; `vbmeta_a` matches the stock `vbmeta-sign.img`. Do not change `flags` and do not flash custom vbmeta images.

## Credits

- [TomKing062/spreadtrum_flash](https://github.com/TomKing062/spreadtrum_flash) — `spd_dump` and UMS9230 research.
- crDroid / PHH Treble / microG — GSI and compatibility layer.

## License

MIT — see `LICENSE`. Provided “as is”, without warranty; you are responsible for your data and NV/IMEI safety.
