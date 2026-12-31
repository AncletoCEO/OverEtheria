#!/usr/bin/env python3
"""Tests for the pipeline scripts using synthetic fixtures (no game content).

Covers scripts/patch-elf-window.py, scripts/register-overlay.py and
scripts/make-overlay-entries.py via their CLI. Run:

  python -m unittest discover -s tests/python -v
"""
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def run(script, *args):
    return subprocess.run([sys.executable, "-I", str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True)


def elf32(program_headers):
    """Minimal ELF32 LE ET_EXEC with the given program headers (8 u32 tuples)."""
    phentsize = 32
    phoff = 52
    data = bytearray(phoff + phentsize * len(program_headers))
    data[0:4] = b"\x7fELF"
    data[4] = 1   # ELFCLASS32
    data[5] = 1   # ELFDATA2LSB
    data[6] = 1   # EV_CURRENT
    struct.pack_into("<H", data, 16, 2)            # e_type = ET_EXEC
    struct.pack_into("<H", data, 18, 8)            # e_machine (MIPS)
    struct.pack_into("<I", data, 20, 1)            # e_version
    struct.pack_into("<I", data, 24, 0x4C0000)     # e_entry
    struct.pack_into("<I", data, 28, phoff)        # e_phoff
    struct.pack_into("<H", data, 40, 52)           # e_ehsize
    struct.pack_into("<H", data, 42, phentsize)    # e_phentsize
    struct.pack_into("<H", data, 44, len(program_headers))
    for i, (p_type, p_vaddr, p_filesz, p_memsz, p_flags) in enumerate(program_headers):
        off = phoff + i * phentsize
        struct.pack_into("<8I", data, off, p_type, 0x100, p_vaddr, p_vaddr, p_filesz, p_memsz, p_flags, 0x10)
    return bytes(data)


def read_ph(data, index):
    off = 52 + index * 32
    return struct.unpack_from("<8I", data, off)


def mwo3(base, text, data_size, static_init=0, static_init_end=0, name="menu", magic=b"MWo3"):
    header = bytearray(0x40)
    header[0:4] = magic
    struct.pack_into("<5I", header, 4, 1, base, text, data_size, 0)
    struct.pack_into("<I", header, 0x18, static_init)
    struct.pack_into("<I", header, 0x1C, static_init_end)
    header[0x20:0x40] = name.encode("ascii").ljust(0x20, b"\x00")
    body = bytes((i * 7 + 3) & 0xFF for i in range(text + data_size))
    return bytes(header) + body


class PatchElfWindowTest(unittest.TestCase):
    def test_existing_pt_load_becomes_window(self):
        with tempfile.TemporaryDirectory(prefix="elf-") as work:
            path = Path(work) / "game.elf"
            path.write_bytes(elf32([(1, 0x100000, 0x1000, 0x2000, 5), (1, 0x200000, 0x500, 0x500, 6)]))
            done = run("patch-elf-window.py", path, "0x100000", "0xA1B40")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("patched PT_LOAD 0x100000", done.stdout)
            data = path.read_bytes()
            first = read_ph(data, 0)
            second = read_ph(data, 1)
            self.assertEqual((first[4], first[5]), (0, 0xA1B40))  # p_filesz, p_memsz
            self.assertEqual((second[4], second[5]), (0x500, 0x500))  # untouched

    def test_empty_executable_slot_is_reused(self):
        with tempfile.TemporaryDirectory(prefix="elf-") as work:
            path = Path(work) / "jp.elf"
            path.write_bytes(elf32([(1, 0x4C0000, 0x100, 0x100, 5), (1, 0, 0, 0, 1)]))
            done = run("patch-elf-window.py", path, "0x100000", "0xA1B40")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("added PT_LOAD 0x100000 in an empty entry", done.stdout)
            header = read_ph(path.read_bytes(), 1)
            self.assertEqual((header[0], header[2], header[3], header[4], header[5]),
                             (1, 0x100000, 0x100000, 0, 0xA1B40))

    def test_missing_entry_fails_and_keeps_file(self):
        with tempfile.TemporaryDirectory(prefix="elf-") as work:
            path = Path(work) / "game.elf"
            original = elf32([(1, 0x4C0000, 0x100, 0x100, 5)])
            path.write_bytes(original)
            done = run("patch-elf-window.py", path, "0x100000", "0xA1B40")
            self.assertNotEqual(done.returncode, 0)
            self.assertEqual(path.read_bytes(), original)

    def test_rejects_non_elf(self):
        with tempfile.TemporaryDirectory(prefix="elf-") as work:
            path = Path(work) / "not.elf"
            path.write_bytes(b"not an elf file at all")
            done = run("patch-elf-window.py", path, "0x100000", "0xA1B40")
            self.assertNotEqual(done.returncode, 0)


class OverlayScriptsTest(unittest.TestCase):
    def test_register_overlay_extracts_image_and_entries(self):
        base, text, dsize = 0x100000, 0x40, 0x100
        blob = mwo3(base, text, dsize, static_init=base + 0x100, static_init_end=base + 0x108, name="menu.bin")
        # static_init table points at two addresses in the data area
        table = struct.pack("<II", base + 0x120, base + 0x124)
        blob = blob[:0x100] + table + blob[0x108:]
        ol = b"\x00" * 64 + blob + b"\x00" * 32  # the module sits after padding
        with tempfile.TemporaryDirectory(prefix="ovl-") as work:
            ol_path = Path(work) / "OL.BIN"
            out_dir = Path(work) / "overlays"
            ol_path.write_bytes(ol)
            done = run("register-overlay.py", ol_path, "menu.bin", out_dir)
            self.assertEqual(done.returncode, 0, done.stderr)
            files = sorted(p.name for p in out_dir.glob("*.bin"))
            self.assertEqual(len(files), 3)  # full image + two static_init images
            image = next(p for p in out_dir.glob("*.bin") if p.stat().st_size == len(blob))
            self.assertEqual(image.read_bytes(), blob)
            lines = done.stdout.strip().splitlines()
            text_entries = [l for l in lines if l.startswith(image.stem + ":")]
            self.assertEqual(len(text_entries), text // 4)
            self.assertEqual(text_entries[0], image.stem + ":40")
            self.assertEqual(text_entries[-1], image.stem + ":%x" % (0x40 + text - 4))
            init_entries = [l for l in lines if l.endswith(":0") and image.stem not in l]
            self.assertEqual(len(init_entries), 2)
            for name in init_entries:
                self.assertTrue((out_dir / (name[:-2] + ".bin")).exists())
            self.assertIn("image", done.stderr)

    def test_register_overlay_missing_module_fails(self):
        blob = mwo3(0x100000, 0x20, 0x20, name="menu")
        with tempfile.TemporaryDirectory(prefix="ovl-") as work:
            ol_path = Path(work) / "OL.BIN"
            ol_path.write_bytes(blob)
            done = run("register-overlay.py", ol_path, "mission01.bin", Path(work) / "out")
            self.assertNotEqual(done.returncode, 0)

    def test_register_overlay_all_with_symbols_dir(self):
        menu = mwo3(0x100000, 0x140, 0x20, name="menu.bin")
        mission = mwo3(0x154000, 0x200, 0x20, name="mission02.bin")
        stub = mwo3(0x154000, 0x80, 0x0, name="mission98.bin")
        with tempfile.TemporaryDirectory(prefix="ovl-") as work:
            ol_path = Path(work) / "OL.BIN"
            out_dir = Path(work) / "overlays"
            sym_dir = Path(work) / "symbols"
            sym_dir.mkdir()
            ol_path.write_bytes(menu + b"\x00" * 16 + mission + b"\x00" * 16 + stub)
            (sym_dir / "mission02.csv").write_text(
                "address,name\n0x00154080,func_a\n0x00154100,func_b\n",
                encoding="utf-8",
            )
            done = run("register-overlay.py", ol_path, "--all", out_dir, "--symbols-dir", sym_dir)
            self.assertEqual(done.returncode, 0, done.stderr)
            files = sorted(p.name for p in out_dir.glob("*.bin"))
            self.assertEqual(len(files), 2)  # menu + mission02; stub (text <= 256) skipped
            lines = done.stdout.strip().splitlines()
            menu_img = next(p for p in out_dir.glob("00100000_*.bin"))
            miss_img = next(p for p in out_dir.glob("00154000_*.bin"))
            menu_entries = [l for l in lines if l.startswith(menu_img.stem + ":")]
            miss_entries = [l for l in lines if l.startswith(miss_img.stem + ":")]
            # menu.bin keeps full-word seeding; mission02.bin uses CSV + :40
            self.assertEqual(len(menu_entries), 0x140 // 4)
            self.assertEqual(sorted(miss_entries), sorted([
                f"{miss_img.stem}:80",
                f"{miss_img.stem}:100",
                f"{miss_img.stem}:40",
            ]))

    def test_register_overlay_discovers_uncovered_prologues_and_return_starts(self):
        # mission20.bin with one CSV function ending in jr ra, followed by a frameless
        # gap function and an uncovered prologue function in .text.
        blob = bytearray(mwo3(0x154000, 0x200, 0x20, name="mission20.bin"))
        # Zero out .text first so only our synthetic instructions exist
        blob[0x40:0x240] = b"\x00" * 0x200
        # CSV function at offset 0x40 (size 0x20): ends at 0x58 with jr ra; nop
        struct.pack_into("<I", blob, 0x40, 0x27BDFFE0)
        struct.pack_into("<I", blob, 0x58, 0x03E00008)  # jr ra
        # Uncovered frameless function at offset 0x68 (return-start after 0x58 + 8 + 8B padding)
        struct.pack_into("<I", blob, 0x68, 0x24020001)
        struct.pack_into("<I", blob, 0x6C, 0x03E00008)
        # Uncovered stack-frame function at offset 0x120
        struct.pack_into("<I", blob, 0x120, 0x27BDFFD0)
        struct.pack_into("<I", blob, 0x124, 0x03E00008)
        with tempfile.TemporaryDirectory(prefix="ovl-gap-") as work:
            ol_path = Path(work) / "OL.BIN"
            out_dir = Path(work) / "overlays"
            sym_dir = Path(work) / "symbols"
            sym_dir.mkdir()
            ol_path.write_bytes(bytes(blob))
            (sym_dir / "mission20.csv").write_text(
                "module,address,size,name,kind,source\nmission20,0x154040,32,fn0,function,ghidra\n",
                encoding="utf-8",
            )
            done = run("register-overlay.py", ol_path, "--all", out_dir, "--symbols-dir", sym_dir)
            self.assertEqual(done.returncode, 0, done.stderr)
            miss_img = next(out_dir.glob("00154000_*.bin"))
            entries = sorted(done.stdout.strip().splitlines())
            self.assertEqual(entries, sorted([
                f"{miss_img.stem}:40",
                f"{miss_img.stem}:68",
                f"{miss_img.stem}:120",
            ]))

            # Compact symbol-agnostic mode (--discover-gaps without --symbols-dir, used for JP oz)
            out_jp = Path(work) / "overlays_jp"
            done_jp = run("register-overlay.py", ol_path, "--all", out_jp, "--discover-gaps")
            self.assertEqual(done_jp.returncode, 0, done_jp.stderr)
            entries_jp = sorted(done_jp.stdout.strip().splitlines())
            self.assertEqual(entries_jp, sorted([
                f"{miss_img.stem}:40",
                f"{miss_img.stem}:68",
                f"{miss_img.stem}:120",
            ]))

    def test_prepare_scripts_guard_pal_symbols_and_heuristic_end(self):
        sh = (SCRIPTS / "prepare-game.sh").read_text(encoding="utf-8")
        ps1 = (SCRIPTS / "prepare-game.ps1").read_text(encoding="utf-8")
        for label, text in (("prepare-game.sh", sh), ("prepare-game.ps1", ps1)):
            self.assertIn("SLES_537.68", text, label)
            self.assertIn("seed-main-entries.py", text, label)
            self.assertIn("PS2_TEXT_HEURISTIC_END", text, label)
            self.assertIn("--discover-gaps", text, label)
            self.assertIn("v2-all-mwo-24", text, label)
            self.assertIn("v1-elf-vu1-aot", text, label)
            self.assertIn("register-vu1.py", text, label)
            self.assertIn(".patch-hash", text, label)
            self.assertIn("tools_hash_file", text, label)

    def test_runtime_patch_includes_all_new_headers_and_tests(self):
        patch = (SCRIPTS.parent / "patches" / "ps2-native-recomp-sword.patch").read_text(encoding="utf-8")
        for rel in (
            "host/settings_bridge.hpp",
            "runtime/src/ee_live_trim.hpp",
            "runtime/src/gs/gpu/hd_fmv.hpp",
            "runtime/src/gs/gpu/hd_tex.hpp",
            "runtime/src/iop/spu2_envelope.hpp",
            "runtime/src/iop/spu2_mix.hpp",
            "tests/analysis_heuristic_end.py",
            "tests/disc_folder.cpp",
            "tests/ee_live_trim.cpp",
            "tests/hd_tex.cpp",
            "tests/hd_tex_fixture.hpp",
            "tests/spu2_envelope.cpp",
        ):
            self.assertIn(f"+++ b/{rel}\n", patch, f"missing new file in runtime patch: {rel}")

    def test_make_overlay_entries(self):
        blob = mwo3(0x100000, 0x20, 0x10)
        with tempfile.TemporaryDirectory(prefix="ovl-") as work:
            path = Path(work) / "00100000_DEADBEEF.bin"
            path.write_bytes(blob)
            done = run("make-overlay-entries.py", path, "00100000_DEADBEEF")
            self.assertEqual(done.returncode, 0, done.stderr)
            lines = done.stdout.strip().splitlines()
            self.assertEqual(lines, ["00100000_DEADBEEF:%x" % off for off in range(0x40, 0x60, 4)])
            self.assertIn("8 words", done.stderr)

    def test_make_overlay_entries_rejects_bad_blob(self):
        with tempfile.TemporaryDirectory(prefix="ovl-") as work:
            path = Path(work) / "bad.bin"
            path.write_bytes(b"not an overlay")
            self.assertNotEqual(run("make-overlay-entries.py", path, "x").returncode, 0)
            truncated = bytearray(mwo3(0x100000, 0x200, 0x10))
            truncated[:0x10] = b"MWo3" + bytes(12)
            path.write_bytes(bytes(truncated))
            self.assertNotEqual(run("make-overlay-entries.py", path, "x").returncode, 0)


class RunScenarioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("run_scenario", SCRIPTS / "run-scenario.py")
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    def test_patches_toggles_and_widescreen_are_forwarded(self):
        with tempfile.TemporaryDirectory(prefix="scenario-") as work:
            patches = Path(work) / "patches.txt"
            toggles = Path(work) / "toggles.txt"
            cmd = self.mod.build_command(
                {"program_arg": "prog", "patches": str(patches), "toggles": str(toggles), "widescreen": True, "hud_wide": True},
                Path("ps2run.exe"), ROOT, Path("prog"), Path("disc"))
            self.assertIn("--widescreen", cmd)
            self.assertIn("--hud-wide", cmd)
            self.assertEqual(cmd[cmd.index("--patches") + 1], str(patches.resolve()))
            self.assertEqual(cmd[cmd.index("--toggles") + 1], str(toggles.resolve()))

    def test_ntsc_and_pal_are_forwarded(self):
        ntsc = self.mod.build_command({"program_arg": "prog", "ntsc": True}, Path("ps2run.exe"), ROOT, Path("prog"), Path("disc"))
        pal = self.mod.build_command({"program_arg": "prog", "pal": True}, Path("ps2run.exe"), ROOT, Path("prog"), Path("disc"))
        self.assertIn("--ntsc", ntsc)
        self.assertNotIn("--pal", ntsc)
        self.assertIn("--pal", pal)
        self.assertNotIn("--ntsc", pal)

    def test_cli_patches_and_toggles_reach_options(self):
        import contextlib
        import io
        captured = {}
        original = self.mod.run_scenario
        self.mod.run_scenario = lambda options: captured.update(options) or {"status": "PASS"}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                code = self.mod.main(["--frames", "1", "--patches", "p.txt", "--toggles", "t.txt", "--widescreen"])
        finally:
            self.mod.run_scenario = original
        self.assertEqual(code, 0)
        self.assertEqual(captured.get("patches"), "p.txt")
        self.assertEqual(captured.get("toggles"), "t.txt")
        self.assertTrue(captured.get("widescreen"))

    def test_versioned_scenario_files_are_local_opt_in(self):
        files = sorted((SCRIPTS / "scenarios").glob("*.json"))
        self.assertEqual([p.stem for p in files], ["audio-prologue", "stage-select", "video-169", "video-43"])
        for path in files:
            data = self.mod.load_scenario(path)
            self.assertIn("frames", data)
            self.assertIn("log", data)
            self.assertTrue(str(data["log"]).startswith("work/"))
            raw = json.dumps(data)
            self.assertNotIn("C:", raw)
            self.assertNotIn(":/',", raw)


if __name__ == "__main__":
    unittest.main()
