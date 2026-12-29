"""Unit tests for scripts/upscale-fmv.py using synthetic fixtures (no game content, no ffmpeg)."""
import importlib.util
import json
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "upscale-fmv.py"
SPEC = importlib.util.spec_from_file_location("upscale_fmv", SCRIPT)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MOD)


def make_mpeg2_seq_header(width: int, height: int, ar_code: int = 2, fr_code: int = 4) -> bytes:
    b4 = (width >> 4) & 0xFF
    b5 = ((width & 0x0F) << 4) | ((height >> 8) & 0x0F)
    b6 = height & 0xFF
    b7 = ((ar_code & 0x0F) << 4) | (fr_code & 0x0F)
    return b"\x00\x00\x01\xb3" + bytes([b4, b5, b6, b7, 0, 0, 0, 0])


class TestUpscaleFmv(unittest.TestCase):
    def test_parse_mpeg2_header(self):
        blob = b"\xff" * 32 + make_mpeg2_seq_header(512, 448, ar_code=2, fr_code=4) + b"\x00" * 16
        hdr = MOD.parse_mpeg2_header(blob)
        self.assertIsNotNone(hdr)
        self.assertEqual(hdr["width"], 512)
        self.assertEqual(hdr["height"], 448)
        self.assertEqual(hdr["aspect_code"], 2)
        self.assertAlmostEqual(hdr["fps"], 29.97, places=2)

    def test_parse_mpeg2_header_missing(self):
        self.assertIsNone(MOD.parse_mpeg2_header(b"\x00" * 64))

    def test_discover_and_only_filter(self):
        with tempfile.TemporaryDirectory() as td:
            disc = pathlib.Path(td) / "disc"
            (disc / "MOVIE" / "03").mkdir(parents=True)
            (disc / "MOVIE" / "01").mkdir(parents=True)
            (disc / "MOVIE" / "03" / "TITLE.PSS").write_bytes(make_mpeg2_seq_header(512, 448))
            (disc / "MOVIE" / "01" / "M02_E1.PSS").write_bytes(make_mpeg2_seq_header(512, 320))
            (disc / "MOVIE" / "01" / "README.TXT").write_text("ignore")
            all_files = MOD.discover_pss_files(disc)
            self.assertEqual(len(all_files), 2)
            only = MOD.discover_pss_files(disc, ["TITLE.PSS"])
            self.assertEqual(len(only), 1)
            self.assertEqual(only[0].name, "TITLE.PSS")

    def test_choose_encoder_fallback(self):
        self.assertEqual(MOD.choose_encoder("auto", {"ffmpeg": None, "realesrgan": None})[0], None)
        self.assertEqual(MOD.choose_encoder("auto", {"ffmpeg": "/bin/ffmpeg", "realesrgan": None})[0], "ffmpeg")
        self.assertEqual(
            MOD.choose_encoder("auto", {"ffmpeg": "/bin/ffmpeg", "realesrgan": "/bin/esrgan"})[0],
            "realesrgan",
        )
        self.assertEqual(MOD.choose_encoder("realesrgan", {"ffmpeg": "/bin/ffmpeg", "realesrgan": None})[0], None)

    def test_resume_skips_completed_matching_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            disc = root / "disc"
            out = root / "hd"
            (disc / "MOVIE" / "03").mkdir(parents=True)
            src = disc / "MOVIE" / "03" / "TITLE.PSS"
            src.write_bytes(make_mpeg2_seq_header(512, 448) + b"abcd")
            dst = out / "MOVIE" / "03" / "TITLE.mp4"
            dst.parent.mkdir(parents=True)
            dst.write_bytes(b"fake-hd-mp4")
            manifest = {
                "schema": 1,
                "files": {
                    "MOVIE/03/TITLE.PSS": {
                        "status": "done",
                        "scale": 2,
                        "sha256_head": MOD.partial_sha256(src),
                    }
                },
            }
            jobs = MOD.plan_jobs(disc, out, [src], manifest, scale=2, resume=True)
            self.assertTrue(jobs[0]["skip"])
            jobs_scale3 = MOD.plan_jobs(disc, out, [src], manifest, scale=3, resume=True)
            self.assertFalse(jobs_scale3[0]["skip"])

    def test_refuses_writing_inside_repo(self):
        with tempfile.TemporaryDirectory() as td:
            disc = pathlib.Path(td) / "disc"
            (disc / "MOVIE" / "00").mkdir(parents=True)
            (disc / "MOVIE" / "00" / "A.PSS").write_bytes(make_mpeg2_seq_header(512, 448))
            rc = MOD.main(["--disc", str(disc), "--out", str(MOD.REPO_ROOT / "hd-tmp-should-fail")])
            self.assertEqual(rc, 2)

    def test_dry_run_succeeds_without_ffmpeg(self):
        with tempfile.TemporaryDirectory() as td:
            disc = pathlib.Path(td) / "disc"
            (disc / "MOVIE" / "03").mkdir(parents=True)
            (disc / "MOVIE" / "03" / "TITLE.PSS").write_bytes(make_mpeg2_seq_header(512, 448))
            rc = MOD.main(["--disc", str(disc), "--out", str(pathlib.Path(td) / "hd"), "--dry-run"])
            self.assertEqual(rc, 0)

    def test_build_ffmpeg_cmd_video_only_even_dims(self):
        cmd = MOD.build_ffmpeg_cmd("ffmpeg", pathlib.Path("a.pss"), pathlib.Path("b.mp4"), 2, 512, 448)
        self.assertIn("-an", cmd)
        self.assertIn("scale=1024:896:flags=lanczos+accurate_rnd", " ".join(cmd))
        cmd_qsv = MOD.build_ffmpeg_cmd(
            "ffmpeg", pathlib.Path("a.pss"), pathlib.Path("b.mp4"), 2, 512, 448, hw="qsv", filter_preset="anime"
        )
        self.assertIn("h264_qsv", cmd_qsv)
        self.assertIn("cas=0.35", " ".join(cmd_qsv))
        self.assertIn("format=nv12", " ".join(cmd_qsv))


if __name__ == "__main__":
    unittest.main()
