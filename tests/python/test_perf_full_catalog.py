#!/usr/bin/env python3
"""CI-safe unit tests for full-game perf catalog, state builder validation, and perf-bench parsers."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG_PATH = ROOT / "scripts" / "perf-scenes-full.json"

spec_pb = importlib.util.spec_from_file_location("perf_bench", ROOT / "scripts" / "perf-bench.py")
PB = importlib.util.module_from_spec(spec_pb)
spec_pb.loader.exec_module(PB)

spec_bs = importlib.util.spec_from_file_location("build_states", ROOT / "scripts" / "build-perf-states.py")
BS = importlib.util.module_from_spec(spec_bs)
spec_bs.loader.exec_module(BS)

VALID_CATEGORIES = {"story", "chapter", "boss", "extra", "bonus-mode", "menu", "fmv", "titlecard"}


class PerfFullCatalogTest(unittest.TestCase):
    def test_catalog_schema_paths_and_stability(self):
        raw_text = CATALOG_PATH.read_text(encoding="utf-8")
        self.assertNotIn("C:", raw_text)
        self.assertNotIn("/home/", raw_text)
        data = json.loads(raw_text)
        self.assertTrue(data["memcard"].startswith("work/"))

        scenes = data["scenes"]
        self.assertGreaterEqual(len(scenes), 30)
        ids = [s["id"] for s in scenes]
        self.assertEqual(len(ids), len(set(ids)), "scene IDs must be unique")

        # All 24 stage-select entries + bonus modes + core scenes present
        for req in ("menu", "movie", "titlecard", "prologue", "ch01", "ch19a", "ch19b", "ch19c",
                    "ch20", "extra-soldados", "extra-cain", "aventura-secuaces", "aventura-dorothy", "gallery"):
            self.assertIn(req, ids)

        for s in scenes:
            self.assertIn(s["category"], VALID_CATEGORIES)
            self.assertTrue(s["state"].startswith("work/"), s["id"])
            self.assertGreater(s["frames"], 0, s["id"])
            # Stability rule: save_frame >= 45 frames after last nav press
            BS.validate_stability(s["id"], s.get("nav_presses"), int(s["save_frame"]))

    def test_log_summary_parser_extracts_all_metrics(self):
        sample_log = "\n".join([
            "[ee-live +1.2s] translated 00100000_DEADBEEF in 2.4 s",
            "[vu-live +3.0s] 24 new vector programs compiled in 1.8 s",
            "[hitch] hand-over of a picture took 45.2 ms: flush 1.0, waiting 2.0, submit 40.0, present 2.2",
            "[hitch] hand-over of a picture took 24.5 ms: flush 1.0, waiting 2.0, submit 20.0, present 1.5",
            "[gpu] 6400 submits, dispatches: upload 145240 snapshot 14300 decode 298509 raster 88000 display 5049",
            "[gpu] submit reasons: present=5049 flush=1200 cache_wrap=151 clut_full=0 hd_evict=0 wait_idle=0 download=0 other=0",
            "[audio] audio ran dry (buffer underrun)",
            "[audio] stretched 19.01 s of 85.05 s, slowest x5.00",
            "[vu1] interpret calls: 0",
            "[perf-summary] frames=5049 p50=19.8ms p95=24.1ms p99=42.0ms max=85.5ms hitches20=120 hitches33=12 mid_submits=151 vu_interp=0",
        ])
        s = PB.parse_log_summaries(sample_log)
        self.assertEqual(s["ee_live_count"], 1)
        self.assertAlmostEqual(s["ee_live_ms_total"], 2400.0)
        self.assertEqual(s["vu_live_count"], 1)
        self.assertAlmostEqual(s["vu_live_ms_total"], 1800.0)
        self.assertEqual(s["log_hitches_20ms"], 2)
        self.assertEqual(s["log_hitches_33ms"], 1)
        self.assertAlmostEqual(s["worst_hitch_ms"], 45.2)
        self.assertEqual(s["gs_submits"], 6400)
        self.assertEqual(s["gs_displays"], 5049)
        self.assertEqual(s["gs_extra_submits"], 1351)
        self.assertEqual(s["submit_reasons"]["cache_wrap"], 151)
        self.assertEqual(s["audio_ran_dry_count"], 1)
        self.assertAlmostEqual(s["audio_slowest_tempo"], 5.0)
        self.assertAlmostEqual(s["audio_stretched_sec"], 19.01)
        self.assertEqual(s["perf_summary"]["mid_submits"], 151)

    def test_classify_status_and_deep_top_selection(self):
        self.assertEqual(PB.classify_status(19.5, 22.0, 0, 0, 0, 1.0, 0), "green")
        self.assertEqual(PB.classify_status(24.0, 40.0, 2, 0, 0, 1.1, 0), "yellow")
        self.assertEqual(PB.classify_status(35.0, 50.0, 5, 0, 0, 1.0, 0), "red")
        self.assertEqual(PB.classify_status(18.0, 20.0, 0, 1, 0, 1.0, 0), "red")
        self.assertEqual(PB.classify_status(18.0, 20.0, 0, 0, 1, 1.0, 0), "red")
        self.assertEqual(PB.classify_status(18.0, 20.0, 0, 0, 0, 1.8, 0), "red")

        summaries = [
            {"scene": "menu", "status": "green", "median_p95_ms": 16.0, "worst_hitch_ms": 0.0},
            {"scene": "ch01", "status": "yellow", "median_p95_ms": 25.0, "worst_hitch_ms": 35.0},
            {"scene": "ch19c", "status": "red", "median_p95_ms": 42.0, "worst_hitch_ms": 90.0},
            {"scene": "ch20", "status": "red", "median_p95_ms": 38.0, "worst_hitch_ms": 60.0},
            {"scene": "extra-cain", "status": "yellow", "median_p95_ms": 29.0, "worst_hitch_ms": 40.0},
        ]
        top = PB.select_deep_top(summaries, 3)
        self.assertEqual(top, ["ch19c", "ch20", "extra-cain"])


if __name__ == "__main__":
    unittest.main()
