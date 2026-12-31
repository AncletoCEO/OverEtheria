#!/usr/bin/env python3
"""Registers `MWo` overlays from OL.BIN for ps2-native-recomp.

    python scripts/register-overlay.py OL.BIN menu.bin games/oz/overlays
    python scripts/register-overlay.py OL.BIN --all games/sword/overlays [--symbols-dir decomp/symbols]
    python scripts/register-overlay.py OL.BIN --all games/oz/overlays --discover-gaps

Does what was done by hand for the PAL version:

1. finds the module(s) by name in `OL.BIN` (or all non-stub modules with `--all`)
   and copies each full blob (header + text + data) to `<overlays>/<base>_<crc>.bin`,
   which the runtime loads exactly as it sits in RAM;
2. also writes a small image at the `_static_init` address, because that code lives
   in the data area and the translator only analyzes the text range;
3. prints to stdout the entries for `entries.txt`:
   - with `--symbols-dir`, seeds the verified function starts from `<symbols>/<stem>.csv`
     plus offset `0x40`, AND scans uncovered `.text` gaps for stack prologues
     (`addiu/daddiu sp,-N`) and non-zero return-starts after `jr ra` + delay slot
     (closing frameless functions such as `0x15B090` in `mission20.bin` without
     inflating switches to full-words);
   - with `--discover-gaps` (and no `--symbols-dir`, e.g. JP `SLPM_660.33` / `oz`),
     uses compact symbol-agnostic prologue + return-start discovery on non-full-word
     modules instead of PAL symbol offsets or full-word tables;
   - otherwise seeds one entry per word of the text range (preserving menu.bin behavior);
   - plus one entry (`:0`) for each `_static_init` image.

The MWo3 header is used by the runtime patch to know where the text starts and ends;
no size has to be passed by hand.
"""
import argparse
import binascii
import csv
import os
import struct
import sys

HEADER = 0x40
JR_RA = 0x03E00008


def modules(data):
    at = 0
    while True:
        at = data.find(b'MWo', at)
        if at < 0:
            return
        if at + HEADER <= len(data) and data[at + 3] in (ord('1'), ord('2'), ord('3')):
            ident, base, text, dsize, bss = struct.unpack_from('<5I', data, at + 4)
            name = data[at + 0x20:at + 0x40].split(b'\x00')[0].decode('ascii', 'replace')
            if 0x100000 <= base <= 0x200000 and text and name:
                yield {
                    'at': at,
                    'id': ident,
                    'base': base,
                    'text': text,
                    'data': dsize,
                    'bss': bss,
                    'static_init': struct.unpack_from('<I', data, at + 0x18)[0],
                    'static_init_end': struct.unpack_from('<I', data, at + 0x1C)[0],
                    'name': name,
                }
        at += 1


