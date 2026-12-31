#!/usr/bin/env python3
"""Seed `entries.txt` with verified `main` functions, uncovered `.text` gap starts,
and post-rodata static initializer entries for SLES_537.68.

Usage:
    python3 scripts/seed-main-entries.py <SLES_537.68> --symbols decomp/symbols/main.csv [--entries games/sword/entries.txt]
"""
import argparse
import csv
import os
import struct
import sys
from pathlib import Path

DEFAULT_TEXT_BEGIN = 0x004C0000
DEFAULT_HEURISTIC_END = 0x008752D8
JR_RA = 0x03E00008


def load_exec_segments(elf_bytes):
    """Return list of (vaddr, bytes_slice) for executable PT_LOAD segments with file contents."""
    if len(elf_bytes) < 52 or elf_bytes[:4] != b'\x7fELF' or elf_bytes[4] != 1 or elf_bytes[5] != 1:
        raise ValueError('expected 32-bit little-endian ELF')
    phoff, = struct.unpack_from('<I', elf_bytes, 28)
    phentsize, phnum = struct.unpack_from('<HH', elf_bytes, 42)
    segs = []
    for i in range(phnum):
        p_type, p_offset, p_vaddr, _p_paddr, p_filesz, _p_memsz, p_flags, _p_align = struct.unpack_from(
            '<8I', elf_bytes, phoff + i * phentsize
        )
        if p_type == 1 and p_filesz > 0 and (p_flags & 1):
            segs.append((p_vaddr, elf_bytes[p_offset:p_offset + p_filesz]))
    return segs


def read_word(segs, addr):
    if addr & 3:
        return None
    for base, data in segs:
        if base <= addr and addr + 4 <= base + len(data):
            return struct.unpack_from('<I', data, addr - base)[0]
    return None


def in_exec(segs, addr):
    return read_word(segs, addr) is not None


