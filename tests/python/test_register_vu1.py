#!/usr/bin/env python3
"""Unit tests for scripts/register-vu1.py using synthetic VIF MPG DMA chains."""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "register-vu1.py"

spec = importlib.util.spec_from_file_location("register_vu1", SCRIPT)
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)


def make_mpg_chain(vu_insns):
    """Wrap a list of (lo, hi) 64-bit VU1 instructions into a 16-byte-aligned RET DMATag + VIF MPG chain."""
    n_insns = len(vu_insns)
    # 16-byte DMA header: RET(6) with qwc, addr=0, VIF NOP, VIF MPG(num=n_insns, imm=0)
    # Total bytes after the 16-byte DMATag+first-2-words header: n_insns * 8 padded to 16 bytes
    payload = b"".join(struct.pack("<II", lo, hi) for lo, hi in vu_insns)
    if len(payload) % 16:
        payload += b"\x00" * (16 - (len(payload) % 16))
    qwc = len(payload) // 16
    num = 0 if n_insns == 256 else n_insns
    hdr = struct.pack("<4I", 0x60000000 | qwc, 0, 0, 0x4A000000 | (num << 16) | 0)
    return hdr + payload


class RegisterVu1Test(unittest.TestCase):
    def test_extracts_entry0_and_post_ebit_subroutine_with_exact_key(self):
        # Routine 0 at 0x0000: NOP with E-bit, NOP delay slot
        # Routine 1 at 0x0010: IADDIU vi1, vi0, 5 + NOP upper, then E-bit + delay slot
        vu_insns = [
            (0x8000033C, 0x400002FF),  # pc 0x0000: E-bit
            (0x8000033C, 0x000002FF),  # pc 0x0008: delay slot
            (0x10010005, 0x000002FF),  # pc 0x0010: sub-entry after E-bit + delay slot
            (0x8000033C, 0x400002FF),  # pc 0x0018: E-bit
            (0x8000033C, 0x000002FF),  # pc 0x0020: delay slot
        ]
        chain = make_mpg_chain(vu_insns)
        # Pad before and after to simulate an ELF body
        elf_blob = b"\x00" * 0x100 + chain + b"\x00" * 0x40

        with tempfile.TemporaryDirectory(prefix="vu1-test-") as work:
            elf_path = Path(work) / "SLES_537.68"
            out_dir = Path(work) / "vu1"
            elf_path.write_bytes(elf_blob)

            r1 = subprocess.run([sys.executable, "-I", str(SCRIPT), str(elf_path), str(out_dir)],
                                capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0, r1.stderr)
            bins = sorted(out_dir.glob("*.bin"))
            self.assertEqual(len(bins), 2)
            entries = sorted(p.stem.split("_")[1] for p in bins)
            self.assertEqual(entries, ["0000", "0010"])
            for p in bins:
                data = p.read_bytes()
                self.assertEqual(len(data), 16384)
                key_hex, pc_hex = p.stem.split("_")
                pc = int(pc_hex, 16)
                expected_key = MOD.program_key(data, MOD.reachable(data, pc), pc)
                self.assertEqual(int(key_hex, 16), expected_key)

            # Second run is idempotent (0 written, 2 already present)
            r2 = subprocess.run([sys.executable, "-I", str(SCRIPT), str(elf_path), str(out_dir)],
                                capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("0 written, 2 already present", r2.stdout)

    def test_unknown_elf_without_mpg_exits_zero_best_effort(self):
        with tempfile.TemporaryDirectory(prefix="vu1-empty-") as work:
            elf_path = Path(work) / "UNKNOWN.ELF"
            out_dir = Path(work) / "vu1"
            elf_path.write_bytes(b"\x7fELF" + b"\x00" * 512)
            r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(elf_path), str(out_dir)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("no VIF MPG microprogram chains found", r.stdout)
            self.assertFalse(out_dir.exists())


if __name__ == "__main__":
    unittest.main()
