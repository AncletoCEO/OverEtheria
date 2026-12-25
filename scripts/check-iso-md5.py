#!/usr/bin/env python3
"""Validate the MD5 of a user-provided Sword of Etheria ISO (no game content included).

Refuses unknown images before the build spends minutes decompiling an unsupported
disc. The known hashes are the three discs supported by the port; they are also
published in ``--list`` so the launcher/release pipeline can show them.

Usage:
  python scripts/check-iso-md5.py <iso>
  python scripts/check-iso-md5.py --list
  python scripts/check-iso-md5.py --json <iso>
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

KNOWN = {
    "b9c5115b77b7f05fbf14a67df8d3f99d": "Sword of Etheria (Europe) PAL",
    "fdb3934e53d775eaacfcd7e0bff3629c": "Oz (Japan) JP",
    "8bc55963222fcddc01734ba00ce9fee1": "The Sword of Etheria (E) UNDUB v1.0",
}


def md5_file(path):
    digest = hashlib.md5()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(16 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def classify(digest):
    return KNOWN.get(digest.lower())


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate the MD5 of a Sword of Etheria ISO")
    parser.add_argument("iso", nargs="?", help="path to the user-provided ISO")
    parser.add_argument("--list", action="store_true", help="print the supported MD5 hashes")
    parser.add_argument("--json", action="store_true", help="print machine-readable output")
    args = parser.parse_args(argv)

    if args.list:
        data = [{"md5": md5, "label": label} for md5, label in KNOWN.items()]
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            for md5, label in KNOWN.items():
                print(f"{md5}  {label}")
        return 0

    if not args.iso:
        parser.error("missing ISO path (or use --list)")

    path = Path(args.iso)
    if not path.is_file():
        print(f"error: ISO not found: {path}", file=sys.stderr)
        return 1

    digest = md5_file(path)
    label = classify(digest)
    if not label:
        print(f"error: unsupported ISO MD5 {digest}", file=sys.stderr)
        print("supported discs:", file=sys.stderr)
        for md5, known in KNOWN.items():
            print(f"  {md5}  {known}", file=sys.stderr)
        return 1

    result = {"ok": True, "md5": digest, "label": label, "path": str(path)}
    if args.json:
        print(json.dumps(result))
    else:
        print(f"ok {digest} {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
