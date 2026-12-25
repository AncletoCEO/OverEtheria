#!/usr/bin/env python3
"""Tests for scripts/check-iso-md5.py and its hook in the prepare pipeline."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-iso-md5.py"


def load():
    spec = importlib.util.spec_from_file_location("check_iso_md5", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *map(str, args)], capture_output=True, text=True)


class CheckIsoMd5Test(unittest.TestCase):
    def test_known_discs_are_registered(self):
        mod = load()
        self.assertEqual(mod.classify("b9c5115b77b7f05fbf14a67df8d3f99d"), "Sword of Etheria (Europe) PAL")
        self.assertEqual(mod.classify("fdb3934e53d775eaacfcd7e0bff3629c"), "Oz (Japan) JP")
        self.assertEqual(mod.classify("8bc55963222fcddc01734ba00ce9fee1"), "The Sword of Etheria (E) UNDUB v1.0")
        self.assertIsNone(mod.classify("0" * 32))

    def test_list_outputs_hashes(self):
        done = run("--list", "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        data = json.loads(done.stdout)
        self.assertEqual(len(data), 3)
        self.assertIn("b9c5115b77b7f05fbf14a67df8d3f99d", [x["md5"] for x in data])

    def test_unknown_file_fails_with_digest(self):
        with tempfile.TemporaryDirectory(prefix="iso-") as work:
            path = Path(work) / "unknown.iso"
            path.write_bytes(b"not a game iso")
            done = run(path)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn("unsupported ISO MD5", done.stderr)

    def test_missing_file_fails(self):
        done = run(Path(tempfile.gettempdir()) / "missing-overetheria.iso")
        self.assertNotEqual(done.returncode, 0)

    def test_prepare_scripts_validate_md5_before_building(self):
        ps1 = (ROOT / "scripts" / "prepare-game.ps1").read_text(encoding="utf-8")
        sh = (ROOT / "scripts" / "prepare-game.sh").read_text(encoding="utf-8")
        self.assertIn("check-iso-md5.py", ps1)
        self.assertIn("check-iso-md5.py", sh)
        self.assertLess(ps1.index("check-iso-md5.py"), ps1.index("EmitProgress 2"))
        self.assertLess(sh.index("check-iso-md5.py"), sh.index("progress 2"))

    def test_release_pipeline_runs_md5_check(self):
        yml = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("check-iso-md5.py", yml)


if __name__ == "__main__":
    unittest.main()
