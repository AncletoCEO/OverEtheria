"""Unit tests for scripts/upscale-textures.py with synthetic fixtures (no game content, no tools)."""
import importlib.util
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "upscale-textures.py"
SPEC = importlib.util.spec_from_file_location("upscale_textures", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MOD)


def write_texture(folder: pathlib.Path, name: str, data: bytes = b"fake-png") -> pathlib.Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    return path


class TestUpscaleTextures(unittest.TestCase):
    def test_discover_textures_and_only(self):
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "dump"
            write_texture(src, "0123456789abcdef_512x512.png")
            write_texture(src, "deadbeef00000000_256x256.png")
            write_texture(src, "not-a-hash_512x512.png")
            items = MOD.discover_textures(src)
            self.assertEqual(len(items), 2)
            self.assertEqual(items[0]["hash"], "0123456789abcdef")
            self.assertEqual(items[0]["width"], 512)
            only = MOD.discover_textures(src, ["deadbeef"])
            self.assertEqual(len(only), 1)
            self.assertEqual(only[0]["hash"], "deadbeef00000000")

    def test_target_size_fits_1080p_cap(self):
        self.assertEqual(MOD.target_size(512, 384, 4, 1440, 1080), (1440, 1080))
        self.assertEqual(MOD.target_size(512, 448, 4, 1440, 1080), (1234, 1080))
        self.assertEqual(MOD.target_size(256, 256, 2, 1440, 1080), (512, 512))
        self.assertEqual(MOD.output_name({"hash": "0123456789abcdef"}, 1440, 1080),
                         "0123456789abcdef_1440x1080.png")

    def test_resume_skips_completed_matching_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            src_dir, out = root / "dump", root / "hd"
            src = write_texture(src_dir, "0123456789abcdef_512x384.png", b"source")
            dst = out / "0123456789abcdef_1440x1080.png"
            dst.parent.mkdir(parents=True)
            dst.write_bytes(b"hd")
            items = MOD.discover_textures(src_dir)
            manifest = {
                "schema": 1,
                "files": {
                    "0123456789abcdef_512x384.png": {
                        "status": "done",
                        "factor": 4,
                        "sha256_head": MOD.partial_sha256(src),
                        "out_name": "0123456789abcdef_1440x1080.png",
                    }
                },
            }
            jobs = MOD.plan_jobs(items, out, manifest, 4, 1440, 1080, resume=True)
            self.assertTrue(jobs[0]["skip"])
            jobs2 = MOD.plan_jobs(items, out, manifest, 2, 1440, 1080, resume=True)
            self.assertFalse(jobs2[0]["skip"])

    def test_refuses_writing_inside_repo(self):
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "dump"
            write_texture(src, "0123456789abcdef_512x512.png")
            rc = MOD.main(["--input", str(src), "--out", str(MOD.REPO_ROOT / "hd-textures-should-fail")])
            self.assertEqual(rc, 2)

    def test_dry_run_succeeds_without_tools(self):
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "dump"
            write_texture(src, "0123456789abcdef_512x512.png")
            rc = MOD.main(["--input", str(src), "--out", str(pathlib.Path(td) / "hd"), "--dry-run"])
            self.assertEqual(rc, 0)

    def test_detect_span_models_and_choose_engine(self):
        with tempfile.TemporaryDirectory() as td:
            span_dir = pathlib.Path(td) / "span"
            models = span_dir / "custom_models"
            models.mkdir(parents=True)
            (models / "2x_AniSD_G6i1_SPAN_215K.param").write_text("p")
            (models / "2x_AniSD_G6i1_SPAN_215K.bin").write_text("b")
            (span_dir / "span-ncnn-vulkan.exe").write_text("exe")
            span_exe = str(span_dir / "span-ncnn-vulkan.exe")
            found = MOD.find_span_models(span_exe, span_dir, "2x_AniSD_G6i1_SPAN_215K")
            self.assertEqual(found, models)
            self.assertEqual(MOD.choose_engine("auto", span_exe, found, "ffmpeg"), "span")
            self.assertEqual(MOD.choose_engine("auto", span_exe, found, None, needs_resize=False), "span")
            self.assertIsNone(MOD.choose_engine("auto", span_exe, found, None, needs_resize=True))
            self.assertEqual(MOD.choose_engine("auto", None, None, "ffmpeg"), "ffmpeg")
            self.assertIsNone(MOD.choose_engine("span", None, None, "ffmpeg"))
            self.assertIsNone(MOD.choose_engine("auto", None, None, None))

    def _run_span_fixture(self, td: pathlib.Path, factor: int):
        src = td / "src.png"
        src.write_bytes(b"fake-png")
        out_w, out_h = MOD.target_size(512, 448, factor, 1440, 1080)
        dst = td / "out" / f"0123456789abcdef_{out_w}x{out_h}.png"
        item = {"hash": "0123456789abcdef", "width": 512, "height": 448, "src": src, "name": src.name}
        calls = []

        def fake_run(cmd):
            calls.append(cmd)
            out_path = cmd[cmd.index("-o") + 1] if "-o" in cmd else cmd[-1]
            pathlib.Path(out_path).write_bytes(b"scaled")

        original = MOD.run_checked
        MOD.run_checked = fake_run
        try:
            used, detail = MOD.process_texture(
                item, dst, out_w, out_h, factor, "span", "span-exe", pathlib.Path("models"),
                "2x_AniSD_G6i1_SPAN_215K", "ffmpeg-exe",
            )
        finally:
            MOD.run_checked = original
        return used, detail, calls, dst

    def test_span_two_passes_for_factor4_then_ffmpeg_cap(self):
        with tempfile.TemporaryDirectory() as td:
            used, detail, calls, dst = self._run_span_fixture(pathlib.Path(td), 4)
            self.assertEqual(used, "span")
            self.assertIn("ffmpeg-exe", calls[-1][0])
            self.assertIn("scale=1234:1080:flags=lanczos+accurate_rnd", " ".join(calls[-1]))
            self.assertIn("-pix_fmt rgba", " ".join(calls[-1]))
            span_calls = [c for c in calls if c[0] == "span-exe"]
            self.assertEqual(len(span_calls), 2)  # 2x then 2x = 4x
            self.assertTrue(all("-s" in c and "2" in c for c in span_calls))
            self.assertTrue(dst.is_file())

    def test_span_one_pass_for_factor2_and_ffmpeg_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            used, _, calls, dst = self._run_span_fixture(pathlib.Path(td), 2)
            self.assertEqual(used, "span")
            self.assertEqual(len([c for c in calls if c[0] == "span-exe"]), 1)
            self.assertEqual(len(calls), 1)  # 1024x896 fits the cap: no downscale pass
            self.assertTrue(dst.is_file())
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "src.png"
            src.write_bytes(b"fake-png")
            dst = pathlib.Path(td) / "out.png"
            item = {"hash": "0123456789abcdef", "width": 512, "height": 384, "src": src, "name": src.name}
            calls = []

            def fake_run(cmd):
                calls.append(cmd)
                pathlib.Path(cmd[-1]).write_bytes(b"scaled")

            original = MOD.run_checked
            MOD.run_checked = fake_run
            try:
                used, _, = MOD.process_texture(
                    item, dst, 1024, 768, 2, "ffmpeg", None, None, "model", "ffmpeg-exe")
            finally:
                MOD.run_checked = original
            self.assertEqual(used, "ffmpeg")
            self.assertIn("scale=1024:768:flags=lanczos+accurate_rnd", " ".join(calls[0]))
            self.assertIn("-pix_fmt rgba", " ".join(calls[0]))
            self.assertTrue(dst.is_file())
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "src.png"
            src.write_bytes(b"fake-png")
            dst = pathlib.Path(td) / "out.png"
            item = {"hash": "0123456789abcdef", "width": 512, "height": 448, "src": src, "name": src.name}
            calls = []

            def fake_run(cmd):
                calls.append(cmd)
                pathlib.Path(cmd[cmd.index("-o") + 1]).write_bytes(b"scaled")

            original = MOD.run_checked
            MOD.run_checked = fake_run
            try:
                used, _ = MOD.process_texture(
                    item, dst, 1024, 896, 2, "span", "span-exe", pathlib.Path("models"),
                    "2x_AniSD_G6i1_SPAN_215K", None,
                )
            finally:
                MOD.run_checked = original
            self.assertEqual(used, "span")
            self.assertEqual(len(calls), 1)
            self.assertTrue(dst.is_file())


if __name__ == "__main__":
    unittest.main()
