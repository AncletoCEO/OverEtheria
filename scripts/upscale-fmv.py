#!/usr/bin/env python3
"""Optional, resumable HD FMV upscaling pipeline for Sword of Etheria (Option A).

This script is strictly opt-in and is NOT called by prepare-game.{ps1,sh}.
It scans <disc>/MOVIE/**/*.PSS, estimates disk/time cost, and writes upscaled
videos (default: MP4/H.264) into a user data directory outside this repository.

Usage examples:
  python scripts/upscale-fmv.py --disc work/game/disc --dry-run
  python scripts/upscale-fmv.py --disc work/game/disc --only TITLE.PSS --out "%LOCALAPPDATA%/OverEtheria/hd-movies"
  python scripts/upscale-fmv.py --disc work/game/disc --resume --out "%LOCALAPPDATA%/OverEtheria/hd-movies"

Requirements:
  - Inventory and --dry-run work with pure Python (no external tools).
  - Actual upscaling requires ffmpeg (and optionally realesrgan-ncnn-vulkan for AI upscaling).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Optional, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST_NAME = "hd-movies-manifest.json"
MANIFEST_SCHEMA = 1

# MPEG-2 frame_rate_code lookup (ISO/IEC 13818-2 table 6-4)
FRAME_RATES: Dict[int, float] = {
    1: 24000.0 / 1001.0,
    2: 24.0,
    3: 25.0,
    4: 30000.0 / 1001.0,
    5: 30.0,
    6: 50.0,
    7: 60000.0 / 1001.0,
    8: 60.0,
}

# Approximate MB/s throughput used for upfront estimates when no prior run is recorded.
ESTIMATE_MB_PER_MIN_FFMPEG = 180.0
ESTIMATE_MB_PER_MIN_REALESRGAN = 14.0
ESTIMATE_SIZE_MULTIPLIER_PER_SCALE = 0.32  # H.264/HEVC vs MPEG-2 PSS at ~2x scale


def default_output_dir() -> pathlib.Path:
    """Return a user data directory outside the repository."""
    if os.name == "nt":
        base = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData" / "Local")
    else:
        base = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local" / "share")
    return base / "OverEtheria" / "hd-movies"


def is_within_repo(path: pathlib.Path) -> bool:
    try:
        path.resolve().relative_to(REPO_ROOT.resolve())
        return True
    except ValueError:
        return False


def parse_mpeg2_header(data: bytes) -> Optional[Dict[str, object]]:
    """Find the first MPEG-2 sequence header (00 00 01 B3) in raw bytes."""
    sig = b"\x00\x00\x01\xb3"
    idx = data.find(sig)
    if idx < 0 or idx + 12 > len(data):
        return None
    b4, b5, b6, b7 = data[idx + 4], data[idx + 5], data[idx + 6], data[idx + 7]
    width = (b4 << 4) | (b5 >> 4)
    height = ((b5 & 0x0F) << 8) | b6
    ar_code = b7 >> 4
    fr_code = b7 & 0x0F
    if width == 0 or height == 0:
        return None
    return {
        "width": width,
        "height": height,
        "aspect_code": ar_code,
        "frame_rate_code": fr_code,
        "fps": round(FRAME_RATES.get(fr_code, 0.0), 3),
    }


def probe_pss_header(path: pathlib.Path, read_bytes: int = 262144) -> Optional[Dict[str, object]]:
    with path.open("rb") as f:
        return parse_mpeg2_header(f.read(read_bytes))


def partial_sha256(path: pathlib.Path, chunk_bytes: int = 1024 * 1024) -> str:
    """Fast deterministic fingerprint (file size + first 1 MiB)."""
    h = hashlib.sha256()
    size = path.stat().st_size
    h.update(str(size).encode("ascii"))
    h.update(b":")
    with path.open("rb") as f:
        h.update(f.read(chunk_bytes))
    return h.hexdigest()


def discover_pss_files(disc_dir: pathlib.Path, only: Optional[List[str]] = None) -> List[pathlib.Path]:
    """Return sorted .PSS files under <disc_dir>/MOVIE (case-insensitive)."""
    movie_dir = None
    if disc_dir.is_dir():
        for entry in disc_dir.iterdir():
            if entry.is_dir() and entry.name.lower() == "movie":
                movie_dir = entry
                break
    if movie_dir is None:
        return []
    files = sorted(
        (p for p in movie_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".pss"),
        key=lambda p: p.relative_to(disc_dir).as_posix().lower(),
    )
    if not only:
        return files
    needles = [s.lower() for s in only]
    return [p for p in files if any(n in p.relative_to(disc_dir).as_posix().lower() for n in needles)]


def detect_tools(ffmpeg_dir: Optional[pathlib.Path] = None) -> Dict[str, Optional[str]]:
    def find(name: str) -> Optional[str]:
        if ffmpeg_dir:
            ext = ".exe" if os.name == "nt" else ""
            for cand in (ffmpeg_dir / f"{name}{ext}", ffmpeg_dir / "bin" / f"{name}{ext}"):
                if cand.is_file():
                    return str(cand)
        return shutil.which(name)

    return {
        "ffmpeg": find("ffmpeg"),
        "ffprobe": find("ffprobe"),
        "realesrgan": find("realesrgan-ncnn-vulkan"),
    }


def choose_encoder(requested: str, tools: Dict[str, Optional[str]]) -> Tuple[Optional[str], Optional[str]]:
    """Return (chosen_encoder, error_message)."""
    has_ffmpeg = bool(tools.get("ffmpeg"))
    has_esrgan = bool(tools.get("realesrgan"))
    if requested == "realesrgan":
        if not has_esrgan:
            return None, "realesrgan-ncnn-vulkan not found in PATH"
        if not has_ffmpeg:
            return None, "ffmpeg is required alongside realesrgan-ncnn-vulkan for muxing/encoding"
        return "realesrgan", None
    if requested == "ffmpeg":
        if not has_ffmpeg:
            return None, "ffmpeg not found in PATH"
        return "ffmpeg", None
    # auto
    if has_esrgan and has_ffmpeg:
        return "realesrgan", None
    if has_ffmpeg:
        return "ffmpeg", None
    return None, "neither ffmpeg nor realesrgan-ncnn-vulkan found in PATH"


def estimate_pack(files: List[pathlib.Path], scale: int, encoder: Optional[str]) -> Dict[str, object]:
    total_bytes = sum(p.stat().st_size for p in files)
    total_mb = total_bytes / (1024.0 * 1024.0)
    est_out_mb = total_mb * max(1.0, float(scale) * ESTIMATE_SIZE_MULTIPLIER_PER_SCALE)
    rate = ESTIMATE_MB_PER_MIN_REALESRGAN if encoder == "realesrgan" else ESTIMATE_MB_PER_MIN_FFMPEG
    est_minutes = total_mb / rate if rate > 0 else 0.0
    return {
        "count": len(files),
        "input_mb": round(total_mb, 2),
        "estimated_output_mb": round(est_out_mb, 2),
        "estimated_minutes": round(est_minutes, 1),
        "encoder_assumption": encoder or "ffmpeg",
    }


def output_relpath(rel_pss: str, ext: str = ".mp4") -> str:
    p = pathlib.PurePosixPath(rel_pss.replace("\\", "/"))
    return str(p.with_suffix(ext))


def load_manifest(path: pathlib.Path) -> Dict[str, object]:
    if not path.is_file():
        return {"schema": MANIFEST_SCHEMA, "files": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("files"), dict):
            return {"schema": MANIFEST_SCHEMA, "files": {}}
        return data
    except (OSError, json.JSONDecodeError):
        return {"schema": MANIFEST_SCHEMA, "files": {}}


def save_manifest(path: pathlib.Path, manifest: Dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def probe_qsv(ffmpeg: Optional[str]) -> bool:
    """Return True if Intel QuickSync h264_qsv works on this machine."""
    if not ffmpeg:
        return False
    try:
        res = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=black:s=128x128:d=0.04",
             "-frames:v", "1", "-c:v", "h264_qsv", "-f", "null", "-"],
            capture_output=True,
            timeout=10,
        )
        return res.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def choose_hw_encoder(requested: str, ffmpeg: Optional[str]) -> str:
    """Return 'qsv' or 'cpu' for ffmpeg video encoding."""
    if requested == "cpu":
        return "cpu"
    if requested == "qsv":
        return "qsv" if probe_qsv(ffmpeg) else "cpu"
    return "qsv" if probe_qsv(ffmpeg) else "cpu"


def build_filter_chain(scale: int, width: int, height: int, filter_preset: str = "fast") -> str:
    target_w = max(2, (width * scale) & ~1)
    target_h = max(2, (height * scale) & ~1)
    if filter_preset == "anime":
        return f"deblock=filter=strong:block=4:alpha=0.14:beta=0.07,hqdn3d=1.5:1.5:3:3,scale={target_w}:{target_h}:flags=lanczos+accurate_rnd,cas=0.50"
    return f"deblock=filter=weak:block=4,scale={target_w}:{target_h}:flags=lanczos+accurate_rnd,unsharp=3:3:0.35:3:3:0.0"


def build_ffmpeg_cmd(
    ffmpeg: str,
    src: pathlib.Path,
    dst: pathlib.Path,
    scale: int,
    width: int,
    height: int,
    crf: int = 16,
    preset: str = "medium",
    hw: str = "cpu",
    filter_preset: str = "anime",
) -> List[str]:
    """Build an ffmpeg command using deblock + Lanczos scaling + sharpening (CPU libx264 or Intel QSV)."""
    vf = build_filter_chain(scale, width, height, filter_preset)
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "warning", "-i", str(src)]
    if hw == "qsv":
        cmd += ["-vf", vf + ",format=nv12", "-c:v", "h264_qsv", "-global_quality", str(max(16, crf))]
    else:
        cmd += ["-vf", vf, "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]
    cmd += ["-movflags", "+faststart", "-an", str(dst)]
    return cmd


def run_realesrgan_job(
    ffmpeg: str,
    realesrgan: str,
    src: pathlib.Path,
    dst: pathlib.Path,
    scale: int,
    width: int,
    height: int,
    fps: float,
    crf: int,
    preset: str,
    model: str = "realesr-animevideov3",
) -> None:
    """Extract frames with ffmpeg, upscale with realesrgan-ncnn-vulkan, and re-encode video-only MP4."""
    esrgan_scale = 4 if model == "realesrgan-x4plus-anime" else max(2, min(4, scale))
    if abs(fps - 29.97) < 0.02:
        rate = "30000/1001"
    elif abs(fps - 23.976) < 0.02:
        rate = "24000/1001"
    else:
        rate = f"{fps:.3f}" if fps > 0 else "30000/1001"
    target_w = max(2, (width * scale) & ~1)
    target_h = max(2, (height * scale) & ~1)
    # Use output directory (real disk) instead of /tmp, which is often RAM-backed tmpfs on Linux/Arch.
    with tempfile.TemporaryDirectory(prefix=".oe-hd-fmv-", dir=str(dst.parent)) as tmp:
        tmp_dir = pathlib.Path(tmp)
        in_dir = tmp_dir / "in"
        out_dir = tmp_dir / "out"
        in_dir.mkdir()
        out_dir.mkdir()
        subprocess.run(
            [ffmpeg, "-y", "-hide_banner", "-loglevel", "warning", "-i", str(src), "-q:v", "2", str(in_dir / "f_%06d.png")],
            check=True,
        )
        subprocess.run(
            [realesrgan, "-i", str(in_dir), "-o", str(out_dir), "-s", str(esrgan_scale), "-n", model, "-f", "png"],
            check=True,
        )
        enc_cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "warning",
            "-framerate", rate,
            "-i", str(out_dir / "f_%06d.png"),
        ]
        if esrgan_scale != scale:
            enc_cmd += ["-vf", f"scale={target_w}:{target_h}:flags=lanczos+accurate_rnd"]
        enc_cmd += [
            "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
            str(dst),
        ]
        subprocess.run(enc_cmd, check=True)


def plan_jobs(
    disc_dir: pathlib.Path,
    out_dir: pathlib.Path,
    files: List[pathlib.Path],
    manifest: Dict[str, object],
    scale: int,
    resume: bool,
) -> List[Dict[str, object]]:
    prev_files = manifest.get("files", {})
    if not isinstance(prev_files, dict):
        prev_files = {}
    jobs: List[Dict[str, object]] = []
    for p in files:
        rel = p.relative_to(disc_dir).as_posix()
        rel_out = output_relpath(rel)
        dst = out_dir / rel_out
        sig = partial_sha256(p)
        hdr = probe_pss_header(p) or {"width": 512, "height": 448, "fps": 29.97}
        prev = prev_files.get(rel)
        skip = (
            resume
            and isinstance(prev, dict)
            and prev.get("status") == "done"
            and prev.get("sha256_head") == sig
            and prev.get("scale") == scale
            and dst.is_file()
            and dst.stat().st_size > 0
        )
        jobs.append(
            {
                "rel": rel,
                "src": p,
                "rel_out": rel_out,
                "dst": dst,
                "size": p.stat().st_size,
                "sha256_head": sig,
                "width": int(hdr["width"]),
                "height": int(hdr["height"]),
                "fps": float(hdr["fps"]),
                "skip": skip,
            }
        )
    return jobs


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Opt-in HD FMV pack builder for Sword of Etheria.")
    parser.add_argument("--disc", type=pathlib.Path, required=True, help="Extracted disc folder containing MOVIE/")
    parser.add_argument("--out", type=pathlib.Path, default=default_output_dir(), help="Output directory outside repo")
    parser.add_argument("--only", action="append", help="Filter substring (e.g. TITLE.PSS); repeatable")
    parser.add_argument("--scale", type=int, default=2, choices=[2, 3, 4], help="Upscale multiplier (default: 2)")
    parser.add_argument("--encoder", choices=["auto", "realesrgan", "ffmpeg"], default="auto", help="Upscaler backend")
    parser.add_argument("--model", default="realesr-animevideov3", help="Real-ESRGAN model name (default: realesr-animevideov3)")
    parser.add_argument("--hw", choices=["auto", "qsv", "cpu"], default="auto", help="ffmpeg video encoder acceleration (default: auto)")
    parser.add_argument("--filter", dest="filter_preset", choices=["fast", "anime"], default="anime", help="ffmpeg deblock/sharpen preset (default: anime)")
    parser.add_argument("--crf", type=int, default=16, help="libx264/QSV quality (lower = sharper, default: 16)")
    parser.add_argument("--preset", default="medium", help="libx264 preset (default: medium)")
    parser.add_argument("--resume", action="store_true", help="Skip videos already completed in manifest")
    parser.add_argument("--dry-run", action="store_true", help="Inspect inventory and print estimates only")
    parser.add_argument("--manifest", type=pathlib.Path, help="Custom manifest JSON path (default: <out>/hd-movies-manifest.json)")
    parser.add_argument("--ffmpeg-dir", type=pathlib.Path, help="Optional directory containing ffmpeg/ffprobe binaries")
    parser.add_argument("--allow-repo-output", action="store_true", help="Bypass safeguard against writing inside git repo")
    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    disc_dir = args.disc.resolve()
    out_dir = args.out.resolve()
    manifest_path = (args.manifest or (out_dir / MANIFEST_NAME)).resolve()

    if not args.dry_run and not args.allow_repo_output and is_within_repo(out_dir):
        print(
            f"[upscale-fmv] ERROR: refusing to write HD videos inside repository ({out_dir}). "
            "Use a user data directory or --allow-repo-output.",
            file=sys.stderr,
        )
        return 2

    files = discover_pss_files(disc_dir, args.only)
    if not files:
        print(f"[upscale-fmv] No .PSS files found under {disc_dir}/MOVIE", file=sys.stderr)
        return 1

    tools = detect_tools(args.ffmpeg_dir)
    chosen, tool_err = choose_encoder(args.encoder, tools)
    est = estimate_pack(files, args.scale, chosen)
    manifest = load_manifest(manifest_path)
    jobs = plan_jobs(disc_dir, out_dir, files, manifest, args.scale, args.resume)
    pending = [j for j in jobs if not j["skip"]]

    print(
        f"[upscale-fmv] Found {est['count']} .PSS file(s), {est['input_mb']:.1f} MiB total "
        f"(scale {args.scale}x, est. output ~{est['estimated_output_mb']:.1f} MiB, "
        f"est. time ~{est['estimated_minutes']:.1f} min via {est['encoder_assumption']})."
    )
    print(f"[upscale-fmv] Output: {out_dir}")
    print(
        f"[upscale-fmv] Tools: ffmpeg={'yes' if tools['ffmpeg'] else 'MISSING'}, "
        f"ffprobe={'yes' if tools['ffprobe'] else 'missing'}, "
        f"realesrgan-ncnn-vulkan={'yes' if tools['realesrgan'] else 'missing'}"
    )
    print(f"[upscale-fmv] Jobs: {len(pending)} pending, {len(jobs) - len(pending)} skipped (resume={args.resume})")

    if args.dry_run:
        for j in jobs[:12]:
            state = "SKIP" if j["skip"] else "TODO"
            print(
                f"  [{state}] {j['rel']}  {j['width']}x{j['height']}@{j['fps']}fps  "
                f"{j['size'] / (1024 * 1024):.1f} MiB -> {j['rel_out']}"
            )
        if len(jobs) > 12:
            print(f"  ... ({len(jobs) - 12} more)")
        return 0

    if not chosen:
        print(f"[upscale-fmv] ERROR: {tool_err}. Install ffmpeg (and optionally realesrgan-ncnn-vulkan) and re-run.", file=sys.stderr)
        return 3

    chosen_hw = "cpu" if args.dry_run or chosen != "ffmpeg" else choose_hw_encoder(args.hw, tools.get("ffmpeg"))
    manifest["schema"] = MANIFEST_SCHEMA
    manifest["source_disc"] = str(disc_dir)
    manifest["out_dir"] = str(out_dir)
    manifest["scale"] = args.scale
    manifest["encoder"] = chosen
    manifest["hw"] = chosen_hw
    manifest["filter"] = args.filter_preset
    print(f"[upscale-fmv] Encoding via {chosen} (hw={chosen_hw}, filter={args.filter_preset})")
    manifest_files = manifest.setdefault("files", {})
    assert isinstance(manifest_files, dict)

    failures = 0
    for idx, job in enumerate(pending, 1):
        src = job["src"]
        dst = job["dst"]
        assert isinstance(src, pathlib.Path) and isinstance(dst, pathlib.Path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp_dst = dst.with_suffix(".partial.mp4")
        t0 = time.monotonic()
        print(f"[upscale-fmv] ({idx}/{len(pending)}) {job['rel']} -> {job['rel_out']} ({chosen}) ...", flush=True)
        try:
            if chosen == "realesrgan":
                assert tools["ffmpeg"] and tools["realesrgan"]
                run_realesrgan_job(tools["ffmpeg"], tools["realesrgan"], src, tmp_dst, args.scale,
                                   int(job["width"]), int(job["height"]), float(job["fps"]), args.crf, args.preset, args.model)
            else:
                assert tools["ffmpeg"]
                cmd = build_ffmpeg_cmd(tools["ffmpeg"], src, tmp_dst, args.scale, int(job["width"]), int(job["height"]),
                                       args.crf, args.preset, chosen_hw, args.filter_preset)
                subprocess.run(cmd, check=True)
            tmp_dst.replace(dst)
            elapsed = round(time.monotonic() - t0, 2)
            manifest_files[str(job["rel"])] = {
                "status": "done",
                "scale": args.scale,
                "encoder": chosen,
                "size": int(job["size"]),
                "sha256_head": str(job["sha256_head"]),
                "width": int(job["width"]),
                "height": int(job["height"]),
                "fps": float(job["fps"]),
                "out_path": str(job["rel_out"]),
                "out_bytes": dst.stat().st_size,
                "elapsed_s": elapsed,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            }
            save_manifest(manifest_path, manifest)
        except Exception as exc:
            failures += 1
            if tmp_dst.exists():
                tmp_dst.unlink(missing_ok=True)
            manifest_files[str(job["rel"])] = {
                "status": "error",
                "error": str(exc),
                "scale": args.scale,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            }
            save_manifest(manifest_path, manifest)
            print(f"[upscale-fmv] ERROR on {job['rel']}: {exc}", file=sys.stderr)

    print(f"[upscale-fmv] Done. Completed={len(pending) - failures}, failed={failures}, manifest={manifest_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
