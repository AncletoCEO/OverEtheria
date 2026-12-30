#!/usr/bin/env python3
"""Optional, resumable HD texture upscaling pipeline for 2D asset textures.

The runtime's PS2_DUMP_TEXTURES_DIR exports clean 2D asset textures as
<hash16>_<w>x<h>.png. This script upscales them into the user's local
hd-textures folder (PS2_HD_TEXTURES_DIR), never inside this repository and
never called by prepare-game.{ps1,sh}.

Usage examples:
  python scripts/upscale-textures.py --input work/dumped-textures --dry-run
  python scripts/upscale-textures.py --input work/dumped-textures --resume
  python scripts/upscale-textures.py --input work/dumped-textures --engine ffmpeg --factor 2

Engines:
  - span-ncnn-vulkan with 2x_AniSD_G6i1_SPAN_215K (1 pass = 2x, 2 passes = 4x);
  - ffmpeg (lanczos+accurate_rnd) as fallback when span is not installed.
Both then fit the result into the 1080p cap (default 1440x1080) preserving
the source aspect ratio.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Optional, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST_NAME = "hd-textures-manifest.json"
MANIFEST_SCHEMA = 1
TEXTURE_NAME = re.compile(r"^([0-9a-fA-F]{16})_(\d+)x(\d+)\.png$")
DEFAULT_SPAN_MODEL = "2x_AniSD_G6i1_SPAN_215K"


def default_output_dir() -> pathlib.Path:
    """Return the user's local hd-textures directory outside the repository."""
    if os.name == "nt":
        base = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData" / "Local")
    else:
        base = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local" / "share")
    return base / "OverEtheria" / "hd-textures"


def is_within_repo(path: pathlib.Path) -> bool:
    try:
        path.resolve().relative_to(REPO_ROOT.resolve())
        return True
    except ValueError:
        return False


def discover_textures(input_dir: pathlib.Path, only: Optional[List[str]] = None) -> List[Dict[str, object]]:
    """Return sorted asset textures matching <hash16>_<w>x<h>.png."""
    items: List[Dict[str, object]] = []
    if not input_dir.is_dir():
        return items
    needles = [s.lower() for s in (only or [])]
    for path in sorted(input_dir.glob("*.png"), key=lambda p: p.name.lower()):
        m = TEXTURE_NAME.match(path.name)
        if not m:
            continue
        if needles and not any(n in path.name.lower() or n in m.group(1).lower() for n in needles):
            continue
        items.append({
            "hash": m.group(1).lower(),
            "width": int(m.group(2)),
            "height": int(m.group(3)),
            "src": path,
            "name": path.name,
        })
    return items


def target_size(width: int, height: int, factor: int, max_width: int, max_height: int) -> Tuple[int, int]:
    """Upscale by factor, then fit inside the 1080p cap preserving aspect."""
    up_w, up_h = max(1, width * factor), max(1, height * factor)
    scale = min(1.0, float(max_width) / up_w, float(max_height) / up_h)
    out_w = max(2, int(round(up_w * scale)))
    out_h = max(2, int(round(up_h * scale)))
    return out_w, out_h


def output_name(item: Dict[str, object], out_w: int, out_h: int) -> str:
    return f"{item['hash']}_{out_w}x{out_h}.png"


