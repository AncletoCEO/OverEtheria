#!/usr/bin/env python3
"""Generate and benchmark multiple non-destructive FMV upscaling presets for visual comparison.

Designed after discarding Real-ESRGAN (which strips fine text/detail): compares fast CPU
and GPU (Vulkan libplacebo) ffmpeg filter chains on a short clip of any .PSS file so you
can visually inspect every output MP4 and pick the sharpest/cleanest preset for your screen.

Usage examples (Linux / Windows):
  python3 scripts/compare-fmv-upscalers.py --pss ~/.local/share/OverEtheria/game/disc/MOVIE/03/TITLE.PSS --start 40 --duration 12 --out /tmp/fmv-compare
  python3 scripts/compare-fmv-upscalers.py --pss work/game/disc/MOVIE/03/TITLE.PSS --start 40 --duration 6 --out work/fmv-compare --ffmpeg-dir "C:/.../ffmpeg/bin"
  python3 scripts/compare-fmv-upscalers.py --pss ... --shader /path/to/SSimSuperRes.glsl --out /tmp/fmv-compare
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
from typing import Dict, List, Optional


PRESET_DESCRIPTIONS: Dict[str, str] = {
    "0_old_anime": "Previous v1.0.3 preset (deblock block=4 + hqdn3d + lanczos + cas=0.50) [2x reference]",
    "1_zscale_spline_cas": "Fast CPU: weak 8x8 deblock + zscale spline36 + cas=0.35 [2x, max detail/text fidelity]",
    "2_s8_spline_cas": "Balanced CPU: strong 8x8 deblock (alpha=0.10) + zscale spline36 + cas=0.45 [2x, clean blocks]",
    "3_placebo_ewa_deband": "GPU Vulkan: strong 8x8 deblock + libplacebo ewa_lanczossharp + antiringing + deband + cas=0.35 [2x]",
    "4_ata_s8_placebo_ewa4": "GPU Vulkan HQ: strong 8x8 deblock + temporal atadenoise + libplacebo ewa_lanczos4sharpest + deband + cas=0.30 [2x]",
    "5_placebo_ewa_3x": "GPU Vulkan 3x: strong 8x8 deblock + libplacebo ewa_lanczossharp + deband + cas=0.35 [3x, >1080p height]",
}


def find_tool(name: str, ffmpeg_dir: Optional[pathlib.Path]) -> Optional[str]:
    if ffmpeg_dir:
        ext = ".exe" if os.name == "nt" else ""
        for cand in (ffmpeg_dir / f"{name}{ext}", ffmpeg_dir / "bin" / f"{name}{ext}"):
            if cand.is_file():
                return str(cand)
    return shutil.which(name)


def probe_size(ffprobe: Optional[str], ffmpeg: str, pss: pathlib.Path) -> tuple[int, int]:
    if ffprobe:
        res = subprocess.run(
            [
                ffprobe, "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", str(pss),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        txt = res.stdout.strip()
        if "x" in txt:
            parts = txt.split("x")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                return int(parts[0]), int(parts[1])
    # Fallback header scan if ffprobe is absent
    data = pss.read_bytes()[:262144]
    idx = data.find(b"\x00\x00\x01\xb3")
    if idx >= 0 and idx + 8 <= len(data):
        b4, b5, b6 = data[idx + 4], data[idx + 5], data[idx + 6]
        w = (b4 << 4) | (b5 >> 4)
        h = ((b5 & 0x0F) << 8) | b6
        if w > 0 and h > 0:
            return w, h
    return 512, 448


def build_presets(w: int, h: int, shader: Optional[pathlib.Path]) -> Dict[str, str]:
    w2, h2 = max(2, (w * 2) & ~1), max(2, (h * 2) & ~1)
    w3, h3 = max(2, (w * 3) & ~1), max(2, (h * 3) & ~1)
    presets: Dict[str, str] = {
        "0_old_anime": (
            f"deblock=filter=strong:block=4:alpha=0.14:beta=0.07,"
            f"hqdn3d=1.5:1.5:3:3,scale={w2}:{h2}:flags=lanczos+accurate_rnd,cas=0.50"
        ),
        "1_zscale_spline_cas": (
            f"deblock=filter=weak:block=8:alpha=0.04:beta=0.04,"
            f"zscale={w2}:{h2}:filter=spline36,cas=0.35"
        ),
        "2_s8_spline_cas": (
            f"deblock=filter=strong:block=8:alpha=0.10:beta=0.06,"
            f"zscale={w2}:{h2}:filter=spline36,cas=0.45"
        ),
        "3_placebo_ewa_deband": (
            f"deblock=filter=strong:block=8:alpha=0.10:beta=0.06,"
            f"libplacebo=w={w2}:h={h2}:upscaler=ewa_lanczossharp:antiringing=0.7:"
            f"deband=1:deband_threshold=3.0:deband_radius=12:deband_grain=2,cas=0.35"
        ),
        "4_ata_s8_placebo_ewa4": (
            f"deblock=filter=strong:block=8:alpha=0.12:beta=0.06,"
            f"atadenoise=0a=0.02:0b=0.04:1a=0.02:1b=0.04:2a=0.02:2b=0.04,"
            f"libplacebo=w={w2}:h={h2}:upscaler=ewa_lanczos4sharpest:antiringing=0.7:"
            f"deband=1:deband_threshold=3.5:deband_radius=14,cas=0.30"
        ),
        "5_placebo_ewa_3x": (
            f"deblock=filter=strong:block=8:alpha=0.10:beta=0.06,"
            f"libplacebo=w={w3}:h={h3}:upscaler=ewa_lanczossharp:antiringing=0.7:"
            f"deband=1:deband_threshold=3.0:deband_radius=12:deband_grain=2,cas=0.35"
        ),
    }
    if shader:
        shader_posix = shader.resolve().as_posix().replace(":", "\\:")
        presets["6_custom_shader"] = (
            f"deblock=filter=strong:block=8:alpha=0.10:beta=0.06,"
            f"libplacebo=w={w2}:h={h2}:upscaler=ewa_lanczossharp:antiringing=0.7:"
            f"custom_shader_path='{shader_posix}',cas=0.25"
        )
    return presets


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate side-by-side MP4 samples for FMV upscaler presets.")
    p.add_argument("--pss", type=pathlib.Path, help="Source .PSS movie file")
    p.add_argument("--out", type=pathlib.Path, help="Output directory for sample MP4s (keep outside repo)")
    p.add_argument("--start", type=float, default=40.0, help="Clip start time in seconds (default: 40)")
    p.add_argument("--duration", type=float, default=10.0, help="Clip duration in seconds (default: 10)")
    p.add_argument("--crf", type=int, default=15, help="libx264 CRF quality (default: 15)")
    p.add_argument("--only", action="append", help="Only run matching preset name(s)")
    p.add_argument("--shader", type=pathlib.Path, help="Optional mpv .glsl/.hook shader for libplacebo (6_custom_shader)")
    p.add_argument("--ffmpeg-dir", type=pathlib.Path, help="Optional directory containing ffmpeg/ffprobe")
    p.add_argument("--list", action="store_true", help="List available presets and exit")
    return p.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if args.list:
        for k, desc in PRESET_DESCRIPTIONS.items():
            print(f"  {k:24s} {desc}")
        return 0
    if not args.pss or not args.out:
        print("[compare-fmv] ERROR: --pss and --out are required unless --list is used.", file=sys.stderr)
        return 2

    ffmpeg = find_tool("ffmpeg", args.ffmpeg_dir)
    ffprobe = find_tool("ffprobe", args.ffmpeg_dir)
    if not ffmpeg:
        print("[compare-fmv] ERROR: ffmpeg not found in PATH (or --ffmpeg-dir).", file=sys.stderr)
        return 2
    if not args.pss.is_file():
        print(f"[compare-fmv] ERROR: .PSS file not found: {args.pss}", file=sys.stderr)
        return 2
    if args.shader and not args.shader.is_file():
        print(f"[compare-fmv] ERROR: shader not found: {args.shader}", file=sys.stderr)
        return 2

    w, h = probe_size(ffprobe, ffmpeg, args.pss)
    presets = build_presets(w, h, args.shader)
    if args.only:
        needles = [s.lower() for s in args.only]
        presets = {k: v for k, v in presets.items() if any(n in k.lower() for n in needles)}
    if not presets:
        print("[compare-fmv] ERROR: no presets matched --only.", file=sys.stderr)
        return 2

    out_dir = args.out.resolve()
    frames_dir = out_dir / "frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir.mkdir(parents=True, exist_ok=True)

    print(f"[compare-fmv] Source: {args.pss} ({w}x{h}), clip ss={args.start}s dur={args.duration}s")
    results: List[Dict[str, object]] = []

    for name, vf in presets.items():
        mp4 = out_dir / f"{name}.mp4"
        png = frames_dir / f"{name}.png"
        t0 = time.monotonic()
        # Keep original audio so playback in mpv/VLC feels identical across candidates.
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "warning",
            "-ss", str(args.start), "-t", str(args.duration),
            "-i", str(args.pss),
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(args.crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "192k",
            str(mp4),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = round(time.monotonic() - t0, 2)
        if res.returncode != 0:
            print(f"  [FAIL] {name}: {res.stderr.strip()}")
            results.append({"preset": name, "ok": False, "elapsed_s": elapsed, "error": res.stderr.strip()})
            continue

        # Capture a representative still near the midpoint for pixel metrics / zoom inspection.
        mid = max(0.5, args.duration * 0.45)
        subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", str(mid), "-i", str(mp4),
             "-frames:v", "1", "-update", "1", str(png)],
            check=False,
        )
        size_mb = round(mp4.stat().st_size / (1024 * 1024), 2)
        print(f"  [OK]   {name:24s} {elapsed:5.2f}s  {size_mb:5.2f} MiB -> {mp4.name}")
        results.append({"preset": name, "ok": True, "elapsed_s": elapsed, "size_mb": size_mb, "mp4": str(mp4), "png": str(png)})

    summary = out_dir / "compare-summary.json"
    summary.write_text(json.dumps({"source": str(args.pss), "width": w, "height": h, "results": results}, indent=2) + "\n", encoding="utf-8")
    print(f"[compare-fmv] Wrote {summary}")
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
