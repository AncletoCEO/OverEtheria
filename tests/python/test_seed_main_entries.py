#!/usr/bin/env python3
"""Unit tests for scripts/seed-main-entries.py using synthetic ELF + CSV fixtures."""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "seed-main-entries.py"


def build_synthetic_elf(base=0x4C0000, size=0x400, words=None):
    """Minimal ELF32 LE MIPS executable with one RWX PT_LOAD segment."""
    phoff = 52
    code_off = 0x100
    data = bytearray(code_off + size)
    data[0:4] = b"\x7fELF"
    data[4] = 1
    data[5] = 1
    data[6] = 1
    struct.pack_into("<H", data, 16, 2)
    struct.pack_into("<H", data, 18, 8)
    struct.pack_into("<I", data, 20, 1)
    struct.pack_into("<I", data, 24, base)
    struct.pack_into("<I", data, 28, phoff)
    struct.pack_into("<H", data, 40, 52)
    struct.pack_into("<H", data, 42, 32)
    struct.pack_into("<H", data, 44, 1)
    struct.pack_into("<8I", data, phoff, 1, code_off, base, base, size, size, 7, 0x10)
    if words:
        for addr, word in words.items():
            struct.pack_into("<I", data, code_off + (addr - base), word)
    return bytes(data)


def run_seed(*args):
    return subprocess.run(
        [sys.executable, "-I", str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
    )


class SeedMainEntriesTest(unittest.TestCase):
    def test_seeds_csv_gaps_post_rodata_and_merges_idempotently(self):
        base = 0x4C0000
        heuristic_end = 0x4C0200
        # Layout:
        # 0x4C0000..0x4C0018: CSV function ending in jr ra; nop
        # 0x4C0020..0x4C0028: uncovered frameless gap function (return-start after 0x4C0010 jr ra)
        # 0x4C0080..0x4C008C: uncovered prologue gap function (addiu sp, sp, -32)
        # 0x4C0220..0x4C0228: simulated rodata with fake prologue (must NOT be seeded)
        # 0x4C0300..0x4C0308: post-rodata static constructor #1 (referenced only by .ctors)
        # 0x4C0320..0x4C0328: post-rodata static constructor #2 (in CSV)
        # 0x4C0330..0x4C033C: NULL-terminated .ctors table -> [0x4C0300, 0x4C0320, 0]
        words = {
            0x4C0000: 0x27BDFFE0,
            0x4C0010: 0x03E00008,  # jr ra
            0x4C0014: 0x00000000,  # nop
            0x4C0020: 0x24020001,  # uncovered frameless gap start
            0x4C0024: 0x03E00008,
            0x4C0080: 0x27BDFFE0,  # uncovered prologue gap start
            0x4C0084: 0x03E00008,
            0x4C0220: 0x27BDFFE0,  # inside rodata (between heuristic_end and post-rodata)
            0x4C0300: 0x8383FC10,  # post-rodata ctor #1 (frameless)
            0x4C0304: 0x03E00008,
            0x4C0320: 0x27BDFFE0,  # post-rodata ctor #2 (in CSV)
            0x4C0324: 0x03E00008,
            0x4C0330: 0x004C0300,  # .ctors[0]
            0x4C0334: 0x004C0320,  # .ctors[1]
            0x4C0338: 0x00000000,  # .ctors end
        }
        with tempfile.TemporaryDirectory(prefix="seed-main-") as work:
            w = Path(work)
            elf = w / "SLES_537.68"
            csv_path = w / "main.csv"
            entries = w / "entries.txt"
            elf.write_bytes(build_synthetic_elf(base=base, size=0x400, words=words))
            csv_path.write_text(
                "module,address,size,name,kind,source\n"
                "main,0x4c0000,24,entry,function,ghidra\n"
                "main,0x4c0320,16,ctor2,function,ghidra\n",
                encoding="utf-8",
            )
            entries.write_text("# existing overlay & main\n00100000_DEADBEEF:40\n4c0000\n", encoding="utf-8")

            r1 = run_seed(
                elf, "--symbols", csv_path, "--entries", entries,
                "--text-begin", hex(base), "--heuristic-end", hex(heuristic_end),
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            lines = entries.read_text(encoding="utf-8").splitlines()
            # Existing lines preserved without duplicating 4c0000
            self.assertIn("00100000_DEADBEEF:40", lines)
            self.assertEqual(lines.count("4c0000"), 1)
            self.assertNotIn("004c0000", lines)
            # Gaps and both post-rodata constructors seeded; rodata fake prologue excluded
            self.assertIn("004c0020", lines)
            self.assertIn("004c0080", lines)
            self.assertIn("004c0300", lines)
            self.assertIn("004c0320", lines)
            self.assertNotIn("004c0220", lines)

            # Second run must be completely idempotent (0 added).
            r2 = run_seed(
                elf, "--symbols", csv_path, "--entries", entries,
                "--text-begin", hex(base), "--heuristic-end", hex(heuristic_end),
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("0 added", r2.stdout)
            self.assertEqual(entries.read_text(encoding="utf-8").splitlines(), lines)


if __name__ == "__main__":
    unittest.main()
