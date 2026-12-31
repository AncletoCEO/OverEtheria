#!/usr/bin/env python3
"""Reproducible multi-threaded performance benchmark for ps2run (Sword of Etheria).

Runs deterministic savestate scenes in real windowed multi-threaded mode (NEVER passing
--frames-dir, because host/window.cpp:1968 disables multithreading whenever frames_dir is set).
Reuses the runtime's built-in instrumentation:
  - PS2_FRAME_LOG      per-frame wall_ms, cpu_ms, wait_window_ms, wait_sound_ms, shapes, interpreted
  - PS2_NO_LIMIT=1     uncouples the audio-clock limiter so real throughput is measured
  - PS2_HITCH_LOG=<ms> counts slow frames/steps
  - PS2_PROFILE        Windows COFF sampling profiler for the emulation thread
  - PS2_GPU_PROFILE    per-dispatch GPU timestamps (summarised like tools/ps2-native-recomp/scripts/gpu_profile.py)
  - PS2_VU_TIME=1      compiled VU1 program cycle breakdown
  - PS2_IOP_LOAD=1     IOP/SIF/SPU2 ms per frame
  - PS2_QUEUE_STATS=1  render/VU ring contention

Results and logs stay under work/perf/ (ignored by git).
"""
import argparse
import collections
import fnmatch
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLONE = ROOT / "tools" / "ps2-native-recomp"
DEFAULT_PROGRAM = CLONE / "games" / "sword" / "disc" / "SLES_537.68"
DEFAULT_DISC = CLONE / "games" / "sword" / "disc.iso"
DEFAULT_MEMCARD = ROOT / "work" / "memcard-100.ps2"
DEFAULT_CATALOG = ROOT / "scripts" / "perf-scenes-full.json"
DEFAULT_EXE = CLONE / "build" / "native-sword" / ("ps2run.exe" if os.name == "nt" else "ps2run")

SCENES = {
    "menu": {
        "state": "work/state-menu.state",
        "start_frame": 4900,
        "frames": 300,
        "presses": [],
        "axes": [],
        "desc": "Main menu (2D + card check)",
    },
    "movie": {
        "state": "work/state-movie.state",
        "start_frame": 8800,
        "frames": 240,
        "presses": [],
        "axes": [],
        "desc": "FMV .PSS playback",
    },
    "modes": {
        "state": "work/state-modes.state",
        "start_frame": 5350,
        "frames": 600,
        "presses": ["5600:cross:8"],
        "axes": [],
        "desc": "Modes menu -> Bonus mode transition",
    },
    "chapter1": {
        "state": "work/state-chapter1.state",
        "start_frame": 13000,
        "frames": 360,
        "presses": [],
        "axes": ["13050:rx:200:260"],
        "desc": "Chapter 1 gameplay with camera pan",
    },
    "chapter2": {
        "state": "work/state-chapter2.state",
        "start_frame": 13000,
        "frames": 360,
        "presses": [],
        "axes": ["13050:rx:200:260"],
        "desc": "Chapter 2 gameplay (overlay mission)",
    },
    "play": {
        "state": "work/state-play.state",
        "start_frame": 19900,
        "frames": 360,
        "presses": [],
        "axes": ["19950:ly:255:200"],
        "desc": "Prologue combat with HUD",
    },
}


def percentile(values, p):
    if not values:
        return 0.0
    s = sorted(values)
    idx = (len(s) - 1) * (p / 100.0)
    lo = int(idx)
    hi = min(lo + 1, len(s) - 1)
    frac = idx - lo
    return s[lo] + (s[hi] - s[lo]) * frac


def host_metadata():
    info = {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpus": os.cpu_count(),
        "python": platform.python_version(),
    }
    if os.name == "nt":
        try:
            ps = (
                "$c=Get-CimInstance Win32_Processor|Select -First 1 Name,NumberOfCores,NumberOfLogicalProcessors,CurrentClockSpeed,LoadPercentage;"
                "$g=(Get-CimInstance Win32_VideoController|Select -ExpandProperty Name) -join '; ';"
                "$b=Get-CimInstance Win32_Battery|Select -First 1 BatteryStatus,EstimatedChargeRemaining;"
                "$m=[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1);"
                "@{cpu=$c.Name;cores=$c.NumberOfCores;threads=$c.NumberOfLogicalProcessors;clock_mhz=$c.CurrentClockSpeed;cpu_load_pct=$c.LoadPercentage;gpu=$g;ram_gb=$m;"
                "battery_status=$b.BatteryStatus;battery_pct=$b.EstimatedChargeRemaining}|ConvertTo-Json -Compress"
            )
            out = subprocess.check_output(
                ["powershell", "-NoProfile", "-Command", ps],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=10,
            ).strip()
            if out:
                info.update(json.loads(out))
        except Exception:
            pass
    return info


