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
    hitch_lines = 0
    missing_code = 0
    spin_lines = []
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
        elif line.startswith("[vu-live"):
            if "] loaded " not in line and "] compiling vector programs" not in line:
                vu_live_lines.append(line)
        elif line.startswith("[hitch]"):
            hitch_lines += 1
        elif line.startswith("[spin]"):
            spin_lines.append(line)
        if "missing code" in line or "no translated code" in line:
            missing_code += 1
    return {
        "vu_time_summary": vu_summary,
        "vu_time_top": vu_top[:10],
        "iop_load": load_lines[-5:],
        "queue_stats": queue_lines[-6:],
        "ee_live_events": ee_live_lines,
        "vu_live_events": vu_live_lines,
        "log_hitch_lines": hitch_lines,
        "missing_code_lines": missing_code,
        "spin_lines": spin_lines,
    }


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


def summarize_scene(scene_name, runs):
    ok = [r for r in runs if r["exit_code"] == 0 and r["summaries"]["missing_code_lines"] == 0]
    fps_vals = [r["frame_log"]["avg_fps"] for r in ok if r["frame_log"]] or [r["wall_fps"] for r in ok]
    p50_vals = [r["frame_log"]["p50_ms"] for r in ok if r["frame_log"]]
    p95_vals = [r["frame_log"]["p95_ms"] for r in ok if r["frame_log"]]
    p99_vals = [r["frame_log"]["p99_ms"] for r in ok if r["frame_log"]]
    cpu_vals = [r["frame_log"]["avg_cpu_ms"] for r in ok if r["frame_log"]]
    hitches = [r["frame_log"]["hitch_count"] for r in ok if r["frame_log"]]
    return {
        "scene": scene_name,
        "runs_ok": len(ok),
        "runs_total": len(runs),
        "median_fps": round(statistics.median(fps_vals), 2) if fps_vals else 0.0,
        "fps_all": fps_vals,
        "median_p50_ms": round(statistics.median(p50_vals), 2) if p50_vals else 0.0,
        "median_p95_ms": round(statistics.median(p95_vals), 2) if p95_vals else 0.0,
        "median_p99_ms": round(statistics.median(p99_vals), 2) if p99_vals else 0.0,
        "median_cpu_ms": round(statistics.median(cpu_vals), 2) if cpu_vals else 0.0,
        "median_hitches": round(statistics.median(hitches), 1) if hitches else 0.0,
        "ee_live_events": sum(len(r["summaries"]["ee_live_events"]) for r in ok),
        "vu_live_events": sum(len(r["summaries"]["vu_live_events"]) for r in ok),
        "missing_code": sum(r["summaries"]["missing_code_lines"] for r in runs),
    }


def main():
    ap = argparse.ArgumentParser(description="Multi-threaded performance benchmark for ps2run")
    ap.add_argument("--scene", action="append", choices=sorted(SCENES), help="Scene to run (repeatable)")
    ap.add_argument("--all", action="store_true", help="Run all built-in scenes")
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

    scenes = list(SCENES.keys()) if args.all else (args.scene or ["chapter1"])
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    exe_path = Path(args.exe).resolve()
    meta = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": host_metadata(),
        "exe": str(exe_path),
        "exe_bytes": exe_path.stat().st_size if exe_path.exists() else 0,
        "exe_mtime": exe_path.stat().st_mtime if exe_path.exists() else 0,
        "scale": args.scale,
        "backend": args.backend,
        "no_limit": args.no_limit,
        "headless": args.headless,
        "upscale2d": args.upscale2d,
        "widescreen": args.widescreen,
        "hud_wide": args.hud_wide,
        "repeat": args.repeat,
        "extra_env": args.env or [],
    }

    summaries = []
    all_runs = []
    for sname in scenes:
        spec = SCENES[sname]
        runs = []
        for rep in range(1, args.repeat + 1):
            print(f"[perf] {sname} rep {rep}/{args.repeat} ({spec['desc']}) ...", flush=True)
            res = run_once(sname, spec, args, out_dir, rep)
            runs.append(res)
            all_runs.append(res)
            fl = res["frame_log"]
            if fl:
                print(
                    f"  -> exit={res['exit_code']} wall_fps={res['wall_fps']} "
                    f"frame_fps={fl['avg_fps']} p50={fl['p50_ms']}ms p95={fl['p95_ms']}ms "
                    f"p99={fl['p99_ms']}ms cpu={fl['avg_cpu_ms']}ms hitches={fl['hitch_count']}",
                    flush=True,
                )
            else:
                print(
                    f"  -> exit={res['exit_code']} wall_fps={res['wall_fps']} elapsed={res['elapsed_s']}s",
                    flush=True,
                )
        summaries.append(summarize_scene(sname, runs))

    report = {"meta": meta, "summary": summaries, "runs": all_runs}
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print("\n| Scene | OK | Median FPS | p50 ms | p95 ms | p99 ms | CPU ms/f | Hitches | ee-live | vu-live |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for s in summaries:
        print(
            f"| {s['scene']} | {s['runs_ok']}/{s['runs_total']} | {s['median_fps']:.2f} | "
            f"{s['median_p50_ms']:.2f} | {s['median_p95_ms']:.2f} | {s['median_p99_ms']:.2f} | "
            f"{s['median_cpu_ms']:.2f} | {s['median_hitches']:.1f} | {s['ee_live_events']} | {s['vu_live_events']} |"
        )
    print(f"\nWrote {summary_path}")
    return 0 if all(s["runs_ok"] == s["runs_total"] and s["missing_code"] == 0 for s in summaries) else 1


if __name__ == "__main__":
    raise SystemExit(main())
