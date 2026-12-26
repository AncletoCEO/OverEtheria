#!/usr/bin/env python3
"""Tests for the neutral AOT overlay packager."""
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def run(script, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)


def mwo3(base, text, data_size, name="mission01.bin", static_init=0, static_init_end=0):
    header = bytearray(0x40)
    header[0:4] = b"MWo3"
    struct.pack_into("<5I", header, 4, 1, base, text, data_size, 0)
    struct.pack_into("<I", header, 0x18, static_init)
    struct.pack_into("<I", header, 0x1C, static_init_end)
    header[0x20:0x40] = name.encode("ascii").ljust(0x20, b"\x00")
    body = bytes((i * 5 + 1) & 0xFF for i in range(text + data_size))
    return bytes(header) + body


class PrepareAotTest(unittest.TestCase):
    def test_extract_and_check_overlay(self):
        with tempfile.TemporaryDirectory(prefix="aot-") as work:
            work = Path(work)
            ol = work / "OL.BIN"
            ol.write_bytes(b"\x00" * 0x100 + mwo3(0x154000, 0x40, 0x40))
            overlays = work / "overlays"
            entries = work / "entries.txt"
            base = work / "base-entries.txt"
            done = run("prepare-aot.py", "--ol", ol, "--out", overlays, "--entries-out", entries, "--base-entries", base)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(len(list(overlays.glob("*.bin"))), 1)
            lines = entries.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 16)
            done = run("prepare-aot.py", "--check", "--ol", ol, "--out", overlays, "--entries-out", entries)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("1 modules", done.stdout)

    def test_check_names_missing_module(self):
        with tempfile.TemporaryDirectory(prefix="aot-") as work:
            work = Path(work)
            ol = work / "OL.BIN"
            ol.write_bytes(b"\x00" * 0x100 + mwo3(0x154000, 0x40, 0x40))
            done = run("prepare-aot.py", "--check", "--ol", ol, "--out", work / "missing", "--entries-out", work / "no.txt")
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("mission01.bin: missing image", done.stderr)


if __name__ == "__main__":
    unittest.main()
