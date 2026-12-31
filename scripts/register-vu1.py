#!/usr/bin/env python3
"""Extract VU1 microprograms AOT from a PS2 boot ELF (e.g. SLES_537.68) for vurecomp.

    python3 scripts/register-vu1.py <elf> <out_vu1_dir>

Scans 16-byte-aligned PS2 DMATag + VIF MPG (cmd 0x4A) chains in the ELF,
reconstructs each 16 KiB VU1 code image, computes the exact `program_key`
used by `ps2-native-recomp` (`runtime/include/ps2/vu_ops.hpp`), and writes
deduplicated `<key16>_<pc4>.bin` files to `<out_vu1_dir>`.

Best-effort by design: if an unknown ELF contains no recognizable VIF MPG
chains, prints a short diagnostic and exits 0 so `prepare-game` never breaks.
"""
import argparse
import os
import struct
import sys
from pathlib import Path

VU1_SIZE = 16384
VU1_MASK = VU1_SIZE - 1
FNV_OFFSET = 0xCBF29CE484222325
FNV_PRIME = 0x100000001B3
MASK64 = 0xFFFFFFFFFFFFFFFF

BRANCH_OPS = frozenset((0x20, 0x21, 0x24, 0x25, 0x28, 0x29, 0x2C, 0x2D, 0x2E, 0x2F))
JR_OPS = frozenset((0x24, 0x25))
UNCOND_OPS = frozenset((0x20, 0x21))
LINK_OPS = frozenset((0x21, 0x25))


def _branch_target(lo, pc):
    imm = lo & 0x7FF
    if imm & 0x400:
        imm -= 0x800
    return (pc + 8 + imm * 8) & VU1_MASK


