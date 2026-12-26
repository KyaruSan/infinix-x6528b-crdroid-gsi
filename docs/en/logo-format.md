# `logo` partition format and boot logo replacement (X6528B)

**Русская версия: [../logo-format.md](../logo-format.md) | English**

## Partition layout

`logo` is a raw partition `/dev/block/sda11`, 8 MiB (`0x800000`, 16384 sectors), not mounted. The format was verified on a working X6528B dump.

```
0x0000 .. 0x002b   44-byte header
  0x00 .. 0x03     magic: 47 5a 05 00  ("GZ\x05\x00")
  0x04 .. 0x17     service/reserved bytes (0x04 = 0x30 in the working custom dump; preserve from base)
  0x18 .. 0x2b     five little-endian uint32 values: compressed sizes of frames 0..4
0x002c ..          five consecutive gzip streams (frames 0..4)
...                zero padding up to 8 MiB
```

Each gzip stream decompresses to a **720×1612, 24-bit, bottom-up, uncompressed BMP**:
- 54-byte BMP header (`BITMAPINFOHEADER`), pixel offset 54;
- BMP size 3,481,976 bytes (including 2 trailing alignment bytes, as in the stock frame);
- gzip created with `mtime=0`, `compresslevel=9`.

Frames:
- **0, 1, 2, 4** — charging/battery (identical to stock in the working dump);
- **3** — boot logo. This is the frame to replace.

The stock `logo.bin` from the PAC (`pac_files/logo.bin`) has 5 frames without zero padding to 8 MiB (58,673 bytes). Before flashing, the image must be padded to 8 MiB; `tools/logo_builder.py build` does this by default (`--pad-to 8388608`).

## Tool

```bash
# inspect/extract
python3 tools/logo_builder.py extract current_logo.img /tmp/logo_frames
python3 tools/logo_builder.py validate current_logo.img

# build: replace frame 3, fit the picture to 80% width, center it
python3 tools/logo_builder.py build \
  --base current_logo.img \
  --image art.png \
  --out logo_new.img \
  --width-ratio 0.80

# optionally shift manually (top-left corner coordinates)
python3 tools/logo_builder.py build --base current_logo.img --image art.png \
  --out logo_new.img --width-ratio 0.70 --x 108 --y 540

python3 tools/logo_builder.py validate logo_new.img
md5sum logo_new.img
```

What `build` does:
- opens PNG/JPEG/BMP and composites transparency over a black background;
- scales proportionally (Lanczos) to `round(720 * width_ratio)`;
- centers on a black 720×1612 canvas (or places it at `--x/--y`);
- encodes the BMP in the exact format of the base frame, compresses with gzip, and replaces the selected frame (default 3);
- copies the first 44 header bytes from base (except the size table), recalculates sizes, and zero-pads;
- before writing the file, verifies that all 5 frames decompress and the other 4 frames are unchanged.

## Real-world example

The original image (~720 px wide) was fitted at 100% — the splash looked too large on the screen. The **80%** variant produced a 576×599 picture at `(72, 506)` on a 720×1612 canvas; 8 MiB image:
- v2 MD5: `1f7e2127010a72e85ba3c645a119d71f`
- v2 sha256: `d2928ee3272fe5d978354e7f286ecb2abeb621b716212e4135574e9e907da448`

Previous custom logo (backup before replacement): sha256 `d041ccc64a87df276dac9b8bb79f28657e7294c57f71cc81e39abc4a6e926cdc`. These images and previews are not included in the repository (size + artwork rights); keep them locally.

## Backing up the current logo

1. Read-only dump through the root helper (if the context is allowed to read the block device):

   ```bash
   # device-side script
   dd if=/dev/block/by-name/logo of=/data/local/tmp/x6528b/logo_backup.img bs=1M
   chmod 0666 /data/local/tmp/x6528b/logo_backup.img
   ```

   Then `adb pull /data/local/tmp/x6528b/logo_backup.img`.

2. Or use BROM `read_part logo 0 0x800000 logo_backup.img` in a read-only session.

3. Verify with `python3 tools/logo_builder.py validate logo_backup.img` and save the sha256.

## Writing

Only through `scripts/flash_partition_brom.sh` after explicit human confirmation:

```bash
scripts/flash_partition_brom.sh \
  --partition logo \
  --image logo_new.img \
  --size 0x800000 \
  --md5 <MD5_NEW_IMAGE> \
  --confirm-write
```

The script writes only `logo`, reads the entire partition back, compares MD5, and sends `reset` only on match. After boot, ask the human to look at the splash screen; if needed, build another variant with a different `--width-ratio` and request confirmation again.

## Important

- Do not change frames 0/1/2/4 and do not recompress them unnecessarily: `build` preserves them byte-for-byte.
- Do not touch `fbootlogo`: it is a separate stock partition with a different picture (720×1640 BMP) and a different format.
- If base is the stock `logo.bin` (no `0x30` at `0x04`), `build` preserves its header; the verified working custom X6528B dump had `0x04 = 0x30`.
- The image size must always be 8,388,608 bytes; otherwise the flash script refuses to run.
- Do not commit the stock `logo.bin`, custom images, or artwork with third-party rights to the repository.