def parse_frame_log(path, warmup_frames=0, hitch_ms=33.4):
    if not path.exists():
        return {}
    rows = []
    with path.open(encoding="utf-8", errors="replace") as f:
        header = f.readline()
        if not header.startswith("frame "):
            return {}
        for line in f:
            parts = line.split()
            if len(parts) < 8:
                continue
            try:
                rows.append((
                    int(parts[0]),
                    float(parts[1]),
                    float(parts[2]),
                    float(parts[3]),
                    float(parts[4]),
                    int(parts[5]),
                    int(parts[6]),
                    float(parts[7]),
                ))
            except ValueError:
                continue
    if len(rows) > warmup_frames:
        rows = rows[warmup_frames:]
    if not rows:
        return {}
    wall = [r[1] for r in rows]
    cpu = [r[2] for r in rows]
    wwin = [r[3] for r in rows]
    wsnd = [r[4] for r in rows]
    shapes = [r[5] for r in rows]
    interp = [r[6] for r in rows]
    total_ms = sum(wall)
    avg_fps = (len(rows) * 1000.0 / total_ms) if total_ms > 0 else 0.0
    return {
        "samples": len(rows),
        "total_wall_ms": round(total_ms, 2),
        "avg_fps": round(avg_fps, 2),
        "avg_wall_ms": round(statistics.fmean(wall), 2),
        "p50_ms": round(percentile(wall, 50), 2),
        "p95_ms": round(percentile(wall, 95), 2),
        "p99_ms": round(percentile(wall, 99), 2),
        "max_ms": round(max(wall), 2),
        "avg_cpu_ms": round(statistics.fmean(cpu), 2),
        "avg_wait_window_ms": round(statistics.fmean(wwin), 2),
        "avg_wait_sound_ms": round(statistics.fmean(wsnd), 2),
        "avg_shapes": round(statistics.fmean(shapes), 1),
        "interpreted_total": sum(interp),
        "hitch_count": sum(1 for w in wall if w > hitch_ms),
        "hitch_threshold_ms": hitch_ms,
    }


def parse_profile_top(path, limit=20):
    if not path.exists():
        return []
    out = []
    in_self = False
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.startswith("# where the thread was, in ps2run"):
                in_self = True
                continue
            if in_self and s.startswith("#"):
                break
            if in_self and s:
                m = re.match(r"([\d.]+)%\s+(\d+)\s+(.+)$", s)
                if m:
                    out.append({"pct": float(m.group(1)), "samples": int(m.group(2)), "sym": m.group(3)})
                    if len(out) >= limit:
                        break
    return out


def parse_gpu_profile(path):
    if not path.exists():
        return {}
    frames = set()
    pipelines = collections.Counter()
    with path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.split()
            if len(p) < 4:
                continue
            try:
                frames.add(p[0])
                pipelines[p[2]] += int(p[3])
            except ValueError:
                continue
    if not frames:
        return {}
    n = len(frames)
    total_ms = sum(pipelines.values()) / n / 1e6
    return {
        "frames": n,
        "total_ms_per_frame": round(total_ms, 3),
        "pipelines_ms_per_frame": {k: round(v / n / 1e6, 3) for k, v in pipelines.most_common()},
    }