def discover_text_entries(blob, text_end, covered_intervals=None):
    """Discover stack prologues and non-zero return-starts in uncovered `.text` gaps."""
    covered = bytearray(text_end // 4)
    if covered_intervals:
        for start, end in covered_intervals:
            lo = max(HEADER, start) & ~3
            hi = min(text_end, end)
            for off in range(lo, hi, 4):
                covered[off >> 2] = 1

    words = [struct.unpack_from('<I', blob, off)[0] for off in range(0, text_end, 4)]
    found = set()

    # 1. Stack frame prologues (addiu/daddiu sp, sp, -N) across `.text`.
    for off in range(HEADER, text_end, 4):
        w = words[off >> 2]
        if (w & 0xFFFF8000) in (0x27BD8000, 0x67BD8000):
            found.add(off)

    # 2. Return-starts: first non-zero word after `jr ra` + delay slot (+ <=36 B zero padding)
    #    across `.text` (even when a Ghidra CSV interval mis-merged the previous epilogue with
    #    the next frameless function, e.g. `mission02.bin` 0x154260 -> 0x154270).
    for off in range(HEADER, text_end - 8, 4):
        if words[off >> 2] != JR_RA:
            continue
        at = off + 8
        while at < text_end and (at - off) < 40 and words[at >> 2] == 0:
            at += 4
        if at < text_end and words[at >> 2] != 0:
            nxt = (at + 4) >> 2
            if words[at >> 2] == JR_RA and (at + 4 < text_end) and (
                (words[nxt] & 0xFFFF8000) in (0x27BD8000, 0x67BD8000)
            ):
                continue
            found.add(at)

    return sorted(found)


def register_one(data, module, out_dir, symbols_dir=None, full_words=True, discover_gaps=False):
    size = HEADER + module['text'] + module['data']
    blob = data[module['at']:module['at'] + size]
    if len(blob) != size:
        sys.exit('the module runs past the end of the file')

    os.makedirs(out_dir, exist_ok=True)
    crc = binascii.crc32(blob) & 0xFFFFFFFF
    image = '%08X_%08X.bin' % (module['base'], crc)
    open(os.path.join(out_dir, image), 'wb').write(blob)
    print('# image %s (%s): base 0x%x, text 0x%x, data 0x%x' %
          (image, module['name'], module['base'], module['text'], module['data']), file=sys.stderr)

    init_names = []
    start, end = module['static_init'], module['static_init_end']
    if start and end > start:
        # `_static_init` is the table of function pointers to run, not the code itself:
        # in the PAL menu it is 0x1A1B20 and the one pointer inside is 0x1A1B00, where
        # the code lives. Each pointed address gets its own small image.
        offset = start - module['base']
        table = blob[offset:offset + (end - start)]
        starts = []
        for at in range(0, len(table) - 3, 4):
            target = struct.unpack_from('<I', table, at)[0]
            if module['base'] <= target < module['base'] + len(blob) and target not in starts:
                starts.append(target)
        if not starts:  # no table: the field points at the code
            starts = [start]
        for target in starts[:64]:
            code = blob[target - module['base']:target - module['base'] + 0x400]
            code += b'\x00' * ((4 - len(code) % 4) % 4)
            if len(code) < 0x400:
                code += b'\x00' * (0x400 - len(code))
            init_crc = binascii.crc32(code) & 0xFFFFFFFF
            init_name = '%08X_%08X' % (target, init_crc)
            open(os.path.join(out_dir, init_name + '.bin'), 'wb').write(code)
            init_names.append(init_name)
            print('# static init 0x%x: %s' % (target, init_name), file=sys.stderr)

    stem = os.path.splitext(module['name'])[0]
    csv_path = os.path.join(symbols_dir, stem + '.csv') if symbols_dir else None
    text_end = HEADER + module['text']
    lines = []
    if not full_words and csv_path and os.path.isfile(csv_path):
        offsets = []
        seen_off = set()
        intervals = []
        with open(csv_path, encoding='utf-8') as f:
            for row in csv.DictReader(f):
                off = int(row['address'], 16) - module['base']
                if HEADER <= off < text_end and (off & 3) == 0:
                    if off not in seen_off:
                        seen_off.add(off)
                        offsets.append(off)
                    raw_size = (row.get('size') or '').strip()
                    fsize = int(raw_size, 0) if raw_size else 4
                    intervals.append((off, off + max(4, fsize)))
        if HEADER not in seen_off:
            seen_off.add(HEADER)
            offsets.append(HEADER)
        for off in discover_text_entries(blob, text_end, intervals):
            if off not in seen_off:
                seen_off.add(off)
                offsets.append(off)
        for off in offsets:
            lines.append('%s:%x' % (image[:-4], off))
    elif not full_words and discover_gaps:
        offsets = [HEADER]
        seen_off = {HEADER}
        for off in discover_text_entries(blob, text_end):
            if off not in seen_off:
                seen_off.add(off)
                offsets.append(off)
        for off in offsets:
            lines.append('%s:%x' % (image[:-4], off))
    else:
        for offset in range(HEADER, text_end, 4):
            lines.append('%s:%x' % (image[:-4], offset))
    for init_name in init_names:
        lines.append('%s:0' % init_name)
    return lines


def main():
    ap = argparse.ArgumentParser(description='Register MWo overlay(s) from OL.BIN')
    ap.add_argument('ol_path')
    ap.add_argument('wanted_or_out',
                    help='module name (e.g. menu.bin), or out_dir when --all is given')
    ap.add_argument('out_dir', nargs='?', default=None,
                    help='output directory when registering a single module')
    ap.add_argument('--all', action='store_true',
                    help='register all non-stub MWo code modules (text > 256 bytes)')
    ap.add_argument('--symbols-dir', default=None,
                    help='folder with <module>.csv verified function starts (PAL/UNDUB SLES_537.68 only)')
    ap.add_argument('--discover-gaps', action='store_true',
                    help='use compact prologue + return-start discovery instead of full-words when --symbols-dir is absent')
    ap.add_argument('--full-words-for', default='menu.bin,prg_player_0.bin,mission01.bin,mission12.bin',
                    help='comma-separated modules that keep full-word seeding in --all mode')
    args = ap.parse_args()

    if args.all:
        if args.out_dir is not None:
            ap.error('unexpected extra argument %r with --all' % (args.out_dir,))
        out_dir = args.wanted_or_out
    else:
        if args.out_dir is None:
            ap.error('out_dir is required unless --all is given')
        out_dir = args.out_dir

    data = open(args.ol_path, 'rb').read()
    found = list(modules(data))
    if args.all:
        keep_full = {x.strip().lower() for x in args.full_words_for.split(',') if x.strip()}
        selected = [m for m in found if m['text'] > 256]
        if not selected:
            sys.exit('no code MWo modules found in %s' % args.ol_path)
        seen = set()
        for m in selected:
            use_full = (m['name'].lower() in keep_full) or (not args.symbols_dir and not args.discover_gaps)
            for line in register_one(data, m, out_dir, args.symbols_dir,
                                     full_words=use_full, discover_gaps=args.discover_gaps):
                if line not in seen:
                    seen.add(line)
                    print(line)
        return

    wanted = args.wanted_or_out
    module = next((m for m in found if m['name'].lower() == wanted.lower()), None)
    if not module:
        sys.exit('%s is not in %s' % (wanted, args.ol_path))
    for line in register_one(data, module, out_dir, args.symbols_dir,
                             full_words=not args.discover_gaps, discover_gaps=args.discover_gaps):
        print(line)


if __name__ == '__main__':
    main()
