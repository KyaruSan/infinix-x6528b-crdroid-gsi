#!/usr/bin/env python3
"""Build patched FDL1/FDL2 loaders for X6528B (UMS9230 UFS) from YOUR stock PAC.

Same two-patch recipe as TomKing062's ums9230 fdl1-dl.bin / fdl2-dl.bin:
  FDL1: NOP the data_exec signature check (bl; cbz w0; b .)      @ file 0x9e98
  FDL2: NOP the SLA command gate (bl .. b.ne, 12 insns)          @ file 0x12cdc
  FDL2: force the "verified partition list" helper to return 1  @ file 0x5f318
        (branch 0x5f328 -> 0x5f340: 0x14000004 -> 0x1400000a)

Originals are never modified. Outputs are written into --out-dir.

Only use this with a stock firmware extracted from your own device / official
package. Do not redistribute proprietary loaders.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

NOP = bytes.fromhex("1f2003d5")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def patch_fdl1(src: Path, dst: Path) -> None:
    data = bytearray(src.read_bytes())
    expected = bytes.fromhex("a80000944000003400000014")
    if data[0x9E98:0x9EA4] != expected:
        raise SystemExit(f"{src}: unexpected bytes at 0x9e98, refusing to patch")
    data[0x9E98:0x9EA4] = NOP * 3
    dst.write_bytes(data)


def patch_fdl2(src: Path, dst: Path) -> None:
    data = bytearray(src.read_bytes())
    gate_old = bytes.fromhex(
        "7b580094"  # bl   #0x9f028ac8
        "60010034"  # cbz  w0, #0x9f01290c
        "a00a40b9"  # ldr  w0, [x21, #8]
        "1f080071"  # cmp  w0, #2
        "00010054"  # b.eq #0x9f01290c
        "802a4079"  # ldrh w0, [x20, #0x14]
        "01040151"  # sub  w1, w0, #0x41
        "213c0053"  # uxth w1, w1
        "3f040071"  # cmp  w1, #1
        "69000054"  # b.ls #0x9f01290c
        "1f840071"  # cmp  w0, #0x21
        "e1fdff54"  # b.ne #0x9f0128c4
    )
    if data[0x12CDC:0x12CDC + len(gate_old)] != gate_old:
        raise SystemExit(f"{src}: unexpected bytes at 0x12cdc, refusing to patch")
    data[0x12CDC:0x12CDC + len(gate_old)] = NOP * 12

    # Original at file 0x5f318: b #0x5f328 (0x14000004); new: b #0x5f340 (0x1400000a)
    if data[0x5F318:0x5F31C] != bytes.fromhex("04000014"):
        raise SystemExit(f"{src}: unexpected bytes at 0x5f318, refusing to patch")
    data[0x5F318:0x5F31C] = bytes.fromhex("0a000014")
    dst.write_bytes(data)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pac-dir", required=True, type=Path,
                    help="directory with extracted stock fdl1-sign.bin and lk-fdl2-sign.bin")
    ap.add_argument("--out-dir", type=Path, default=Path("patched_loaders"),
                    help="output directory (default: ./patched_loaders)")
    ap.add_argument("--force", action="store_true", help="overwrite existing outputs")
    args = ap.parse_args()

    src1 = args.pac_dir / "fdl1-sign.bin"
    src2 = args.pac_dir / "lk-fdl2-sign.bin"
    for src in (src1, src2):
        if not src.is_file():
            raise SystemExit(f"missing stock file: {src}")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    dst1 = args.out_dir / "fdl1-dl.bin"
    dst2 = args.out_dir / "fdl2-dl.bin"
    for dst in (dst1, dst2):
        if dst.exists() and not args.force:
            raise SystemExit(f"{dst} exists; use --force to overwrite")

    patch_fdl1(src1, dst1)
    patch_fdl2(src2, dst2)

    for src, dst in ((src1, dst1), (src2, dst2)):
        print(f"{src.name}: {src.stat().st_size} B sha256={sha256(src)}")
        print(f"  -> {dst.name}: {dst.stat().st_size} B sha256={sha256(dst)}")
    print("Keep the original stock files untouched and do not commit patched loaders.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