def parse_log_summaries(log_text):
    vu_summary = ""
    vu_top = []
    load_lines = []
    queue_lines = []
    ee_live_lines = []
    vu_live_lines = []
    ee_live_ms_total = 0.0
    vu_live_ms_total = 0.0
    hitch_lines = 0
    hitches_20ms = 0
    hitches_33ms = 0
    worst_hitch_ms = 0.0
    missing_code = 0
    spin_lines = []
    gs_submits = 0
    gs_displays = 0
    gs_uploads = 0
    gs_snapshots = 0
    gs_decodes = 0
    gs_rasters = 0
    submit_reasons = {}
    audio_ran_dry_count = 0
    audio_slowest_tempo = 1.0
    audio_stretched_sec = 0.0
    vu_interpret_calls = 0
    perf_summary = {}

    for line in log_text.splitlines():
        if line.startswith("[vu-time]"):
            if "programs," in line:
                vu_summary = line
            else:
                vu_top.append(line)
        elif line.startswith("[load]"):
            load_lines.append(line)
        elif line.startswith("[queue "):
            queue_lines.append(line)
        elif line.startswith("[ee-live"):
            if "] loaded " not in line and "] translating code the build" not in line:
                ee_live_lines.append(line)
                m = re.search(r"in\s+([\d.]+)\s*s\b", line)
                if m:
                    ee_live_ms_total += float(m.group(1)) * 1000.0
        elif line.startswith("[vu-live"):
            if "] loaded " not in line and "] compiling vector programs" not in line:
                vu_live_lines.append(line)
                m = re.search(r"in\s+([\d.]+)\s*s\b", line)
                if m:
                    vu_live_ms_total += float(m.group(1)) * 1000.0
        elif line.startswith("[hitch]"):
            hitch_lines += 1
            m = re.search(r"took\s+([\d.]+)\s*ms", line)
            if m:
                ms = float(m.group(1))
                worst_hitch_ms = max(worst_hitch_ms, ms)
                if ms > 20.0:
                    hitches_20ms += 1
                if ms > 33.4:
                    hitches_33ms += 1
        elif line.startswith("[spin]"):
            spin_lines.append(line)
        elif line.startswith("[gpu] ") and "submits, dispatches:" in line:
            m = re.search(r"\[gpu\]\s+(\d+)\s+submits", line)
            if m:
                gs_submits = int(m.group(1))
            for key, var in (("display", "d"), ("upload", "u"), ("snapshot", "s"), ("decode", "c"), ("raster", "r")):
                km = re.search(rf"\b{key}\s+(\d+)", line)
                if km:
                    val = int(km.group(1))
                    if var == "d":
                        gs_displays = val
                    elif var == "u":
                        gs_uploads = val
                    elif var == "s":
                        gs_snapshots = val
                    elif var == "c":
                        gs_decodes = val
                    elif var == "r":
                        gs_rasters = val
        elif line.startswith("[gpu] submit reasons:"):
            for k, v in re.findall(r"(\w+)=(\d+)", line):
                submit_reasons[k] = int(v)
        elif line.startswith("[vu1] interpret calls:"):
            m = re.search(r"interpret calls:\s*(\d+)", line)
            if m:
                vu_interpret_calls = int(m.group(1))
        elif line.startswith("[perf-summary]"):
            for k, v in re.findall(r"(\w+)=([\d.]+)", line):
                perf_summary[k] = float(v) if "." in v else int(v)
        elif "audio ran dry" in line or "sound ran dry" in line:
            audio_ran_dry_count += 1
        elif "slowest" in line and "x" in line:
            m_t = re.search(r"x([\d.]+)", line)
            if m_t:
                audio_slowest_tempo = max(audio_slowest_tempo, float(m_t.group(1)))
            m_s = re.search(r"([\d.]+)\s*s\s+of", line)
            if m_s:
                audio_stretched_sec += float(m_s.group(1))
        if "missing code" in line or "no translated code" in line:
            missing_code += 1

    return {
        "vu_time_summary": vu_summary,
        "vu_time_top": vu_top[:10],
        "iop_load": load_lines[-5:],
        "queue_stats": queue_lines[-6:],
        "ee_live_events": ee_live_lines,
        "ee_live_count": len(ee_live_lines),
        "ee_live_ms_total": round(ee_live_ms_total, 2),
        "vu_live_events": vu_live_lines,
        "vu_live_count": len(vu_live_lines),
        "vu_live_ms_total": round(vu_live_ms_total, 2),
        "log_hitch_lines": hitch_lines,
        "log_hitches_20ms": hitches_20ms,
        "log_hitches_33ms": hitches_33ms,
        "worst_hitch_ms": round(worst_hitch_ms, 2),
        "missing_code_lines": missing_code,
        "spin_lines": spin_lines,
        "gs_submits": gs_submits,
        "gs_displays": gs_displays,
        "gs_extra_submits": max(0, gs_submits - gs_displays) if gs_displays else 0,
        "gs_uploads": gs_uploads,
        "gs_snapshots": gs_snapshots,
        "gs_decodes": gs_decodes,
        "gs_rasters": gs_rasters,
        "submit_reasons": submit_reasons,
        "audio_ran_dry_count": audio_ran_dry_count,
        "audio_slowest_tempo": round(audio_slowest_tempo, 2),
        "audio_stretched_sec": round(audio_stretched_sec, 2),
        "vu_interpret_calls": vu_interpret_calls,
        "perf_summary": perf_summary,
    }


