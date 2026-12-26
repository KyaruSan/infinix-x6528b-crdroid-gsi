#!/usr/bin/env python3
"""Extract, validate and build Infinix Hot 40i X6528B `logo` partition images.

Container format on X6528B (8 MiB raw partition):
  * bytes 0x00..0x2b: 44-byte header starting with 47 5a 05 00 ("GZ\\x05\\x00")
  * bytes 0x18..0x2b: five little-endian uint32 compressed frame sizes
  * bytes 0x2c..: five concatenated gzip streams, each a 720x1612 24-bit
    bottom-up uncompressed BMP
  * remainder up to 8 MiB: zero padding
  * boot logo is frame index 3; frames 0,1,2,4 are charging/battery frames

The header half before the size table is copied verbatim from the base image
(for example the current partition dump or stock logo.bin).

Usage:
  python3 logo_builder.py extract BASE.img OUT_DIR/
  python3 logo_builder.py build --base BASE.img --image ART.png --out NEW.img \
      --width-ratio 0.80 [--frame 3] [--x N --y N] [--pad-to 8388608]
  python3 logo_builder.py validate NEW.img
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import struct
import sys
from pathlib import Path

MAGIC = b"GZ\x05\x00"
HEADER_SIZE = 0x2C
SIZES_OFF = 0x18
FRAME_COUNT = 5
PARTITION_SIZE = 8 * 1024 * 1024


class LogoError(Exception):
    pass


def l_u16(b: bytes, off: int) -> int:
    return struct.unpack_from("<H", b, off)[0]


def l_u32(b: bytes, off: int) -> int:
    return struct.unpack_from("<I", b, off)[0]


def parse_bmp_header(bmp: bytes) -> dict:
    if len(bmp) < 54 or bmp[:2] != b"BM":
        raise LogoError("frame is not a BMP file")
    file_size = l_u32(bmp, 2)
    data_off = l_u32(bmp, 10)
    dib_size = l_u32(bmp, 14)
    width = l_u32(bmp, 18)
    height = l_u32(bmp, 22)
    planes = l_u16(bmp, 26)
    bpp = l_u16(bmp, 28)
    compression = l_u32(bmp, 30)
    if height & 0x80000000:
        raise LogoError("top-down BMP is not supported (expected bottom-up)")
    if width == 0 or height == 0:
        raise LogoError("BMP has zero dimensions")
    if planes != 1 or bpp != 24 or compression != 0:
        raise LogoError(
            f"unsupported BMP: planes={planes} bpp={bpp} compression={compression} "
            "(expected uncompressed 24-bit)"
        )
    if data_off < 54 or data_off > len(bmp):
        raise LogoError(f"bad BMP pixel offset {data_off}")
    row_stride = ((width * 3 + 3) // 4) * 4
    pixel_size = row_stride * height
    if data_off + pixel_size > len(bmp):
        raise LogoError("BMP pixel data is truncated")
    return {
        "file_size": file_size,
        "data_off": data_off,
        "dib_size": dib_size,
        "width": width,
        "height": height,
        "bpp": bpp,
        "row_stride": row_stride,
        "pixel_size": pixel_size,
        "tail": bmp[data_off + pixel_size:],
    }


def parse_container(data: bytes) -> dict:
    if len(data) < HEADER_SIZE:
        raise LogoError(f"image too short: {len(data)} bytes")
    if data[:4] != MAGIC:
        raise LogoError(f"bad magic {data[:4].hex()} (expected {MAGIC.hex()})")
    sizes = struct.unpack_from("<" + "I" * FRAME_COUNT, data, SIZES_OFF)
    frames = []
    off = HEADER_SIZE
    for i, size in enumerate(sizes):
        if size == 0:
            raise LogoError(f"frame {i} has zero compressed size")
        if off + size > len(data):
            raise LogoError(f"frame {i} extends past end of image")
        raw = data[off:off + size]
        try:
            bmp = gzip.decompress(raw)
        except Exception as exc:  # noqa: BLE001
            raise LogoError(f"frame {i} is not valid gzip: {exc}") from exc
        bmp_info = parse_bmp_header(bmp)
        frames.append({"raw": raw, "bmp": bmp, "info": bmp_info})
        off += size
    return {
        "header": data[:HEADER_SIZE],
        "sizes": sizes,
        "frames": frames,
        "end": off,
        "tail": data[off:],
    }


def hash_info(data: bytes) -> str:
    return f"md5={hashlib.md5(data).hexdigest()} sha256={hashlib.sha256(data).hexdigest()}"


def cmd_extract(args: argparse.Namespace) -> int:
    data = Path(args.image).read_bytes()
    parsed = parse_container(data)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    for i, frame in enumerate(parsed["frames"]):
        bmp_path = outdir / f"frame_{i}.bmp"
        bmp_path.write_bytes(frame["bmp"])
        info = frame["info"]
        print(
            f"frame {i}: gz={len(frame['raw'])} bmp={len(frame['bmp'])} "
            f"{info['width']}x{info['height']} {info['bpp']}bpp -> {bmp_path}"
        )
        if not args.no_png:
            try:
                from PIL import Image
                Image.open(io.BytesIO(frame["bmp"])).save(outdir / f"frame_{i}.png")
            except ImportError:
                print("  (Pillow not installed; PNG preview skipped)", file=sys.stderr)
    print(f"header={parsed['header'].hex()} frames_end={parsed['end']} tail_nonzero={any(parsed['tail'])}")
    print(f"source {hash_info(data)}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    data = Path(args.image).read_bytes()
    parsed = parse_container(data)
    print(f"image: {len(data)} bytes {hash_info(data)}")
    print(f"magic: {parsed['header'][:4].hex()} sizes={list(parsed['sizes'])}")
    print(f"header[0x04:0x18]: {parsed['header'][4:0x18].hex()}")
    dims = set()
    bmp_sizes = set()
    for i, frame in enumerate(parsed["frames"]):
        info = frame["info"]
        dims.add((info["width"], info["height"], info["bpp"]))
        bmp_sizes.add(len(frame["bmp"]))
        print(
            f"frame {i}: gz={len(frame['raw'])} bmp={len(frame['bmp'])} "
            f"{info['width']}x{info['height']} {info['bpp']}bpp "
            f"tail={len(info['tail'])}"
        )
    if len(dims) != 1:
        print(f"WARN: frames have different formats: {sorted(dims)}", file=sys.stderr)
    if len(bmp_sizes) != 1:
        print(f"WARN: frames have different BMP sizes: {sorted(bmp_sizes)}", file=sys.stderr)
    if any(parsed["tail"]):
        print(f"WARN: non-zero bytes after last frame at offset {parsed['end']}", file=sys.stderr)
    print(f"frames_end={parsed['end']} capacity={len(data)} tail_nonzero={any(parsed['tail'])}")
    return 0


def make_canvas(args: argparse.Namespace, width: int, height: int):
    try:
        from PIL import Image
    except ImportError as exc:
        raise LogoError(
            "Pillow is required for build (install python-pillow / Pillow)"
        ) from exc

    if not (0 < args.width_ratio <= 1.0):
        raise LogoError("--width-ratio must be in (0, 1.0]; use <= 1 to fit the 720px panel")
    try:
        src = Image.open(args.image).convert("RGBA")
    except Exception as exc:  # noqa: BLE001
        raise LogoError(f"cannot open input image {args.image}: {exc}") from exc

    bg = Image.new("RGBA", src.size, (0, 0, 0, 255))
    rgb = Image.alpha_composite(bg, src).convert("RGB")
    new_w = max(1, int(round(width * args.width_ratio)))
    new_h = max(1, int(round(rgb.height * new_w / rgb.width)))
    if new_w > width or new_h > height:
        raise LogoError(
            f"scaled picture {new_w}x{new_h} does not fit {width}x{height}; "
            "reduce --width-ratio"
        )
    resample = getattr(Image, "Resampling", Image).LANCZOS
    small = rgb.resize((new_w, new_h), resample)
    canvas = Image.new("RGB", (width, height), (0, 0, 0))
    x = args.x if args.x is not None else (width - new_w) // 2
    y = args.y if args.y is not None else (height - new_h) // 2
    if x < 0 or y < 0 or x + new_w > width or y + new_h > height:
        raise LogoError(
            f"placement ({x},{y}) + {new_w}x{new_h} does not fit {width}x{height}"
        )
    canvas.paste(small, (x, y))
    return canvas, new_w, new_h, x, y


def encode_bmp(canvas, base_frame: bytes) -> bytes:
    info = parse_bmp_header(base_frame)
    width, height = info["width"], info["height"]
    if canvas.size != (width, height):
        raise LogoError("internal error: canvas size differs from base frame")
    data_off = info["data_off"]
    if data_off != 54:
        raise LogoError(f"base BMP has non-standard pixel offset {data_off}; expected 54")
    # Raw top-down BGR bytes from Pillow; BMP stores rows bottom-up.
    raw = canvas.tobytes("raw", "BGR")
    row_stride = info["row_stride"]
    pad = b"\x00" * (row_stride - width * 3)
    rows = []
    for row in range(height - 1, -1, -1):
        start = row * width * 3
        rows.append(raw[start:start + width * 3] + pad)
    pixels = b"".join(rows)
    if len(pixels) != info["pixel_size"]:
        raise LogoError("internal error: encoded pixel size mismatch")
    bmp = bytes(base_frame[:data_off]) + pixels + info["tail"]
    if len(bmp) != len(base_frame):
        raise LogoError("internal error: encoded BMP size differs from base frame")
    return bmp


def cmd_build(args: argparse.Namespace) -> int:
    base_data = Path(args.base).read_bytes()
    parsed = parse_container(base_data)
    frame_idx = args.frame
    if not (0 <= frame_idx < FRAME_COUNT):
        raise LogoError(f"--frame must be 0..{FRAME_COUNT - 1}")
    base_frame = parsed["frames"][frame_idx]["bmp"]
    info = parse_bmp_header(base_frame)
    width, height = info["width"], info["height"]

    canvas, new_w, new_h, x, y = make_canvas(args, width, height)
    new_bmp = encode_bmp(canvas, base_frame)
    new_gz = gzip.compress(new_bmp, compresslevel=9, mtime=0)

    frames = [f["raw"] for f in parsed["frames"]]
    frames[frame_idx] = new_gz
    sizes = [len(f) for f in frames]
    new_header = parsed["header"][:SIZES_OFF] + struct.pack("<" + "I" * FRAME_COUNT, *sizes)
    needed = HEADER_SIZE + sum(sizes)
    pad_to = args.pad_to
    if pad_to < needed:
        raise LogoError(f"new frames need {needed} bytes, more than --pad-to {pad_to}")
    out = bytearray(pad_to)
    out[:HEADER_SIZE] = new_header
    pos = HEADER_SIZE
    for raw in frames:
        out[pos:pos + len(raw)] = raw
        pos += len(raw)

    # Self-check before writing the output.
    check = parse_container(bytes(out))
    if check["frames"][frame_idx]["bmp"] != new_bmp:
        raise LogoError("self-check failed: new frame does not round-trip")
    for i in range(FRAME_COUNT):
        if i != frame_idx and check["frames"][i]["bmp"] != parsed["frames"][i]["bmp"]:
            raise LogoError(f"self-check failed: untouched frame {i} changed")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(out)
    print(f"base frame {frame_idx}: {width}x{height}, new picture {new_w}x{new_h} at ({x},{y})")
    print(f"frame {frame_idx}: bmp={len(new_bmp)} gz={len(new_gz)}")
    print(f"sizes={sizes} total={len(out)} bytes {hash_info(bytes(out))}")
    print(f"wrote {out_path}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_ex = sub.add_parser("extract", help="extract all frames as BMP (+PNG if Pillow)")
    p_ex.add_argument("image")
    p_ex.add_argument("out")
    p_ex.add_argument("--no-png", action="store_true")
    p_ex.set_defaults(func=cmd_extract)

    p_va = sub.add_parser("validate", help="validate container and all 5 gzip/BMP frames")
    p_va.add_argument("image")
    p_va.set_defaults(func=cmd_validate)

    p_bu = sub.add_parser("build", help="replace one frame (default boot frame 3)")
    p_bu.add_argument("--base", required=True, help="existing partition image or stock logo.bin")
    p_bu.add_argument("--image", required=True, help="PNG/JPEG/BMP artwork")
    p_bu.add_argument("--out", required=True)
    p_bu.add_argument("--frame", type=int, default=3)
    p_bu.add_argument("--width-ratio", type=float, default=1.0)
    p_bu.add_argument("--x", type=int, default=None)
    p_bu.add_argument("--y", type=int, default=None)
    p_bu.add_argument("--pad-to", type=int, default=PARTITION_SIZE)
    p_bu.set_defaults(func=cmd_build)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except LogoError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
