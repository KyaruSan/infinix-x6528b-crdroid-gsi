#!/usr/bin/env python3
"""Render init/adb_debug.prop from the template and your own ADB public key.

Usage:
  python3 tools/render_adb_debug_prop.py \
      --key-file ~/.android/adbkey.pub \
      --out adb_debug.prop

Android init expands '$...' inside vendor prop commands, so the template and
the rendered file must not contain '$'. This script enforces that, validates
the ADB public key, and rejects leftover placeholders.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

KEY_RE = re.compile(r"^[A-Za-z0-9+/=]+(?: [^\r\n'$]*)?$")


def main() -> int:
    repo = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--template", type=Path, default=repo / "init" / "adb_debug.prop.template")
    ap.add_argument("--key-file", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    try:
        template = args.template.read_text(encoding="utf-8")
        key = args.key_file.read_text(encoding="utf-8").strip()
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if "$" in template:
        print("ERROR: template contains '$'; Android init would expand it", file=sys.stderr)
        return 1
    if "\n" in key or "\r" in key:
        print("ERROR: ADB public key must be a single line", file=sys.stderr)
        return 1
    if not KEY_RE.match(key):
        print(
            "ERROR: key must look like '<base64 blobs> [comment]' with no single quote or '$'",
            file=sys.stderr,
        )
        return 1
    if "__ADB_KEY__" not in template:
        print("ERROR: template has no __ADB_KEY__ placeholder", file=sys.stderr)
        return 1

    rendered = template.replace("__ADB_KEY__", key)
    if "$" in rendered:
        print("ERROR: rendered prop contains '$'", file=sys.stderr)
        return 1
    if "__" in rendered:
        leftovers = sorted(set(re.findall(r"__[A-Z0-9_]+__", rendered)))
        if leftovers:
            print(f"ERROR: unrendered placeholders: {leftovers}", file=sys.stderr)
            return 1

    args.out.write_text(rendered, encoding="utf-8")
    try:
        args.out.chmod(0o644)
    except OSError:
        pass
    comment = key.split(" ", 1)[1] if " " in key else ""
    print(f"wrote {args.out} ({len(rendered)} bytes, key comment: {comment or '<none>'!r})")
    print("next: verify `grep -F '$' adb_debug.prop` prints nothing, then inspect init/README.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