def classify_status(p95_ms, max_ms, hitches_33ms, ee_live_count, vu_live_count, audio_slowest_tempo=1.0, missing_code=0):
    """Traffic-light status per design.md: green / yellow / red."""
    if (
        missing_code > 0
        or p95_ms > 33.4
        or max_ms > 100.0
        or ee_live_count > 0
        or vu_live_count > 0
        or audio_slowest_tempo >= 1.5
    ):
        return "red"
    if p95_ms <= 20.0 and hitches_33ms == 0 and ee_live_count == 0 and vu_live_count == 0:
        return "green"
    return "yellow"


def select_deep_top(summaries, top_n):
    """Select all 'red' scenes plus the worst remaining scenes up to at least top_n by hitches33/p95/extra_submits."""
    if top_n <= 0:
        return []
    ranked = sorted(
        summaries,
        key=lambda s: (
            0 if s.get("status") == "red" else (1 if s.get("status") == "yellow" else 2),
            -float(s.get("median_p95_ms", 0.0)),
            -float(s.get("median_hitches", 0.0)),
            -float(s.get("worst_hitch_ms", 0.0)),
            -int(s.get("gs_extra_submits", 0)),
        ),
    )
    chosen = []
    seen = set()
    for s in ranked:
        sid = s["scene"]
        if s.get("status") == "red" or len(chosen) < top_n:
            if sid not in seen:
                seen.add(sid)
                chosen.append(sid)
    return chosen


