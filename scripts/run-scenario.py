#!/usr/bin/env python3
"""Run a deterministic headless scenario against ps2run and check its log.

  python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 \\
      --load-state work/state-modes.state --frames 9000 \\
      --frame-at 8000 --press 5600:cross:8 --press 7000:cross:5 \\
      --out work/scenarios/modes.json

The same options can be given in a JSON file with --scenario (keys: game, program,
disc, exe, memcard, load_state, save_state {"frame", "file"}, frames, rtc, presses,
axes, frame_ats, frames_dir, frame_every, window, widescreen, env, require, forbid,
min_fps, timeout).

A scenario PASSES when ps2run exits 0, the log has no `missing code` and no unexpected
`[ee] halted:` (frame limit reached / memory card test are expected), the run reached
the requested frame limit, and every --require regular expression matches while none
of --forbid matches. Frames, logs and saves stay wherever the user points them
(`work/`); only the result JSON is printed or written with --out. Never commit game
content, captures, memory cards or savestates.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_GAME = "sword"
DEFAULT_PROGRAM = "games/sword/disc/SLES_537.68"
DEFAULT_DISC = "games/sword/disc.iso"


def load_scenario(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise SystemExit("scenario file must hold a JSON object")
    return data


def resolve_game_paths(clone, game, program, disc, exe):
    program = Path(program) if program else clone / ("games/%s/disc/SLES_537.68" % game)
    if not program.is_absolute():
        program = clone / program
    disc = Path(disc) if disc else clone / ("games/%s/disc.iso" % game)
    if not disc.is_absolute():
        disc = clone / disc
    if exe:
        exe = Path(exe)
        if not exe.is_absolute():
            exe = ROOT / exe
    else:
        name = "ps2run.exe" if os.name == "nt" else "ps2run"
        exe = clone / "build" / ("native-%s" % game) / name
    return program, disc, exe


def build_command(args, exe, clone, program, disc):
    cmd = [str(exe), args["program_arg"], "--disc", str(disc)]
    if args.get("memcard"):
        cmd += ["--memcard", str(Path(args["memcard"]).resolve())]
    if args.get("load_state"):
        cmd += ["--load-state", str(Path(args["load_state"]).resolve())]
    if args.get("save_state"):
        item = args["save_state"]
        if isinstance(item, dict):
            cmd += ["--save-state", "%s:%s" % (item["frame"], Path(item["file"]).resolve())]
        else:
            cmd += ["--save-state", item]
    if args.get("rtc") is not None:
        cmd += ["--rtc", str(args["rtc"])]
    if args.get("frames_dirs") or args.get("frames_dir"):
        frames_dir = args.get("frames_dir")
        Path(frames_dir).mkdir(parents=True, exist_ok=True)
        cmd += ["--frames-dir", str(Path(frames_dir).resolve())]
        cmd += ["--frame-every", str(args.get("frame_every", 300) if args.get("frame_every") is not None else 300)]
    for frame in args.get("frame_ats") or []:
        cmd += ["--frame-at", str(frame)]
    for press in args.get("presses") or []:
        cmd += ["--press", str(press)]
    for axis in args.get("axes") or []:
        cmd += ["--axis", str(axis)]
    if args.get("frames"):
        cmd += ["--frames", str(args["frames"])]
    if args.get("window"):
        cmd += ["--window"]
    if args.get("widescreen"):
        cmd += ["--widescreen"]
    if args.get("hud_wide"):
        cmd += ["--hud-wide"]
    if args.get("ntsc"):
        cmd += ["--ntsc"]
    elif args.get("pal"):
        cmd += ["--pal"]
    if args.get("patches"):
        cmd += ["--patches", str(Path(args["patches"]).resolve())]
    if args.get("toggles"):
        cmd += ["--toggles", str(Path(args["toggles"]).resolve())]
    return cmd


def run_scenario(options):
    clone = ROOT / "tools" / "ps2-native-recomp"
    game = options.get("game") or DEFAULT_GAME
    program = options.get("program") or clone / ("games/%s/disc/SLES_537.68" % game)
    disc = options.get("disc") or clone / ("games/%s/disc.iso" % game)
    exe = options.get("exe")
    program_path, disc_path, exe_path = resolve_game_paths(clone, game, program, disc, exe)
    if not exe_path.exists():
        raise SystemExit("missing runner: %s" % exe_path)

    args = dict(options)
    args["program_arg"] = str(program_path)
    cmd = build_command(args, exe_path, clone, program_path, disc_path)

    log_path = Path(options["log"]) if options.get("log") else (ROOT / "work" / "scenario.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    run_env = dict(os.environ)
    for item in options.get("env") or []:
        key, _, value = str(item).partition("=")
        if key:
            run_env[key] = value
    started = time.time()
    with open(log_path, "wb") as log:
        try:
            done = subprocess.run(cmd, cwd=clone, stdout=log, stderr=subprocess.STDOUT,
                                  timeout=options.get("timeout", 1800), env=run_env)
            code = done.returncode
        except subprocess.TimeoutExpired:
            code = None
    elapsed = time.time() - started
    text = log_path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    failures = []
    if code is None:
        failures.append("timeout after %ss" % options.get("timeout", 1800))
    elif code != 0:
        failures.append("ps2run exited with code %s" % code)
    if "missing code" in text:
        failures.append("log has 'missing code'")
    halters = [line[len("[ee] halted: "):] for line in lines if line.startswith("[ee] halted: ")]
    unexpected = [h for h in halters if h not in ("frame limit reached", "memory card test", "window closed")]
    if unexpected:
        failures.append("unexpected halt: %s" % unexpected[0])
    if not any(line.startswith("[ee] stopped after ") for line in lines):
        failures.append("no '[ee] stopped after' line: the run did not end normally")

    frames = None
    match = re.search(r"^\[ee\] stopped after (\d+) frames", text, re.M)
    if match:
        frames = int(match.group(1))
    loaded_frame = 0
    match = re.search(r"^\[state\] loaded frame (\d+)", text, re.M)
    if match:
        loaded_frame = int(match.group(1))
    requested = options.get("frames")
    if requested is not None and frames is not None:
        if options.get("min_frames"):
            if frames < options["min_frames"]:
                failures.append("reached %d frames, expected at least %d" % (frames, options["min_frames"]))
        elif frames != requested:
            failures.append("reached %d frames, expected %d" % (frames, requested))
    for pattern in options.get("require") or []:
        if not re.search(pattern, text, re.M):
            failures.append("required pattern not found: %s" % pattern)
    for pattern in options.get("forbid") or []:
        if re.search(pattern, text, re.M):
            failures.append("forbidden pattern found: %s" % pattern)
    min_fps = options.get("min_fps")
    ran_frames = (frames - loaded_frame) if frames is not None and frames >= loaded_frame else frames
    fps = ran_frames / elapsed if ran_frames is not None and elapsed > 0 else None
    if min_fps is not None and fps is not None and fps < min_fps:
        failures.append("average %.1f fps is below %.1f" % (fps, min_fps))

    captures = []
    frames_dir = options.get("frames_dir")
    if frames_dir and Path(frames_dir).is_dir():
        captures = sorted(p.name for p in Path(frames_dir).glob("frame_*.ppm"))

    card_use = next((line for line in reversed(lines) if line.startswith("[mc] card use so far:")), None)
    result = {
        "status": "PASS" if not failures else "FAIL",
        "failures": failures,
        "exit_code": code,
        "frames": frames,
        "loaded_frame": loaded_frame,
        "elapsed_seconds": round(elapsed, 2),
        "average_fps": round(fps, 2) if fps is not None else None,
        "captures": len(captures),
        "card_use": card_use,
        "log": str(log_path),
        "command": cmd,
    }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run a deterministic headless scenario against ps2run and check its log.")
    parser.add_argument("--scenario", help="JSON file with the scenario options")
    parser.add_argument("--game", help="game folder name under games/ (default sword)")
    parser.add_argument("--program", help="game program (default games/<game>/disc/SLES_537.68)")
    parser.add_argument("--disc", help="disc image (default games/<game>/disc.iso)")
    parser.add_argument("--exe", help="ps2run executable (default build/native-<game>/ps2run[.exe])")
    parser.add_argument("--memcard", help="memory card file")
    parser.add_argument("--load-state", help="state to load before running")
    parser.add_argument("--save-state", metavar="FRAME:FILE", help="save a state at that frame")
    parser.add_argument("--frames", type=int, help="frame limit")
    parser.add_argument("--rtc", type=int, help="game clock at emulated time 0 (fixed value)")
    parser.add_argument("--press", action="append", default=[], metavar="FRAME:BUTTONS[:LEN]", help="pad press (repeatable)")
    parser.add_argument("--axis", action="append", default=[], metavar="FRAME:AXIS:VALUE[:LEN]", help="stick axis (repeatable)")
    parser.add_argument("--frame-at", type=int, action="append", default=[], dest="frame_ats", help="capture this frame (repeatable)")
    parser.add_argument("--frames-dir", help="folder for captured frames")
    parser.add_argument("--frame-every", type=int, default=300, help="capture every N frames (default 300)")
    parser.add_argument("--window", action="store_true", help="run with the window (default headless)")
    parser.add_argument("--widescreen", action="store_true", help="pass --widescreen (16:9 mode)")
    parser.add_argument("--hud-wide", action="store_true", help="pass --hud-wide (extend the 2D layer to the full width)")
    parser.add_argument("--ntsc", action="store_true", help="pass --ntsc (60 Hz)")
    parser.add_argument("--pal", action="store_true", help="pass --pal (50 Hz)")
    parser.add_argument("--patches", help="runtime patch list from pnach.py apply")
    parser.add_argument("--toggles", help="runtime toggle list from pnach.py apply")
    parser.add_argument("--env", action="append", default=[], metavar="NAME=VALUE", help="environment variable for the run (repeatable)")
    parser.add_argument("--require", action="append", default=[], help="regex that must appear in the log (repeatable)")
    parser.add_argument("--forbid", action="append", default=[], help="regex that must not appear (repeatable)")
    parser.add_argument("--min-fps", type=float, help="fail if the average frames/second is below this")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds before killing the run")
    parser.add_argument("--log", help="where to write stdout+stderr (default work/scenario.log)")
    parser.add_argument("--out", help="write the result JSON here (default: print it)")
    raw = parser.parse_args(argv)

    options = load_scenario(raw.scenario) if raw.scenario else {}
    for key in ("game", "program", "disc", "exe", "memcard", "load_state", "frames_dir", "log", "frames", "rtc", "timeout"):
        value = getattr(raw, key)
        if value is not None and value != parser.get_default(key):  # CLI wins over the file
            options[key] = value
    if raw.save_state:
        options["save_state"] = raw.save_state
    if raw.press:
        options["presses"] = raw.press
    if raw.axis:
        options["axes"] = raw.axis
    if raw.frame_ats:
        options["frame_ats"] = raw.frame_ats
    if raw.frame_every != parser.get_default("frame_every"):
        options["frame_every"] = raw.frame_every
    if raw.window:
        options["window"] = True
    if raw.widescreen:
        options["widescreen"] = True
    if raw.hud_wide:
        options["hud_wide"] = True
    if raw.ntsc:
        options["ntsc"] = True
    if raw.pal:
        options["pal"] = True
    if raw.patches:
        options["patches"] = raw.patches
    if raw.toggles:
        options["toggles"] = raw.toggles
    if raw.env:
        options["env"] = raw.env
    if raw.require:
        options["require"] = raw.require
    if raw.forbid:
        options["forbid"] = raw.forbid
    if raw.min_fps is not None:
        options["min_fps"] = raw.min_fps
    if raw.frames is None and options.get("frames") is None:
        parser.error("--frames is required (or set 'frames' in --scenario)")

    result = run_scenario(options)
    text = json.dumps(result, indent=2)
    if raw.out:
        Path(raw.out).parent.mkdir(parents=True, exist_ok=True)
        Path(raw.out).write_text(text + "\n", encoding="utf-8")
        print(result["status"], Path(raw.out))
    else:
        print(text)
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