def load_symbols_csv(csv_path):
    """Return sorted list of (address, size) from a symbols CSV."""
    rows = []
    with open(csv_path, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            addr = int(row['address'], 16)
            raw_size = (row.get('size') or '').strip()
            size = int(raw_size, 0) if raw_size else 4
            if (addr & 3) == 0:
                rows.append((addr, max(4, size)))
    rows.sort()
    return rows


def scan_range_for_gaps(segs, start_addr, end_addr, covered_intervals):
    """Discover stack prologues and non-zero return-starts in uncovered gaps of [start_addr, end_addr)."""
    start_addr &= ~3
    end_addr &= ~3
    if end_addr <= start_addr:
        return set()

    n_words = (end_addr - start_addr) // 4
    covered = bytearray(n_words)
    for lo, hi in covered_intervals:
        c0 = max(start_addr, lo) & ~3
        c1 = min(end_addr, hi)
        for addr in range(c0, c1, 4):
            covered[(addr - start_addr) >> 2] = 1

    # Load words once for fast scanning.
    words = [read_word(segs, start_addr + (i << 2)) for i in range(n_words)]
    found = set()

    # 1. Stack prologues (addiu/daddiu sp, sp, -N) in uncovered regions.
    for i, w in enumerate(words):
        if w is None or covered[i]:
            continue
        if (w & 0xFFFF8000) in (0x27BD8000, 0x67BD8000):
            found.add(start_addr + (i << 2))

    # 2. Non-zero return-starts after `jr ra` + delay slot (+ <=36 B zero padding) landing in a gap.
    for i in range(max(0, n_words - 2)):
        if words[i] != JR_RA:
            continue
        j = i + 2
        while j < n_words and (j - i) < 10 and words[j] == 0:
            j += 1
        if j < n_words and words[j] not in (None, 0) and not covered[j]:
            # Skip dead single-word `jr ra` padding immediately preceding a stack prologue.
            if words[j] == JR_RA and (j + 1 < n_words) and (
                words[j + 1] is not None and (words[j + 1] & 0xFFFF8000) in (0x27BD8000, 0x67BD8000)
            ):
                continue
            found.add(start_addr + (j << 2))

    return found


def collect_main_seeds(elf_bytes, csv_path, text_begin=DEFAULT_TEXT_BEGIN, heuristic_end=DEFAULT_HEURISTIC_END):
    segs = load_exec_segments(elf_bytes)
    symbols = load_symbols_csv(csv_path)

    seeds = set()
    main_intervals = []
    post_rodata_addrs = []
    post_intervals = []

    for addr, size in symbols:
        if not in_exec(segs, addr):
            continue
        seeds.add(addr)
        if addr < heuristic_end:
            main_intervals.append((addr, addr + size))
        else:
            post_rodata_addrs.append((addr, size))
            post_intervals.append((addr, addr + size))

    # Scan uncovered gaps inside main .text [text_begin, heuristic_end).
    gap_seeds = scan_range_for_gaps(segs, text_begin, heuristic_end, main_intervals)
    seeds.update(gap_seeds)

    # Scan around the post-rodata static initializer island (e.g. 0x009F1880..0x009F2974),
    # staying strictly outside rodata (never scanning the rodata gap before the island).
    if post_rodata_addrs:
        min_post = min(a for a, _ in post_rodata_addrs)
        max_post = max(a + s for a, s in post_rodata_addrs)
        probe_lo = max(heuristic_end, min_post - 0x200)
        probe_hi = max_post + 0x1000
        jrs = [a for a in range(probe_lo & ~3, probe_hi & ~3, 4) if read_word(segs, a) == JR_RA]
        if jrs:
            last_jr = jrs[-1]
            # Look for the MWCC NULL-terminated .ctors pointer table right after the last jr ra.
            tbl = last_jr + 8
            while tbl < last_jr + 0x40 and read_word(segs, tbl) == 0:
                tbl += 4
            ctor_targets = []
            cur = tbl
            while cur < tbl + 0x400:
                val = read_word(segs, cur)
                if val is None or val == 0:
                    break
                if (val & 3) == 0 and probe_lo <= val < last_jr and in_exec(segs, val):
                    ctor_targets.append(val)
                    cur += 4
                else:
                    ctor_targets.clear()
                    break
            seeds.update(ctor_targets)
            island_lo = min([min_post] + ctor_targets)
            island_hi = last_jr + 8
        else:
            island_lo = max(heuristic_end, min_post - 0x80)
            island_hi = max_post + 0x100
        post_gap_seeds = scan_range_for_gaps(segs, island_lo, island_hi, post_intervals)
        seeds.update(post_gap_seeds)

    return sorted(seeds)


def parse_existing_main_entries(text):
    existing = set()
    for line in text.splitlines():
        stripped = line.split('#', 1)[0].strip()
        if not stripped:
            continue
        for tok in stripped.split():
            if ':' in tok:
                continue
            try:
                existing.add(int(tok, 16))
            except ValueError:
                pass
    return existing


def merge_entries_file(entries_path, seeds):
    path = Path(entries_path)
    original = path.read_text(encoding='utf-8') if path.is_file() else ''
    existing = parse_existing_main_entries(original)
    to_add = [addr for addr in seeds if addr not in existing]
    if not to_add:
        return 0
    path.parent.mkdir(parents=True, exist_ok=True)
    prefix = '' if (not original or original.endswith('\n')) else '\n'
    payload = ''.join(f'{addr:08x}\n' for addr in to_add)
    with open(path, 'a', encoding='utf-8', newline='\n') as f:
        if prefix:
            f.write(prefix)
        f.write(payload)
    return len(to_add)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Seed main executable entries from symbols CSV + uncovered code gaps')
    ap.add_argument('elf', help='path to boot ELF (e.g. SLES_537.68)')
    ap.add_argument('--symbols', required=True, help='path to main.csv')
    ap.add_argument('--entries', default=None, help='entries.txt file to update idempotently (prints to stdout if omitted)')
    ap.add_argument('--text-begin', default=hex(DEFAULT_TEXT_BEGIN), help='start of main .text range (hex)')
    ap.add_argument('--heuristic-end', default=hex(DEFAULT_HEURISTIC_END), help='end of main .text / start of rodata (hex)')
    args = ap.parse_args(argv)

    elf_bytes = Path(args.elf).read_bytes()
    text_begin = int(args.text_begin, 16)
    heuristic_end = int(args.heuristic_end, 16)
    seeds = collect_main_seeds(elf_bytes, args.symbols, text_begin=text_begin, heuristic_end=heuristic_end)

    if args.entries:
        added = merge_entries_file(args.entries, seeds)
        print(f'[seed-main] {len(seeds)} total seeds, {added} added to {args.entries}')
    else:
        for addr in seeds:
            print(f'{addr:08x}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