def load_catalog(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for entry in raw.get("scenes", []):
        out[entry["id"]] = {
            "state": entry["state"],
            "start_frame": int(entry["start_frame"]),
            "frames": int(entry["frames"]),
            "presses": list(entry.get("presses", [])),
            "axes": list(entry.get("axes", [])),
            "desc": entry.get("name", entry["id"]),
            "category": entry.get("category", "chapter"),
        }
    return out


def format_markdown_table(summaries):
    severity = {"red": 0, "yellow": 1, "green": 2}
    ordered = sorted(summaries, key=lambda s: (severity.get(s.get("status", "yellow"), 1), -s.get("median_p95_ms", 0.0)))
    lines = [
        "| Status | Scene | Scale | Aspect | OK | FPS | p50 ms | p95 ms | p99 ms | max ms | Hitches33 | Extra Submits | ee-live | vu-live | Audio tempo |",
        "|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in ordered:
        lines.append(
            f"| {s.get('status', '?')} | {s['scene']} | {s.get('scale', 1)}x | {s.get('aspect', '4:3')} | "
            f"{s['runs_ok']}/{s['runs_total']} | {s['median_fps']:.2f} | {s['median_p50_ms']:.2f} | "
            f"{s['median_p95_ms']:.2f} | {s['median_p99_ms']:.2f} | {s.get('max_ms', 0.0):.2f} | "
            f"{s['median_hitches']:.1f} | {s.get('gs_extra_submits', 0)} | {s['ee_live_events']} | "
            f"{s['vu_live_events']} | x{s.get('audio_slowest_tempo', 1.0):.2f} |"
        )
    return "\n".join(lines) + "\n"


def run_once(scene_name, spec, args, out_dir, rep):
    tag = f"{scene_name}-r{rep}"
    state_path = (ROOT / spec["state"]).resolve()
    if not state_path.exists():
        raise SystemExit(f"missing savestate: {state_path}")
    exe_path = Path(args.exe).resolve()
    if not exe_path.exists():
        raise SystemExit(f"missing runner: {exe_path}")

    frames_delta = args.frames if args.frames is not None else spec["frames"]
    end_frame = spec["start_frame"] + frames_delta
    log_path = out_dir / f"{tag}.log"
    frame_log = out_dir / f"{tag}.frames.txt"
    profile_path = out_dir / f"{tag}.profile.txt"
    gpu_prof_path = out_dir / f"{tag}.gpuprof.txt"
    for p in (log_path, frame_log, profile_path, gpu_prof_path):
        if p.exists():
            p.unlink()

    cmd = [
        str(exe_path),
        str(Path(args.program).resolve()),
        "--disc", str(Path(args.disc).resolve()),
        "--memcard", str(Path(args.memcard).resolve()),
        "--load-state", str(state_path),
        "--frames", str(end_frame),
    ]
    if not args.headless:
        cmd.append("--window")
    if args.widescreen:
        cmd.append("--widescreen")
    if args.hud_wide:
        cmd.append("--hud-wide")
    if args.ntsc:
        cmd.append("--ntsc")
    elif args.pal:
        cmd.append("--pal")
    for press in spec.get("presses", []):
        cmd += ["--press", press]
    for axis in spec.get("axes", []):
        cmd += ["--axis", axis]

    env = os.environ.copy()
    if not args.headless:
        env["PS2_FRAME_LOG"] = str(frame_log)
    if args.no_limit:
        env["PS2_NO_LIMIT"] = "1"
    if args.scale:
        env["PS2_SCALE"] = str(args.scale)
    if args.backend and args.backend != "default":
        env["PS2_GPU_BACKEND"] = args.backend
    if args.upscale2d:
        env["PS2_UPSCALE2D"] = "1"
    elif args.upscale2d is False:
        env["PS2_UPSCALE2D"] = "0"
    if args.hitch_ms:
        env["PS2_HITCH_LOG"] = str(args.hitch_ms)
    if args.profile:
        env["PS2_PROFILE"] = str(profile_path)
        env["PS2_PROFILE_FROM"] = str(spec["start_frame"] + args.warmup_frames)
    if args.gpu_profile:
        gp_from = spec["start_frame"] + max(args.warmup_frames, 30)
        gp_to = min(end_frame, gp_from + args.gpu_profile_frames)
        env["PS2_GPU_PROFILE"] = f"{gp_from},{gp_to},{gpu_prof_path}"
    if args.vu_time:
        env["PS2_VU_TIME"] = "1"
    if args.iop_load:
        env["PS2_IOP_LOAD"] = "1"
    if args.queue_stats:
        env["PS2_QUEUE_STATS"] = "1"
    if args.headless and args.threads:
        env["PS2_THREADS"] = "1"
    for item in args.env or []:
        if "=" not in item:
            raise SystemExit(f"invalid --env (expected KEY=VAL): {item}")
        k, v = item.split("=", 1)
        env[k] = v

    # Guardrail: never allow --frames-dir in perf benchmarks (window.cpp:1968 disables threads).
    if "--frames-dir" in cmd:
        raise SystemExit("refusing to pass --frames-dir in perf-bench.py (disables multithreading)")

    t0 = time.perf_counter()
    with log_path.open("w", encoding="utf-8", errors="replace") as lf:
        try:
            proc = subprocess.run(
                cmd,
                stdout=lf,
                stderr=subprocess.STDOUT,
                env=env,
                timeout=args.timeout,
                cwd=str(CLONE),
            )
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            exit_code = -1
    elapsed = time.perf_counter() - t0
    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    frame_metrics = parse_frame_log(frame_log, warmup_frames=args.warmup_frames, hitch_ms=args.hitch_ms)
    summaries = parse_log_summaries(log_text)
    wall_fps = (frames_delta / elapsed) if elapsed > 0 and exit_code == 0 else 0.0

    # Parse loaded_frame & final frames if present
    m_loaded = re.search(r"\[state\] loaded frame (\d+)", log_text)
    m_end = re.search(r"\[ee\] stopped after (\d+) frames", log_text)
    loaded_frame = int(m_loaded.group(1)) if m_loaded else None
    stopped_frame = int(m_end.group(1)) if m_end else None

    result = {
        "scene": scene_name,
        "rep": rep,
        "exit_code": exit_code,
        "elapsed_s": round(elapsed, 3),
        "frames_requested": frames_delta,
        "loaded_frame": loaded_frame,
        "stopped_frame": stopped_frame,
        "wall_fps": round(wall_fps, 2),
        "frame_log": frame_metrics,
        "summaries": summaries,
        "profile_top": parse_profile_top(profile_path) if args.profile else [],
        "gpu_profile": parse_gpu_profile(gpu_prof_path) if args.gpu_profile else {},
        "command": cmd,
        "env_overrides": {k: env[k] for k in sorted(env) if k.startswith("PS2_")},
        "log": str(log_path.relative_to(ROOT)) if log_path.is_relative_to(ROOT) else str(log_path),
    }
    (out_dir / f"{tag}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def summarize_scene(scene_name, runs, scale=1, aspect="4:3"):
    ok = [r for r in runs if r["exit_code"] == 0 and r["summaries"]["missing_code_lines"] == 0]
    fps_vals = [r["frame_log"]["avg_fps"] for r in ok if r["frame_log"]] or [r["wall_fps"] for r in ok]
    # Prefer present-thread [perf-summary] when available; emulation-thread frames.log
    # is quantized by SDL's 1024-sample (~21.3 ms) audio callback pacing.
    p50_vals, p95_vals, p99_vals, max_vals, hitches = [], [], [], [], []
    for r in ok:
        ps = r["summaries"].get("perf_summary") or {}
        fl = r.get("frame_log") or {}
        if ps and "p95" in ps:
            p50_vals.append(float(ps.get("p50", 0.0)))
            p95_vals.append(float(ps.get("p95", 0.0)))
            p99_vals.append(float(ps.get("p99", 0.0)))
            max_vals.append(float(ps.get("max", 0.0)))
            hitches.append(int(ps.get("hitches33", 0)))
        elif fl:
            p50_vals.append(float(fl["p50_ms"]))
            p95_vals.append(float(fl["p95_ms"]))
            p99_vals.append(float(fl["p99_ms"]))
            max_vals.append(float(fl["max_ms"]))
            hitches.append(int(r["summaries"].get("log_hitches_33ms", fl["hitch_count"])))
    cpu_vals = [r["frame_log"]["avg_cpu_ms"] for r in ok if r["frame_log"]]
    med_p95 = round(statistics.median(p95_vals), 2) if p95_vals else 0.0
    max_ms = round(max(max_vals), 2) if max_vals else 0.0
    med_hitches = round(statistics.median(hitches), 1) if hitches else 0.0
    ee_events = sum(len(r["summaries"]["ee_live_events"]) for r in ok)
    vu_events = sum(len(r["summaries"]["vu_live_events"]) for r in ok)
    missing = sum(r["summaries"]["missing_code_lines"] for r in runs)
    worst_hitch = max((r["summaries"].get("worst_hitch_ms", 0.0) for r in ok), default=0.0)
    worst_tempo = max((r["summaries"].get("audio_slowest_tempo", 1.0) for r in ok), default=1.0)
    extra_submits = max((r["summaries"].get("gs_extra_submits", 0) for r in ok), default=0)
    status = classify_status(med_p95, max(max_ms, worst_hitch), med_hitches, ee_events, vu_events, worst_tempo, missing)
    return {
        "scene": scene_name,
        "scale": scale,
        "aspect": aspect,
        "status": status,
        "runs_ok": len(ok),
        "runs_total": len(runs),
        "median_fps": round(statistics.median(fps_vals), 2) if fps_vals else 0.0,
        "fps_all": fps_vals,
        "median_p50_ms": round(statistics.median(p50_vals), 2) if p50_vals else 0.0,
        "median_p95_ms": med_p95,
        "median_p99_ms": round(statistics.median(p99_vals), 2) if p99_vals else 0.0,
        "max_ms": max_ms,
        "worst_hitch_ms": worst_hitch,
        "median_cpu_ms": round(statistics.median(cpu_vals), 2) if cpu_vals else 0.0,
        "median_hitches": med_hitches,
        "gs_extra_submits": extra_submits,
        "audio_slowest_tempo": worst_tempo,
        "ee_live_events": ee_events,
        "vu_live_events": vu_events,
        "missing_code": missing,
    }


def main():
    ap = argparse.ArgumentParser(description="Multi-threaded performance benchmark for ps2run")
    ap.add_argument("--suite", default="core", choices=("core", "full"), help="Scene suite (default: core)")
    ap.add_argument("--catalog", default=None, help="JSON scene catalog (overrides --suite)")
    ap.add_argument("--filter", default=None, help="Comma-separated scene IDs or globs to run (e.g. ch1*,boss*)")
    ap.add_argument("--resume", default=None, help="Existing summary JSON to resume from without repeating completed entries")
    ap.add_argument("--scales", default=None, help="Comma-separated PS2_SCALE values to sweep (e.g. 1,3,6)")
    ap.add_argument("--aspect", default=None, help="Comma-separated aspect modes (4:3,16:9,16:9-wide)")
    ap.add_argument("--deep-top", type=int, default=0, help="Re-run top N worst scenes (+ all red) with GPU_BENCH/VU_TIME/IOP_LOAD")
    ap.add_argument("--markdown-out", default=None, help="Write summary Markdown table to this path")
    ap.add_argument("--scene", action="append", help="Scene to run (repeatable)")
    ap.add_argument("--all", action="store_true", help="Run all scenes in selected suite")
    ap.add_argument("--repeat", type=int, default=1, help="Repetitions per scene (default 1)")
    ap.add_argument("--frames", type=int, default=None, help="Override frame delta per scene")
    ap.add_argument("--warmup-frames", type=int, default=30, help="Frames discarded from stats")
    ap.add_argument("--scale", type=int, default=1, help="PS2_SCALE (1-6)")
    ap.add_argument("--backend", default="default", choices=("default", "d3d12", "vulkan"))
    ap.add_argument("--no-limit", action="store_true", help="Set PS2_NO_LIMIT=1")
    ap.add_argument("--headless", action="store_true", help="Run without --window")
    ap.add_argument("--threads", action="store_true", help="Set PS2_THREADS=1 in --headless mode")
    ap.add_argument("--widescreen", action="store_true")
    ap.add_argument("--hud-wide", action="store_true")
    ap.add_argument("--upscale2d", action=argparse.BooleanOptionalAction, default=None)
    ap.add_argument("--ntsc", action="store_true")
    ap.add_argument("--pal", action="store_true")
    ap.add_argument("--profile", action="store_true", help="Enable PS2_PROFILE (emulation thread)")
    ap.add_argument("--gpu-profile", action="store_true", help="Enable PS2_GPU_PROFILE")
    ap.add_argument("--gpu-profile-frames", type=int, default=60, help="Frames sampled by PS2_GPU_PROFILE")
    ap.add_argument("--vu-time", action="store_true", help="Enable PS2_VU_TIME=1")
    ap.add_argument("--iop-load", action="store_true", help="Enable PS2_IOP_LOAD=1")
    ap.add_argument("--queue-stats", action="store_true", help="Enable PS2_QUEUE_STATS=1")
    ap.add_argument("--hitch-ms", type=float, default=33.4, help="Hitch threshold in ms")
    ap.add_argument("--env", action="append", help="Extra KEY=VALUE environment variable")
    ap.add_argument("--exe", default=str(DEFAULT_EXE))
    ap.add_argument("--program", default=str(DEFAULT_PROGRAM))
    ap.add_argument("--disc", default=str(DEFAULT_DISC))
    ap.add_argument("--memcard", default=str(DEFAULT_MEMCARD))
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--out", default="work/perf/run")
    args = ap.parse_args()

    catalog_path = args.catalog or (str(DEFAULT_CATALOG) if args.suite == "full" else None)
    scene_map = load_catalog(catalog_path) if catalog_path else SCENES

    if args.scene:
        for s in args.scene:
            if s not in scene_map:
                raise SystemExit(f"unknown scene {s!r} (available: {', '.join(sorted(scene_map))})")
        scenes = list(args.scene)
    elif args.all or args.suite == "full" or args.catalog or args.filter:
        scenes = list(scene_map.keys())
    else:
        scenes = ["chapter1"]

    if args.filter:
        patterns = [p.strip() for p in args.filter.split(",") if p.strip()]
        scenes = [s for s in scenes if any(fnmatch.fnmatch(s, pat) for pat in patterns)]

    scales = [int(x.strip()) for x in args.scales.split(",") if x.strip()] if args.scales else [args.scale]
    if args.aspect:
        aspects = [x.strip() for x in args.aspect.split(",") if x.strip()]
    else:
        aspects = ["16:9-wide" if (args.widescreen and args.hud_wide) else ("16:9" if args.widescreen else "4:3")]

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    prior_summaries = {}
    all_runs = []
    if args.resume and Path(args.resume).is_file():
        prev = json.loads(Path(args.resume).read_text(encoding="utf-8"))
        for s in prev.get("summary", []):
            prior_summaries[(s["scene"], s.get("scale", 1), s.get("aspect", "4:3"))] = s
        all_runs.extend(prev.get("runs", []))

    exe_path = Path(args.exe).resolve()
    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": host_metadata(),
        "exe": str(exe_path),
        "exe_bytes": exe_path.stat().st_size if exe_path.exists() else 0,
        "exe_mtime": exe_path.stat().st_mtime if exe_path.exists() else 0,
        "suite": args.suite,
        "scales": scales,
        "aspects": aspects,
        "backend": args.backend,
        "no_limit": args.no_limit,
        "headless": args.headless,
        "upscale2d": args.upscale2d,
        "repeat": args.repeat,
        "extra_env": args.env or [],
    }

    summaries = []
    summary_path = Path(args.resume) if args.resume else (out_dir / "summary.json")
    for scale in scales:
        for aspect in aspects:
            args.scale = scale
            args.widescreen = aspect.startswith("16:9")
            args.hud_wide = aspect == "16:9-wide"
            for sname in scenes:
                key = (sname, scale, aspect)
                if key in prior_summaries:
                    print(f"[perf] resume skip {sname} ({scale}x {aspect})", flush=True)
                    summaries.append(prior_summaries[key])
                    continue
                spec = scene_map[sname]
                runs = []
                for rep in range(1, args.repeat + 1):
                    print(f"[perf] {sname} [{scale}x {aspect}] rep {rep}/{args.repeat} ({spec['desc']}) ...", flush=True)
                    res = run_once(f"{sname}-s{scale}-{aspect.replace(':', '')}", spec, args, out_dir, rep)
                    res["scene"] = sname
                    res["scale"] = scale
                    res["aspect"] = aspect
                    runs.append(res)
                    all_runs.append(res)
                    fl = res["frame_log"]
                    if fl:
                        print(
                            f"  -> exit={res['exit_code']} fps={fl['avg_fps']} p50={fl['p50_ms']}ms p95={fl['p95_ms']}ms "
                            f"max={fl['max_ms']}ms hitches={fl['hitch_count']} extra_sub={res['summaries']['gs_extra_submits']}",
                            flush=True,
                        )
                    else:
                        print(
                            f"  -> exit={res['exit_code']} wall_fps={res['wall_fps']} elapsed={res['elapsed_s']}s",
                            flush=True,
                        )
                summaries.append(summarize_scene(sname, runs, scale=scale, aspect=aspect))
                # Persist incrementally so long sweeps never lose progress on interruption.
                summary_path.parent.mkdir(parents=True, exist_ok=True)
                summary_path.write_text(json.dumps({"meta": meta, "summary": summaries, "runs": all_runs}, indent=2) + "\n", encoding="utf-8")

    deep_runs = []
    if args.deep_top > 0 and summaries:
        deep_ids = select_deep_top(summaries, args.deep_top)
        print(f"\n[perf] running deep profile on {len(deep_ids)} scene(s): {', '.join(deep_ids)}", flush=True)
        saved_flags = (args.vu_time, args.iop_load, args.queue_stats, list(args.env or []))
        args.vu_time = True
        args.iop_load = True
        args.queue_stats = True
        args.env = list(saved_flags[3]) + ["PS2_GPU_BENCH=30,5"]
        for sid in deep_ids:
            spec = scene_map[sid]
            res = run_once(f"deep-{sid}", spec, args, out_dir, 1)
            res["scene"] = sid
            deep_runs.append(res)
        args.vu_time, args.iop_load, args.queue_stats, args.env = saved_flags

    report = {"meta": meta, "summary": summaries, "runs": all_runs, "deep_runs": deep_runs}
    summary_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = format_markdown_table(summaries)
    print("\n" + md)
    if args.markdown_out:
        mp = Path(args.markdown_out)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(md, encoding="utf-8")
    print(f"Wrote {summary_path}")
    return 0 if all(s["runs_ok"] == s["runs_total"] and s["missing_code"] == 0 for s in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
