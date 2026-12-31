#!/usr/bin/env python3
"""Deterministically build and verify local savestates for the full-game perf catalog.

Uses `work/memcard-100.ps2` (never tracked in git) and `scripts/perf-scenes-full.json`
to generate `work/states/<id>.state` via `ps2run`, ensuring every savestate is saved at
least 45 frames after the last button press (stability rule from docs/analysis/10-validacion.md).

Usage:
    python3 scripts/build-perf-states.py [--catalog scripts/perf-scenes-full.json]
                                         [--only ch01,ch19c] [--skip-existing] [--verify-shots]
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLONE = ROOT / "tools" / "ps2-native-recomp"
DEFAULT_CATALOG = ROOT / "scripts" / "perf-scenes-full.json"
DEFAULT_EXE = CLONE / "build" / "native-sword" / ("ps2run.exe" if os.name == "nt" else "ps2run")
DEFAULT_PROGRAM = CLONE / "games" / "sword" / "disc" / "SLES_537.68"
DEFAULT_DISC = CLONE / "games" / "sword" / "disc.iso"
MIN_STABILITY_FRAMES = 45


def last_press_frame(presses):
    latest = -1
    for p in presses or []:
        parts = str(p).split(":")
        start = int(parts[0])
        dur = int(parts[2]) if len(parts) >= 3 else 1
        latest = max(latest, start + dur)
    return latest


def validate_stability(entry_id, presses, save_frame):
    lp = last_press_frame(presses)
    if lp >= 0 and (save_frame - lp) < MIN_STABILITY_FRAMES:
        raise ValueError(
            f"{entry_id}: save_frame {save_frame} is only {save_frame - lp} frames after last press {lp} "
            f"(minimum required: {MIN_STABILITY_FRAMES})"
        )


def build_state(entry_id, spec, args, memcard, shots_root):
    state_rel = spec["state"]
    state_path = (ROOT / state_rel).resolve()
    if args.skip_existing and state_path.is_file():
        print(f"[states] skip existing {entry_id} -> {state_rel}")
        return {"id": entry_id, "status": "skipped", "state": state_rel}

    save_frame = int(spec["save_frame"])
    validate_stability(entry_id, spec.get("nav_presses"), save_frame)
    state_path.parent.mkdir(parents=True, exist_ok=True)

    end_frame = max(save_frame + 5, int(spec.get("verify_frame", save_frame)) + 5)
    cmd = [
        str(Path(args.exe).resolve()),
        str(Path(args.program).resolve()),
        "--disc", str(Path(args.disc).resolve()),
        "--memcard", str(memcard.resolve()),
        "--frames", str(end_frame),
        "--save-state", f"{save_frame}:{state_path}",
    ]
    if spec.get("parent_state"):
        parent = (ROOT / spec["parent_state"]).resolve()
        if not parent.is_file():
            raise SystemExit(f"missing parent state for {entry_id}: {parent}")
        cmd += ["--load-state", str(parent)]
    for press in spec.get("nav_presses", []):
        cmd += ["--press", press]
    if args.window:
        cmd.append("--window")
    if args.verify_shots and spec.get("verify_frame") is not None:
        shot_dir = shots_root / entry_id
        shot_dir.mkdir(parents=True, exist_ok=True)
        cmd += ["--frames-dir", str(shot_dir), "--frame-every", "0", "--frame-at", str(spec["verify_frame"])]

    env = os.environ.copy()
    if args.strict_aot:
        env["PS2_EE_LIVE"] = "0"
        env["PS2_VU_LIVE"] = "0"
    env["PS2_AUDIT"] = "1"

    print(f"[states] building {entry_id} -> {state_rel} (save@{save_frame}) ...", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(CLONE), timeout=args.timeout)
    log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    ee_live = [l for l in log.splitlines() if l.startswith("[ee-live") and "] loaded " not in l and "] translating code the build" not in l]
    vu_live = [l for l in log.splitlines() if l.startswith("[vu-live") and "] loaded " not in l and "] compiling vector programs" not in l]
    missing = [l for l in log.splitlines() if "missing code" in l or "no translated code" in l]
    halted_bad = [l for l in log.splitlines() if "[ee] halted:" in l and "frame limit reached" not in l]
    ok = proc.returncode == 0 and state_path.is_file() and not missing and not halted_bad
    if not ok or ee_live or vu_live:
        print(
            f"  [!] {entry_id}: rc={proc.returncode} missing={len(missing)} halted={len(halted_bad)} "
            f"ee_live={len(ee_live)} vu_live={len(vu_live)}",
            file=sys.stderr,
        )
    return {
        "id": entry_id,
        "status": "ok" if ok else "fail",
        "state": state_rel,
        "returncode": proc.returncode,
        "ee_live": ee_live,
        "vu_live": vu_live,
        "missing_code": missing,
        "halted_unexpected": halted_bad,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build deterministic perf savestates from work/memcard-100.ps2")
    ap.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    ap.add_argument("--memcard", default=None, help="override memcard path (default from catalog)")
    ap.add_argument("--only", default=None, help="comma-separated scene ids to build")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--verify-shots", action="store_true", help="save control PNG/PPM frame into work/perf-states-shots/")
    ap.add_argument("--window", action="store_true", help="run with --window instead of headless")
    ap.add_argument("--strict-aot", action="store_true", help="set PS2_EE_LIVE=0 PS2_VU_LIVE=0")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--program", default=str(DEFAULT_PROGRAM))
    ap.add_argument("--disc", default=str(DEFAULT_DISC))
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args(argv)

    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    memcard = Path(args.memcard) if args.memcard else (ROOT / catalog["memcard"])
    if not memcard.is_file():
        print(
            f"error: 100% memcard not found: {memcard}\n"
            f"Import BESLES-53768OZSAV.psu locally with:\n"
            f"  python3 scripts/mc-import-psu.py work/save/BESLES-53768OZSAV.psu {catalog['memcard']} --force",
            file=sys.stderr,
        )
        return 2

    shots_root = ROOT / "work" / "perf-states-shots"
    results = []
    # Always ensure base states exist first (menu -> modes -> stages)
    for base_id in ("menu", "modes", "stages"):
        spec = catalog["base_states"][base_id]
        results.append(build_state(f"base:{base_id}", spec, args, memcard, shots_root))

    wanted = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    for scene in catalog["scenes"]:
        sid = scene["id"]
        if wanted is not None and sid not in wanted:
            continue
        if scene["state"] == catalog["base_states"]["menu"]["state"]:
            continue
        results.append(build_state(sid, scene, args, memcard, shots_root))

    report_path = ROOT / "work" / "perf" / "build-states-report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    failed = [r for r in results if r["status"] == "fail"]
    print(f"[states] finished: {len(results) - len(failed)}/{len(results)} ok (report: {report_path})")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
