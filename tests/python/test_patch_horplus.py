#!/usr/bin/env python3
"""Synthetic test for scripts/patch-horplus.py (no game content)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "patch-horplus.py"

SAMPLE = """\
L_005161B0:
    c.r[2].sd[0] = static_cast<std::int32_t>(0x3FAA0000u);
    set32(c.r[5], c.r[29].w[0] + 88u);
    c.r[2].d[0] = c.r[2].d[0] | 43691ull;
    c.f[1] = c.r[2].w[0];
    st32((c.r[29].w[0] + 88u), c.f[0]);
    c.f[0] = fp::ee::div(c.fcr31, c.f[0], c.f[1]);
    st32((c.r[29].w[0] + 92u), c.f[0]);
other line
"""


class HorplusTest(unittest.TestCase):
    def test_patches_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = Path(tmp) / "generated"
            gen.mkdir()
            unit = gen / "unit_0015.cpp"
            unit.write_text(SAMPLE, encoding="utf-8")
            run = subprocess.run([sys.executable, "-I", str(SCRIPT), str(gen)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("1 site", run.stdout)
            text = unit.read_text(encoding="utf-8")
            self.assertEqual(text.count("widescreen_horplus()"), 1)
            self.assertIn("c.f[2] = fp::ee::mul(c.fcr31, c.f[0], c.f[1])", text)
            self.assertIn("st32((c.r[29].w[0] + 92u), c.f[0]);", text)
            again = subprocess.run([sys.executable, "-I", str(SCRIPT), str(gen)], capture_output=True, text=True)
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertIn("0 site", again.stdout)
            self.assertEqual(unit.read_text(encoding="utf-8"), text)

    def test_no_site_leaves_file_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = Path(tmp) / "generated"
            gen.mkdir()
            unit = gen / "unit_0000.cpp"
            unit.write_text("nothing to patch\n", encoding="utf-8")
            run = subprocess.run([sys.executable, "-I", str(SCRIPT), str(gen)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(unit.read_text(encoding="utf-8"), "nothing to patch\n")


if __name__ == "__main__":
    unittest.main()