def reachable(code, entry):
    """Exact Python mirror of ps2::vu::reachable(code, 16383u, entry)."""
    seen = bytearray(VU1_SIZE // 8)
    work = [entry & VU1_MASK]
    out = []
    while work:
        pc = work.pop()
        stop_after = -1
        for _ in range(4096):
            if seen[pc >> 3]:
                break
            seen[pc >> 3] = 1
            out.append(pc)
            if stop_after == 0:
                break
            if stop_after > 0:
                stop_after -= 1
            lo, hi = struct.unpack_from("<II", code, pc)
            if hi & 0x40000000:
                stop_after = 0
            if not (hi & 0x80000000):
                op = lo >> 25
                if op in BRANCH_OPS:
                    if op not in JR_OPS:
                        work.append(_branch_target(lo, pc))
                    if op in LINK_OPS:
                        work.append((pc + 16) & VU1_MASK)
                    if op in UNCOND_OPS or op in JR_OPS:
                        stop_after = 0
            pc = (pc + 8) & VU1_MASK
    out.sort()
    return out


def program_key(code, pcs, entry):
    """Exact Python mirror of ps2::vu::program_key(code, pcs, entry)."""
    h = (FNV_OFFSET ^ (entry & VU1_MASK)) & MASK64
    for pc in pcs:
        lo, hi = struct.unpack_from("<II", code, pc)
        for v in (pc, lo, hi):
            for shift in (0, 8, 16, 24):
                h ^= (v >> shift) & 0xFF
                h = (h * FNV_PRIME) & MASK64
    return h


def extract_mpg_chains(elf_bytes):
    """Return list of (elf_offset, span_end, vu1_16k_bytes) for every valid VIF MPG DMA chain."""
    chains = []
    n = len(elf_bytes)
    for off in range(0, n - 32, 16):
        w0, w1, _w2, w3 = struct.unpack_from("<4I", elf_bytes, off)
        tag_id = (w0 >> 28) & 0x7
        qwc = w0 & 0xFFFF
        # DMATag CNT(1)/RET(6)/END(7) with addr==0 and VIF MPG (0x4A) starting at word 3
        if tag_id not in (1, 6, 7) or (w0 & 0x0FFF0000) != 0 or not (1 <= qwc <= 0x450) or w1 != 0:
            continue
        if (w3 >> 24) != 0x4A or (w3 & 0xFFFF) >= 0x800:
            continue
        end = off + 16 + qwc * 16
        if end > n:
            continue
        pos = off + 8
        mem = bytearray(VU1_SIZE)
        mpgs = []
        ok = True
        while pos + 4 <= end:
            cw = struct.unpack_from("<I", elf_bytes, pos)[0]
            pos += 4
            cmd = (cw >> 24) & 0x7F
            if cmd == 0x00:  # VIF NOP
                continue
            if cmd == 0x4A:  # VIF MPG
                raw_num = (cw >> 16) & 0xFF
                count = 256 if raw_num == 0 else raw_num
                imm = cw & 0xFFFF
                boff = (imm * 8) & VU1_MASK
                blen = count * 8
                if pos + blen > end or imm + count > 2048:
                    ok = False
                    break
                mem[boff:boff + blen] = elf_bytes[pos:pos + blen]
                mpgs.append((boff, blen))
                pos += blen
            elif cmd in (0x14, 0x15, 0x17):  # MSCAL / MSCALF / MSCNT
                continue
            else:
                ok = False
                break
        if ok and mpgs:
            span_end = max(boff + blen for boff, blen in mpgs)
            chains.append((off, span_end, bytes(mem)))
    return chains


def discover_entries(mem, span_end):
    """Return minimal uncovered entry PCs covering the full VU1 image (entry 0 + E-bit/B/JR roots)."""
    entries = []
    covered = set()

    pcs0 = reachable(mem, 0)
    covered.update(pcs0)
    entries.append((0, pcs0))

    cands = set()
    for pc in range(0, span_end, 8):
        lo, hi = struct.unpack_from("<II", mem, pc)
        if hi & 0x40000000:
            nxt = (pc + 16) & VU1_MASK
            if nxt < span_end:
                cands.add(nxt)
        if not (hi & 0x80000000) and (lo >> 25) in (0x20, 0x21, 0x24, 0x25):
            nxt = (pc + 16) & VU1_MASK
            if nxt < span_end:
                cands.add(nxt)

    for ep in sorted(cands):
        lo, hi = struct.unpack_from("<II", mem, ep)
        if lo == 0 and hi == 0:
            continue
        if ep not in covered:
            pcs = reachable(mem, ep)
            covered.update(pcs)
            entries.append((ep, pcs))
    return entries


def register_vu1(elf_path, out_dir):
    elf_bytes = Path(elf_path).read_bytes()
    chains = extract_mpg_chains(elf_bytes)
    if not chains:
        print(f"[register-vu1] no VIF MPG microprogram chains found in {elf_path} (skipped)")
        return {"chains": 0, "unique_programs": 0, "written": 0, "existing": 0}

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    seen_keys = set()
    written = 0
    existing = 0
    for _off, span_end, mem in chains:
        for ep, pcs in discover_entries(mem, span_end):
            key = program_key(mem, pcs, ep)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            dst = out / f"{key:016X}_{ep:04X}.bin"
            if dst.is_file():
                existing += 1
            else:
                dst.write_bytes(mem)
                written += 1

    print(
        f"[register-vu1] {len(chains)} MPG chains -> {len(seen_keys)} unique VU1 roots "
        f"({written} written, {existing} already present) in {out}"
    )
    return {
        "chains": len(chains),
        "unique_programs": len(seen_keys),
        "written": written,
        "existing": existing,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Extract AOT VU1 microprograms from a PS2 ELF for vurecomp")
    ap.add_argument("elf", help="path to boot ELF (e.g. SLES_537.68)")
    ap.add_argument("out_dir", help="destination games/<id>/vu1 directory")
    args = ap.parse_args(argv)
    if not Path(args.elf).is_file():
        print(f"[register-vu1] error: ELF not found: {args.elf}", file=sys.stderr)
        return 1
    register_vu1(args.elf, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
