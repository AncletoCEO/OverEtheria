"""Unit tests for scripts/compare-fmv-upscalers.py using synthetic fixtures (no ffmpeg required)."""
import importlib.util
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "compare-fmv-upscalers.py"
SPEC = importlib.util.spec_from_file_location("compare_fmv_upscalers", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MOD)


class TestCompareFmvUpscalers(unittest.TestCase):
    def test_list_exits_zero(self):
        self.assertEqual(MOD.main(["--list"]), 0)

    def test_build_presets_512x320_and_shader(self):
        with tempfile.TemporaryDirectory() as td:
            shader = pathlib.Path(td) / "test.glsl"
            shader.write_text("// dummy shader\n", encoding="utf-8")
            presets = MOD.build_presets(512, 320, shader)
            self.assertIn("3_placebo_ewa_deband", presets)
            self.assertIn("w=1024:h=640", presets["3_placebo_ewa_deband"])
            self.assertIn("w=1536:h=960", presets["5_placebo_ewa_3x"])
            self.assertIn("6_custom_shader", presets)
            self.assertIn("custom_shader_path=", presets["6_custom_shader"])

    def test_probe_size_fallback_header(self):
        with tempfile.TemporaryDirectory() as td:
            pss = pathlib.Path(td) / "SAMPLE.PSS"
            w, h = 512, 320
            hdr = b"\x00\x00\x01\xb3" + bytes([(w >> 4) & 0xFF, ((w & 0xF) << 4) | ((h >> 8) & 0xF), h & 0xFF, 0x24])
            pss.write_bytes(b"\x00" * 16 + hdr)
            self.assertEqual(MOD.probe_size(None, "ffmpeg", pss), (512, 320))


if __name__ == "__main__":
    unittest.main()