def partial_sha256(path: pathlib.Path, chunk_bytes: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    size = path.stat().st_size
    h.update(str(size).encode("ascii"))
    h.update(b":")
    with path.open("rb") as f:
        h.update(f.read(chunk_bytes))
    return h.hexdigest()


def find_executable(name: str, extra_dirs: Optional[List[pathlib.Path]] = None) -> Optional[str]:
    exts = [""] if os.name != "nt" else [".exe", ""]
    for d in extra_dirs or []:
        for ext in exts:
            cand = d / f"{name}{ext}"
            if cand.is_file():
                return str(cand)
    return shutil.which(name)


def detect_span(span_dir: Optional[pathlib.Path]) -> Optional[str]:
    env = os.environ.get("SPAN_NCNN_VULKAN")
    if env and pathlib.Path(env).is_file():
        return env
    dirs = [span_dir] if span_dir else []
    return find_executable("span-ncnn-vulkan", dirs)


def detect_ffmpeg(ffmpeg_dir: Optional[pathlib.Path]) -> Optional[str]:
    return find_executable("ffmpeg", [ffmpeg_dir] if ffmpeg_dir else None)


def find_span_models(span_exe: str, span_dir: Optional[pathlib.Path], model: str) -> Optional[pathlib.Path]:
    """Find a folder holding <model>.param and <model>.bin."""
    candidates: List[pathlib.Path] = []
    if span_dir:
        candidates += [span_dir / "custom_models", span_dir / "models", span_dir]
    exe_dir = pathlib.Path(span_exe).resolve().parent
    candidates += [exe_dir / "models", exe_dir / "custom_models", exe_dir.parent / "custom_models", exe_dir.parent / "models", exe_dir]
    for folder in candidates:
        if (folder / f"{model}.param").is_file() and (folder / f"{model}.bin").is_file():
            return folder
    return None


def run_checked(cmd: List[str]) -> None:
    subprocess.run(cmd, check=True)


def span_pass(span_exe: str, model_dir: pathlib.Path, model: str, src: pathlib.Path, dst: pathlib.Path) -> None:
    run_checked([span_exe, "-i", str(src), "-o", str(dst), "-s", "2", "-m", str(model_dir), "-n", model])


def ffmpeg_scaled(ffmpeg: str, src: pathlib.Path, dst: pathlib.Path, out_w: int, out_h: int) -> None:
    run_checked([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
                 "-vf", f"scale={out_w}:{out_h}:flags=lanczos+accurate_rnd",
                 "-pix_fmt", "rgba", "-frames:v", "1", str(dst)])


def process_texture(item: Dict[str, object], dst: pathlib.Path, out_w: int, out_h: int, factor: int,
                    engine: str, span_exe: Optional[str], span_models: Optional[pathlib.Path], model: str,
                    ffmpeg_exe: Optional[str]) -> Tuple[str, str]:
    """Write dst from one source texture. Returns (engine_used, detail)."""
    src = item["src"]
    assert isinstance(src, pathlib.Path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = dst.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst.with_suffix(".partial.png")
    try:
        if engine == "span" and span_exe and span_models:
            pass_w, pass_h = int(item["width"]) * factor, int(item["height"]) * factor
            if (pass_w, pass_h) != (out_w, out_h) and not ffmpeg_exe:
                raise RuntimeError("ffmpeg not found in PATH (needed to fit SPAN output to cap)")
            with tempfile.TemporaryDirectory(dir=tmp_dir) as work:
                work_dir = pathlib.Path(work)
                pass1 = work_dir / "pass1.png"
                span_pass(span_exe, span_models, model, src, pass1)
                pass_src = pass1
                if factor >= 4:
                    pass2 = work_dir / "pass2.png"
                    span_pass(span_exe, span_models, model, pass1, pass2)
                    pass_src = pass2
                if (pass_w, pass_h) == (out_w, out_h):
                    tmp_dst.write_bytes(pass_src.read_bytes())
                else:
                    assert ffmpeg_exe is not None
                    ffmpeg_scaled(ffmpeg_exe, pass_src, tmp_dst, out_w, out_h)
            engine_used = "span"
        else:
            if not ffmpeg_exe:
                raise RuntimeError("ffmpeg not found in PATH (install ffmpeg or pass --ffmpeg-dir)")
            ffmpeg_scaled(ffmpeg_exe, src, tmp_dst, out_w, out_h)
            engine_used = "ffmpeg"
        tmp_dst.replace(dst)
        return engine_used, f"{out_w}x{out_h}"
    except Exception:
        if tmp_dst.exists():
            tmp_dst.unlink(missing_ok=True)
        raise
    finally:
        try:
            tmp_dir.rmdir()
        except OSError:
            pass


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


def plan_jobs(items: List[Dict[str, object]], out_dir: pathlib.Path, manifest: Dict[str, object],
              factor: int, max_width: int, max_height: int, resume: bool) -> List[Dict[str, object]]:
    prev_files = manifest.get("files", {})
    if not isinstance(prev_files, dict):
        prev_files = {}
    jobs: List[Dict[str, object]] = []
    for item in items:
        out_w, out_h = target_size(int(item["width"]), int(item["height"]), factor, max_width, max_height)
        name = output_name(item, out_w, out_h)
        dst = out_dir / name
        sig = partial_sha256(item["src"])
        prev = prev_files.get(str(item["name"]))
        skip = (
            resume
            and isinstance(prev, dict)
            and prev.get("status") == "done"
            and prev.get("sha256_head") == sig
            and prev.get("factor") == factor
            and prev.get("out_name") == name
            and dst.is_file()
            and dst.stat().st_size > 0
        )
        jobs.append({
            **item,
            "out_w": out_w,
            "out_h": out_h,
            "out_name": name,
            "dst": dst,
            "sha256_head": sig,
            "skip": skip,
        })
    return jobs


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Opt-in HD 2D texture pack builder for Sword of Etheria.")
    parser.add_argument("--input", type=pathlib.Path, required=True, help="Folder with dumped <hash16>_<w>x<h>.png textures")
    parser.add_argument("--out", type=pathlib.Path, default=default_output_dir(), help="Output hd-textures folder outside the repo")
    parser.add_argument("--only", action="append", help="Filter by substring (name or hash); repeatable")
    parser.add_argument("--factor", type=int, default=4, choices=[2, 4], help="Upscale factor (2 = one SPAN pass, 4 = two; default: 4)")
    parser.add_argument("--max-width", type=int, default=1440, help="Maximum output width (default: 1440)")
    parser.add_argument("--max-height", type=int, default=1080, help="Maximum output height (default: 1080)")
    parser.add_argument("--engine", choices=["auto", "span", "ffmpeg"], default="auto", help="Upscaling engine (default: auto)")
    parser.add_argument("--span-model", default=DEFAULT_SPAN_MODEL, help=f"SPAN model name (default: {DEFAULT_SPAN_MODEL})")
    parser.add_argument("--span-dir", type=pathlib.Path, help="Directory containing span-ncnn-vulkan and its models")
    parser.add_argument("--ffmpeg-dir", type=pathlib.Path, help="Directory containing ffmpeg")
    parser.add_argument("--resume", action="store_true", help="Skip textures already completed in the manifest")
    parser.add_argument("--dry-run", action="store_true", help="List jobs and planned sizes only")
    parser.add_argument("--manifest", type=pathlib.Path, help="Custom manifest JSON (default: <out>/hd-textures-manifest.json)")
    parser.add_argument("--allow-repo-output", action="store_true", help="Bypass the repository output guard")
    return parser.parse_args(argv)


def choose_engine(requested: str, span_exe: Optional[str], span_models: Optional[pathlib.Path],
                  ffmpeg_exe: Optional[str], needs_resize: bool = True) -> Optional[str]:
    span_ok = bool(span_exe and span_models and (ffmpeg_exe or not needs_resize))
    if requested == "span":
        return "span" if span_ok else None
    if requested == "ffmpeg":
        return "ffmpeg" if ffmpeg_exe else None
    if span_ok:
        return "span"
    return "ffmpeg" if ffmpeg_exe else None


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    input_dir = args.input.resolve()
    out_dir = args.out.resolve()
    manifest_path = (args.manifest or (out_dir / MANIFEST_NAME)).resolve()

    if not args.dry_run and not args.allow_repo_output and is_within_repo(out_dir):
        print(
            f"[upscale-textures] ERROR: refusing to write HD textures inside repository ({out_dir}). "
            "Use a user data directory or --allow-repo-output.",
            file=sys.stderr,
        )
        return 2

    items = discover_textures(input_dir, args.only)
    if not items:
        print(f"[upscale-textures] No <hash16>_<w>x<h>.png textures found in {input_dir}", file=sys.stderr)
        return 1

    span_exe = detect_span(args.span_dir)
    span_models = find_span_models(span_exe, args.span_dir, args.span_model) if span_exe else None
    ffmpeg_exe = detect_ffmpeg(args.ffmpeg_dir)
    manifest = load_manifest(manifest_path)
    jobs = plan_jobs(items, out_dir, manifest, args.factor, args.max_width, args.max_height, args.resume)
    pending = [j for j in jobs if not j["skip"]]
    needs_resize = any((int(j["width"]) * args.factor, int(j["height"]) * args.factor) != (int(j["out_w"]), int(j["out_h"]))
                       for j in pending)
    engine = choose_engine(args.engine, span_exe, span_models, ffmpeg_exe, needs_resize=needs_resize)

    print(
        f"[upscale-textures] Found {len(items)} texture(s) (factor {args.factor}x, cap {args.max_width}x{args.max_height}); "
        f"{len(pending)} pending, {len(jobs) - len(pending)} skipped (resume={args.resume})."
    )
    print(
        f"[upscale-textures] Output: {out_dir}\n"
        f"[upscale-textures] Tools: span={'yes' if span_exe and span_models else 'no'}, "
        f"ffmpeg={'yes' if ffmpeg_exe else 'MISSING'}, engine={engine or 'unavailable'}"
    )

    if args.dry_run:
        for j in jobs[:12]:
            state = "SKIP" if j["skip"] else "TODO"
            print(
                f"  [{state}] {j['name']} {j['width']}x{j['height']} -> {j['out_w']}x{j['out_h']} ({j['out_name']})"
            )
        if len(jobs) > 12:
            print(f"  ... ({len(jobs) - 12} more)")
        return 0

    if not engine:
        print("[upscale-textures] ERROR: no usable upscaler (install span-ncnn-vulkan or ffmpeg).", file=sys.stderr)
        return 3

    manifest["schema"] = MANIFEST_SCHEMA
    manifest["source_dir"] = str(input_dir)
    manifest["out_dir"] = str(out_dir)
    manifest["factor"] = args.factor
    manifest["engine"] = engine
    manifest["span_model"] = args.span_model if engine == "span" else None
    manifest_files = manifest.setdefault("files", {})
    assert isinstance(manifest_files, dict)

    failures = 0
    for idx, job in enumerate(pending, 1):
        dst = job["dst"]
        assert isinstance(dst, pathlib.Path)
        t0 = time.monotonic()
        print(
            f"[upscale-textures] ({idx}/{len(pending)}) {job['name']} -> {job['out_name']} "
            f"({job['out_w']}x{job['out_h']}, {engine}) ...",
            flush=True,
        )
        try:
            engine_used, detail = process_texture(
                job, dst, int(job["out_w"]), int(job["out_h"]), args.factor, engine,
                span_exe, span_models, args.span_model, ffmpeg_exe,
            )
            manifest_files[str(job["name"])] = {
                "status": "done",
                "factor": args.factor,
                "engine": engine_used,
                "span_model": args.span_model if engine_used == "span" else None,
                "sha256_head": str(job["sha256_head"]),
                "width": int(job["width"]),
                "height": int(job["height"]),
                "out_name": str(job["out_name"]),
                "out_width": int(job["out_w"]),
                "out_height": int(job["out_h"]),
                "out_bytes": dst.stat().st_size,
                "elapsed_s": round(time.monotonic() - t0, 2),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            }
            save_manifest(manifest_path, manifest)
        except Exception as exc:
            failures += 1
            manifest_files[str(job["name"])] = {
                "status": "error",
                "error": str(exc),
                "factor": args.factor,
                "engine": engine,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            }
            save_manifest(manifest_path, manifest)
            print(f"[upscale-textures] ERROR on {job['name']}: {exc}", file=sys.stderr)

    print(f"[upscale-textures] Done. Completed={len(pending) - failures}, failed={failures}, manifest={manifest_path}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
