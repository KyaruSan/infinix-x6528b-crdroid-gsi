#!/usr/bin/env python3
"""Print and sanity-check an Android Verified Boot (AVB) vbmeta header.

Usage:
    python3 avb_header_info.py vbmeta_a.hdr [more.hdr ...]

The header file may be the first 256 bytes of a vbmeta partition (which is
what scripts/audit_partitions.sh dumps) or a full vbmeta image.
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

ALGORITHMS = {
    0: "NONE",
    1: "SHA256_RSA2048",
    2: "SHA256_RSA4096",
    3: "SHA256_RSA8192",
    4: "SHA512_RSA2048",
    5: "SHA512_RSA4096",
    6: "SHA512_RSA8192",
}


def u32(data: bytes, off: int) -> int:
    return struct.unpack_from(">I", data, off)[0]


def u64(data: bytes, off: int) -> int:
    return struct.unpack_from(">Q", data, off)[0]


def parse_header(data: bytes) -> dict:
    if len(data) < 256:
        raise ValueError(f"header too short: {len(data)} bytes (need >= 256)")
    if data[:4] != b"AVB0":
        raise ValueError(f"bad magic: {data[:4]!r} (expected b'AVB0')")
    return {
        "version_major": u32(data, 4),
        "version_minor": u32(data, 8),
        "auth_size": u64(data, 12),
        "aux_size": u64(data, 20),
        "algorithm": u32(data, 28),
        "hash_offset": u64(data, 32),
        "hash_size": u64(data, 40),
        "signature_offset": u64(data, 48),
        "signature_size": u64(data, 56),
        "public_key_offset": u64(data, 64),
        "public_key_size": u64(data, 72),
        "public_key_metadata_offset": u64(data, 80),
        "public_key_metadata_size": u64(data, 88),
        "descriptors_offset": u64(data, 96),
        "descriptors_size": u64(data, 104),
        "rollback_index": u64(data, 112),
        "flags": u32(data, 120),
        "rollback_index_location": u32(data, 124),
        "release_string": data[128:176].split(b"\0", 1)[0].decode("ascii", "replace"),
    }


def describe_flags(flags: int) -> str:
    parts = []
    if flags & 0x1:
        parts.append("HASHTREE_DISABLED")
    if flags & 0x2:
        parts.append("VERIFICATION_DISABLED")
    if flags & ~0x3:
        parts.append(f"UNKNOWN_BITS=0x{flags & ~0x3:x}")
    return "|".join(parts) if parts else "0 (full verification)"


def inspect(path: Path) -> int:
    data = path.read_bytes()
    header = parse_header(data)
    alg = ALGORITHMS.get(header["algorithm"], f"UNKNOWN({header['algorithm']})")
    flags = header["flags"]
    print(f"== {path} ==")
    print(f"  sha256              : {hashlib.sha256(data).hexdigest()}")
    print(f"  size                : {len(data)} bytes")
    print(f"  avb version         : {header['version_major']}.{header['version_minor']}")
    print(f"  algorithm           : {header['algorithm']} ({alg})")
    print(f"  auth/aux block size : {header['auth_size']} / {header['aux_size']}")
    print(f"  hash                : off={header['hash_offset']} size={header['hash_size']}")
    print(f"  signature           : off={header['signature_offset']} size={header['signature_size']}")
    print(f"  public key          : off={header['public_key_offset']} size={header['public_key_size']}")
    print(f"  descriptors         : off={header['descriptors_offset']} size={header['descriptors_size']}")
    print(f"  rollback index      : {header['rollback_index']} (location {header['rollback_index_location']})")
    print(f"  flags               : {flags} ({describe_flags(flags)})")
    print(f"  release string      : {header['release_string']!r}")

    # Basic structural checks that catch a truncated header dump.
    expected_auth = header["hash_size"] + header["signature_size"]
    if header["auth_size"] < expected_auth:
        print(f"  WARN: auth_size {header['auth_size']} < hash+sig {expected_auth}")
    if header["flags"] != 0:
        print("  WARN: flags != 0; an X6528B stock vbmeta should have flags=0")
    if len(data) >= 256 + header["aux_size"]:
        aux = data[256 + header["auth_size"]: 256 + header["auth_size"] + header["aux_size"]]
        if len(aux) == header["aux_size"] and header["descriptors_size"] <= len(aux):
            print("  note                : full image present; auxiliary block checks skipped")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(f"Usage: {argv[0]} FILE[,FILE...]", file=sys.stderr)
        return 2
    files: list[Path] = []
    for arg in argv[1:]:
        p = Path(arg)
        if p.is_dir():
            files.extend(sorted(p.glob("*.hdr")))
        else:
            files.append(p)
    if not files:
        print("No header files found", file=sys.stderr)
        return 2
    rc = 0
    for p in files:
        try:
            inspect(p)
        except Exception as exc:  # noqa: BLE001 - CLI diagnostics
            print(f"== {p} ==\n  ERROR: {exc}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
