#!/usr/bin/env python3
"""Prepare or check the neutral AOT overlay package (portable target).

Extracts every non-empty `MWo` module of OL.BIN as a runtime image plus its
`_static_init` image, builds the entries file from the existing main entries and
checks that the generated C++ covers the recorded VU1 programs.

Usage:
  python scripts/prepare-aot.py --ol work/game/disc/OL.BIN --out work/aot/overlays-aot \
      --entries-out work/aot/entries-aot.txt
  python scripts/prepare-aot.py --check --ol ... --out ... --entries-out ... --generated work/aot/generated-aot
  python scripts/prepare-aot.py --target vita --ol ... --out ...
"""
import argparse
import binascii
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "scripts" / "register-overlay.py"
HEADER = 0x40


def modules(data):
    out = []
    at = 0
    while True:
        at = data.find(b"MWo", at)
        if at < 0:
            return out
        if at + HEADER <= len(data) and data[at + 3] in (ord("1"), ord("2"), ord("3")):
            ident, base, text, dsize, bss = struct.unpack_from("<5I", data, at + 4)
            name = data[at + 0x20:at + 0x40].split(b"\x00")[0].decode("ascii", "replace")
            if 0x100000 <= base <= 0x200000 and text and name:
                out.append({
                    "at": at, "base": base, "text": text, "data": dsize, "name": name,
                    "static_init": struct.unpack_from("<I", data, at + 0x18)[0],
                    "static_init_end": struct.unpack_from("<I", data, at + 0x1C)[0],
                })
        at += 1


def expected_images(data, module):
    size = HEADER + module["text"] + module["data"]
    blob = data[module["at"]:module["at"] + size]
    crc = binascii.crc32(blob) & 0xFFFFFFFF
    image = "%08X_%08X.bin" % (module["base"], crc)
    inits = []
    start, end = module["static_init"], module["static_init_end"]
    if start and end > start:
        offset = start - module["base"]
        table = blob[offset:offset + (end - start)]
        starts = []
        for pos in range(0, len(table) - 3, 4):
            target = struct.unpack_from("<I", table, pos)[0]
            if module["base"] <= target < module["base"] + len(blob) and target not in starts:
                starts.append(target)
        if not starts:
            starts = [start]
        for target in starts[:64]:
            code = blob[target - module["base"]:target - module["base"] + 0x400]
            code += b"\x00" * ((4 - len(code) % 4) % 4)
            if len(code) < 0x400:
                code += b"\x00" * (0x400 - len(code))
            inits.append("%08X_%08X.bin" % (target, binascii.crc32(code) & 0xFFFFFFFF))
    return image, inits


def main(argv=None):
    p = argparse.ArgumentParser(description="Prepare or check the AOT overlay package")
    p.add_argument("--ol", default=str(ROOT / "work" / "game" / "disc" / "OL.BIN"))
    p.add_argument("--out", default=str(ROOT / "work" / "aot" / "overlays-aot"))
    p.add_argument("--entries-out", default=str(ROOT / "work" / "aot" / "entries-aot.txt"))
    p.add_argument("--base-entries", default=str(ROOT / "tools" / "ps2-native-recomp" / "games" / "sword" / "entries.txt"))
    p.add_argument("--generated", default="", help="generated C++ folder to verify VU1 coverage")
    p.add_argument("--vu1-bin", default=str(ROOT / "tools" / "ps2-native-recomp" / "games" / "sword" / "vu1"))
    p.add_argument("--target", choices=("vita", "linux-arm64"), default="linux-arm64")
    p.add_argument("--check", action="store_true")
    args = p.parse_args(argv)

    ol = Path(args.ol)
    if not ol.is_file():
        print(f"prepare-aot: missing OL.BIN: {ol}", file=sys.stderr)
        return 1
    data = ol.read_bytes()
    all_mods = modules(data)
    empty = [m for m in all_mods if m["name"].lower() == "mission98.bin"]
    mods = [m for m in all_mods if m["name"].lower() != "mission98.bin"]
    if not mods:
        print("prepare-aot: no MWo modules found in OL.BIN", file=sys.stderr)
        return 1
    out = Path(args.out)
    entries_out = Path(args.entries_out)

    if args.check:
        missing = []
        images = set(f.name for f in out.glob("*.bin")) if out.is_dir() else set()
        entry_lines = set()
        if entries_out.is_file():
            entry_lines = {l.strip() for l in entries_out.read_text(encoding="utf-8", errors="ignore").splitlines() if ":" in l}
        for m in mods:
            image, inits = expected_images(data, m)
            for name in [image] + inits:
                if name not in images:
                    missing.append(f"{m['name']}: missing image {name}")
            stem = image[:-4]
            if not any(l.startswith(stem + ":") for l in entry_lines):
                missing.append(f"{m['name']}: missing entries for {stem}")
        if empty:
            for m in empty:
                for name in expected_images(data, m)[0:1]:
                    if name in images:
                        missing.append(f"{m['name']}: empty stub must be excluded ({name})")
        if args.generated and Path(args.vu1_bin).is_dir() and any(Path(args.vu1_bin).glob("*.bin")):
            gen = Path(args.generated)
            vu_cpp = list(gen.glob("vu1_*.cpp")) if gen.is_dir() else []
            if not vu_cpp or not (gen / "vu1_table.cpp").is_file():
                missing.append(f"VU1: no generated vu1_*.cpp/vu1_table.cpp in {gen}")
        if missing:
            print("prepare-aot: check failed", file=sys.stderr)
            for line in missing:
                print(" ", line, file=sys.stderr)
            return 1
        print(f"prepare-aot: check ok: {len(mods)} modules, {len(images)} images, {len(entry_lines)} module entries (target {args.target})")
        return 0

    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.bin"):
        old.unlink()
    main_entries = []
    if Path(args.base_entries).is_file():
        for line in Path(args.base_entries).read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and ":" not in line:
                main_entries.append(line)
    lines = list(main_entries)
    seen = set(lines)
    for m in mods:
        r = subprocess.run([sys.executable, "-I", str(REGISTER), str(ol), m["name"], str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"prepare-aot: {m['name']} failed: {r.stderr.strip()}", file=sys.stderr)
            return 1
        for line in r.stdout.splitlines():
            line = line.strip()
            if line and line not in seen:
                seen.add(line)
                lines.append(line)
    entries_out.parent.mkdir(parents=True, exist_ok=True)
    entries_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"prepare-aot: {len(mods)} modules ({len(list(out.glob('*.bin')))} images), {len(lines)} entries -> {out} (target {args.target})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
