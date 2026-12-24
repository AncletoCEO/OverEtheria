#!/usr/bin/env python3
"""Tests for scripts/extract-disc.py with a synthetic ISO 9660 image (no game content).

  python -m unittest discover -s tests/python -v
"""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "extract-disc.py"
SECTOR = 2048

SYSTEM_CNF = b"BOOT2 = cdrom0:\\SLES_537.68;1\r\nVER = 1.00\r\nVMODE = PAL\r\n"
OL_BIN = bytes((i * 13 + 7) & 0xFF for i in range(3000))
INNER = bytes((i * 29 + 3) & 0xFF for i in range(2500))


def record(name, lba, size, flags=0):
    name_bytes = name.encode("ascii") if isinstance(name, str) else name
    length = 33 + len(name_bytes)
    if length % 2:
        length += 1
    rec = bytearray(length)
    rec[0] = length
    struct.pack_into("<I", rec, 2, lba)
    struct.pack_into(">I", rec, 6, lba)
    struct.pack_into("<I", rec, 10, size)
    struct.pack_into(">I", rec, 14, size)
    rec[18:25] = bytes([126, 1, 1, 0, 0, 0, 0])
    rec[25] = flags
    struct.pack_into("<H", rec, 28, 1)
    struct.pack_into(">H", rec, 30, 1)
    rec[32] = len(name_bytes)
    rec[33:33 + len(name_bytes)] = name_bytes
    return bytes(rec)


def make_iso():
    # Layout: 16 PVD, 17 SYSTEM.CNF, 18-19 OL.BIN, 20 root dir, 21 SUB dir,
    # 22-23 SUB/INNER.TXT.
    sub_records = (record(b"\x00", 21, 0, 2) + record(b"\x01", 20, 0, 2)
                   + record("INNER.TXT;1", 22, len(INNER), 0))
    root_records = (record(b"\x00", 20, 0, 2) + record(b"\x01", 20, 0, 2)
                    + record("SYSTEM.CNF;1", 17, len(SYSTEM_CNF), 0)
                    + record("OL.BIN;1", 18, len(OL_BIN), 0)
                    + record("SUB", 21, len(sub_records), 2))
    total_sectors = 24
    iso = bytearray(total_sectors * SECTOR)
    pvd = bytearray(SECTOR)
    pvd[0] = 1
    pvd[1:6] = b"CD001"
    pvd[6] = 1
    struct.pack_into("<I", pvd, 80, total_sectors)        # volume space size (LE)
    root = record(b"\x00", 20, len(root_records), 2)
    pvd[156:156 + len(root)] = root

    def put(lba, data):
        iso[lba * SECTOR:lba * SECTOR + len(data)] = data

    put(16, pvd)
    put(17, SYSTEM_CNF)
    put(18, OL_BIN)
    put(20, root_records)
    put(21, sub_records)
    put(22, INNER)
    return bytes(iso)


def run(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], capture_output=True, text=True)


class ExtractDiscTest(unittest.TestCase):
    def test_extracts_files_serial_and_marker(self):
        iso = make_iso()
        with tempfile.TemporaryDirectory(prefix="iso-") as work:
            iso_path = Path(work) / "test.iso"
            dest = Path(work) / "disc"
            iso_path.write_bytes(iso)
            done = subprocess.run([sys.executable, "-I", str(SCRIPT), str(iso_path), str(dest), "--progress-base", "70", "--progress-end", "99"],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("[extract]", done.stdout)
            self.assertEqual((dest / "SYSTEM.CNF").read_bytes(), SYSTEM_CNF)
            self.assertEqual((dest / "OL.BIN").read_bytes(), OL_BIN)
            self.assertEqual((dest / "SUB" / "INNER.TXT").read_bytes(), INNER)
            marker = (dest / ".extracted").read_text(encoding="utf-8")
            self.assertIn("serial=SLES_537.68", marker)
            self.assertIn("bytes=%d" % (len(SYSTEM_CNF) + len(OL_BIN) + len(INNER)), marker)
            self.assertIn("files=3", marker)
            self.assertIn("[progress] 99", done.stdout)

    def test_skips_existing_and_force_rewrites(self):
        iso = make_iso()
        with tempfile.TemporaryDirectory(prefix="iso-") as work:
            iso_path = Path(work) / "test.iso"
            dest = Path(work) / "disc"
            iso_path.write_bytes(iso)
            self.assertEqual(run(iso_path, dest).returncode, 0)
            target = dest / "OL.BIN"
            target.write_bytes(b"stale")
            second = run(iso_path, dest)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertIn("1 files, 2 already present", second.stdout)
            self.assertEqual(target.read_bytes(), OL_BIN, second.stdout)
            target.write_bytes(OL_BIN)
            (dest / "SUB" / "INNER.TXT").write_bytes(b"x")
            third = run(iso_path, dest)
            self.assertIn("1 files, 2 already present", third.stdout)
            forced = run(iso_path, dest, "--force")
            self.assertEqual(forced.returncode, 0, forced.stderr)
            self.assertIn("3 files, 0 already present", forced.stdout)

    def test_pick_extracts_one_file(self):
        iso = make_iso()
        with tempfile.TemporaryDirectory(prefix="iso-") as work:
            iso_path = Path(work) / "test.iso"
            out = Path(work) / "OL.BIN"
            iso_path.write_bytes(iso)
            done = run(iso_path, out, "--pick", "ol.bin")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(out.read_bytes(), OL_BIN)
            missing = run(iso_path, Path(work) / "missing.bin", "--pick", "NOPE.BIN")
            self.assertNotEqual(missing.returncode, 0)

    def test_rejects_non_iso(self):
        with tempfile.TemporaryDirectory(prefix="iso-") as work:
            bad = Path(work) / "bad.iso"
            bad.write_bytes(b"\x00" * (17 * SECTOR))
            done = run(bad, Path(work) / "out")
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("not an ISO 9660", done.stderr)


if __name__ == "__main__":
    unittest.main()
