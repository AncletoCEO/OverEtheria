#!/usr/bin/env python3
"""Tests for scripts/mc-import-psu.py (no game content: synthetic .psu fixtures in memory).

Run:
  python -m unittest discover -s tests/python -v
  # or: python tests/python/test_mc_import_psu.py

When ps2-native-recomp's scripts/mcformat.py is present (tools clone, MCFORMAT env or
tools/ps2-native-recomp/scripts/mcformat.py), the generated card is also verified with
its `check` command (ECC of every page + file system chains).
"""
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import importlib.util

_spec = importlib.util.spec_from_file_location("mc_import_psu", ROOT / "scripts" / "mc-import-psu.py")
mc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mc)


def make_psu(name="BESLES-TEST00SAVE", files=(("icon.sys", 700), ("data.bin", 2100))):
    """Builds a synthetic .psu: header, '.', '..' and the files, padded to 1024 with 0xFF."""
    when = time.strptime("2026-01-02 03:04:05", "%Y-%m-%d %H:%M:%S")
    created = mc.tod(when)

    def entry(mode, length, n, data):
        block = mc.dirent(mode, length, 0, 0, created, n)
        if n in ("." , ".."):
            return block
        clusters = (length + mc.CLUSTER_SIZE - 1) // mc.CLUSTER_SIZE
        padded = data + b"\xFF" * (clusters * mc.CLUSTER_SIZE - len(data))
        return block + padded

    out = bytearray()
    header = mc.dirent(mc.MODE_DOT, 2 + len(files), 0, 0, created, name)
    out += header
    out += entry(mc.MODE_DOT, 0, ".", b"")
    out += entry(mc.MODE_DOTDOT, 0, "..", b"")
    for n, (filename, length) in enumerate(files):
        payload = bytes((n * 17 + i) & 0xFF for i in range(length))
        out += entry(0x8497, length, filename, payload)
    return bytes(out)


def mcformat_path():
    candidate = os.environ.get("MCFORMAT")
    if candidate and Path(candidate).exists():
        return Path(candidate)
    default = ROOT / "tools" / "ps2-native-recomp" / "scripts" / "mcformat.py"
    return default if default.exists() else None


class ImportPsuTest(unittest.TestCase):
    def test_import_builds_card_passing_mcformat_check(self):
        card, summary = mc.import_psu(make_psu())
        self.assertEqual(len(card), mc.CARD_BYTES)
        self.assertEqual(summary["name"], "BESLES-TEST00SAVE")
        self.assertEqual(summary["files"], 2)
        self.assertEqual(summary["entries"], 4)
        self.assertEqual(summary["date"], "2026-01-02 03:04:05")
        checker = mcformat_path()
        if checker is None:
            self.skipTest("mcformat.py not available (tools clone missing; set MCFORMAT)")
        with tempfile.TemporaryDirectory(prefix="psu-test-") as work:
            path = Path(work) / "card.ps2"
            path.write_bytes(card)
            done = subprocess.run([sys.executable, str(checker), "check", str(path)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("RESULT: fine", done.stdout)
            self.assertIn("2 files", done.stdout)
            self.assertIn("BESLES-TEST00SAVE", done.stdout)

    def test_deterministic_with_date(self):
        when = time.strptime("2026-12-24 00:00:00", "%Y-%m-%d %H:%M:%S")
        first, _ = mc.import_psu(make_psu(), when=when)
        second, _ = mc.import_psu(make_psu(), when=when)
        self.assertEqual(first, second)

    def test_large_file_and_zero_length(self):
        files = (("a.bin", 1024), ("b.bin", 1025), ("empty.dat", 1), ("last.bin", 5000))
        card, summary = mc.import_psu(make_psu(files=files))
        self.assertEqual(summary["files"], 4)
        self.assertEqual(len(card), mc.CARD_BYTES)
        checker = mcformat_path()
        if checker is None:
            self.skipTest("mcformat.py not available")
        with tempfile.TemporaryDirectory(prefix="psu-test-") as work:
            path = Path(work) / "card.ps2"
            path.write_bytes(card)
            done = subprocess.run([sys.executable, str(checker), "check", str(path)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn("RESULT: fine", done.stdout)

    def test_bad_archives_rejected(self):
        with self.assertRaises(mc.SaveError):
            mc.parse_psu(b"not a save")
        good = make_psu()
        with self.assertRaises(mc.SaveError):
            mc.parse_psu(good[:4096])  # truncated in the middle of the file data
        bad = bytearray(good)
        struct.pack_into("<L", bad, 4, 99)  # header entry count mismatch
        with self.assertRaises(mc.SaveError):
            mc.parse_psu(bytes(bad))

    def test_cli_refuses_overwrite_without_force(self):
        with tempfile.TemporaryDirectory(prefix="psu-cli-") as work:
            psu = Path(work) / "save.psu"
            card = Path(work) / "card.ps2"
            psu.write_bytes(make_psu())
            self.assertEqual(mc.main([str(psu), str(card)]), 0)
            self.assertEqual(mc.main([str(psu), str(card)]), 2)  # exists: refused
            self.assertEqual(mc.main([str(psu), str(card), "--force"]), 0)
            self.assertEqual(mc.main(["--list", str(psu)]), 0)

    def test_list_does_not_write(self):
        parser = mc.main
        with tempfile.TemporaryDirectory(prefix="psu-list-") as work:
            psu = Path(work) / "save.psu"
            card = Path(work) / "card.ps2"
            psu.write_bytes(make_psu())
            self.assertEqual(parser(["--list", str(psu)]), 0)
            self.assertFalse(card.exists())


if __name__ == "__main__":
    unittest.main()
