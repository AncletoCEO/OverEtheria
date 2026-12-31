#!/usr/bin/env python3
"""Optional, resumable HD texture upscaling pipeline for 2D asset textures.

Supports two input modes:
  1. --disc <disc_dir_or_INTER.BIN>: extracts chapter titlecards (*title_bg*,
     and optionally menu backgrounds with --include-menus) directly from
     INTER.BIN (SIMB + RenderWare PS2 TXD) using the exact same PS2 deswizzle
     and canonical 64-bit FNV-1a content hash as gpu.cpp (hd_tex::content_hash).
  2. --input <dir>: reads clean 2D asset textures previously dumped by the
     runtime via PS2_DUMP_TEXTURES_DIR as <hash16>_<w>x<h>.png.

Always writes into the user's local hd-textures folder (PS2_HD_TEXTURES_DIR),
never inside this repository and never called by prepare-game.{ps1,sh}.

Usage examples:
  python scripts/upscale-textures.py --disc /path/to/game/disc --dry-run
  python scripts/upscale-textures.py --disc /path/to/game/disc --resume
  python scripts/upscale-textures.py --input work/dumped-textures --resume
  python scripts/upscale-textures.py --input work/dumped-textures --engine ffmpeg --factor 2

Engines:
  - span-ncnn-vulkan with 2x_AniSD_G6i1_SPAN_215K (1 pass = 2x, 2 passes = 4x);
  - ffmpeg (lanczos+accurate_rnd + gentle CAS) as fallback when span is not installed.
Both fit the result into the 1080p cap (default 1440x1080; for 512x512 PS2
titlecards with 448 visible rows, scaled to 1234x1234 so all 448 visible rows
reach full 1080 px).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from typing import Dict, Iterator, List, Optional, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST_NAME = "hd-textures-manifest.json"
MANIFEST_SCHEMA = 1
TEXTURE_NAME = re.compile(r"^([0-9a-fA-F]{16})_(\d+)x(\d+)\.png$")
DEFAULT_SPAN_MODEL = "2x_AniSD_G6i1_SPAN_215K"
DEFAULT_VISIBLE_HEIGHT = 448

# PS2 GS page/block/column swizzle tables (matching runtime/src/gs/gs.cpp).
_K_BLOCK32 = (
    (0, 1, 4, 5, 16, 17, 20, 21),
    (2, 3, 6, 7, 18, 19, 22, 23),
    (8, 9, 12, 13, 24, 25, 28, 29),
    (10, 11, 14, 15, 26, 27, 30, 31),
)
_K_COL32 = (
    (0, 1, 4, 5, 8, 9, 12, 13),
    (2, 3, 6, 7, 10, 11, 14, 15),
)
_K_COLWORD = (
    ((0, 1, 4, 5, 8, 9, 12, 13), (2, 3, 6, 7, 10, 11, 14, 15)),
    ((8, 9, 12, 13, 0, 1, 4, 5), (10, 11, 14, 15, 2, 3, 6, 7)),
)


def _build_gs_tables() -> Tuple[Tuple[Tuple[int, ...], ...], Tuple[Tuple[int, ...], ...]]:
    off32 = tuple(
        tuple(
            _K_BLOCK32[y // 8][x // 8] * 256 + ((y & 7) // 2) * 64 + _K_COL32[y & 1][x & 7] * 4
            for x in range(64)
        )
        for y in range(32)
    )
    off8_rows: List[Tuple[int, ...]] = []
    for y in range(64):
        row: List[int] = []
        for x in range(128):
            blk = _K_BLOCK32[(y // 16) & 3][(x // 16) & 7]
            wx, wy = x % 16, y % 16
            col = wy // 4
            wy %= 4
            tbl = ((wy & 2) >> 1) ^ ((y // 4) & 1)
            byte_off = ((wx & 8) >> 2) + ((wy & 2) >> 1)
            row.append(blk * 256 + col * 64 + _K_COLWORD[tbl][wy & 1][wx & 7] * 4 + byte_off)
        off8_rows.append(tuple(row))
    return off32, tuple(off8_rows)


_GS_OFF32, _GS_OFF8 = _build_gs_tables()
_CSM1_MAP = tuple((i & ~0x18) | ((i & 0x08) << 1) | ((i & 0x10) >> 1) for i in range(256))


def fnv1a64(data: bytes, seed: int = 0xCBF29CE484222325) -> int:
    """FNV-1a 64-bit hash identical to ps2::gs::gpu::hd_tex::fnv1a64."""
    h = seed
    for b in data:
        h ^= b
        h = (h * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


def content_hash(width: int, height: int, rgba: bytes) -> str:
    """Canonical 16-hex-char content hash matching hd_tex::content_hash()."""
    header = struct.pack("<II", width, height)
    h = fnv1a64(header)
    h = fnv1a64(rgba, h)
    return f"{h:016x}"


def encode_png_rgba(width: int, height: int, rgba: bytes) -> bytes:
    """Encode packed RGBA bytes (R,G,B,A) into a standard 8-bit PNG using stdlib only."""
    if width <= 0 or height <= 0 or len(rgba) != width * height * 4:
        raise ValueError(f"Invalid RGBA buffer size for {width}x{height}")

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag)
        crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    stride = width * 4
    raw = bytearray((stride + 1) * height)
    mv = memoryview(rgba)
    dst = 0
    for y in range(height):
        raw[dst] = 0  # filter: None
        dst += 1
        row_start = y * stride
        raw[dst : dst + stride] = mv[row_start : row_start + stride]
        dst += stride

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=1)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def find_inter_bin(disc_path: pathlib.Path) -> Optional[pathlib.Path]:
    """Locate INTER.BIN from either a direct file path or an extracted disc folder."""
    if disc_path.is_file():
        return disc_path
    if not disc_path.is_dir():
        return None
    for cand in (disc_path / "INTER.BIN", disc_path / "inter.bin"):
        if cand.is_file():
            return cand
    for child in disc_path.iterdir():
        if child.is_file() and child.name.lower() == "inter.bin":
            return child
    return None


def iter_simb_entries(data: bytes) -> Iterator[Tuple[int, int, bytes]]:
    """Yield (index, entry_id, payload_bytes) for every entry in a SIMB archive."""
    if len(data) < 32 or data[:4] != b"SIMB":
        raise ValueError("Not a valid SIMB archive (missing SIMB magic)")
    _, count, hdr_sectors, _ = struct.unpack_from("<4sIII", data, 0)
    if 32 + count * 16 > len(data):
        raise ValueError("Truncated SIMB entry table")
    for idx in range(count):
        sector, _nsec, size, entry_id = struct.unpack_from("<IIII", data, 32 + idx * 16)
        off = (hdr_sectors + sector) * 2048
        if size == 0 or off + size > len(data):
            continue
        yield idx, entry_id, data[off : off + size]


def iter_rw_txd_textures(blob: bytes) -> Iterator[Dict[str, object]]:
    """Yield RenderWare PS2 TextureNative (0x0015) dicts from a TXD blob."""
    start = -1
    for candidate in (8, 0):
        if candidate + 12 <= len(blob):
            cid, _csz, _cver = struct.unpack_from("<III", blob, candidate)
            if cid == 0x0016:  # rwID_TEXDICTIONARY
                start = candidate
                break
    if start < 0:
        return
    _, txd_size, _ = struct.unpack_from("<III", blob, start)
    pos = start + 12
    end = min(len(blob), pos + txd_size)
    while pos + 12 <= end:
        scid, scsz, _scver = struct.unpack_from("<III", blob, pos)
        chunk_start = pos + 12
        chunk_end = min(end, chunk_start + scsz)
        pos = chunk_end
        if scid != 0x0015:  # rwID_TEXTURENATIVE
            continue
        spos = chunk_start
        tex_name: Optional[str] = None
        structs: List[bytes] = []
        while spos + 12 <= chunk_end:
            tcid, tcsz, _tcver = struct.unpack_from("<III", blob, spos)
            tstart = spos + 12
            tend = min(chunk_end, tstart + tcsz)
            spos = tend
            if tcid == 0x0002 and tex_name is None:  # rwID_STRING
                tex_name = blob[tstart:tend].split(b"\x00", 1)[0].decode("latin1", errors="replace")
            elif tcid == 0x0001:  # rwID_STRUCT
                structs.append(blob[tstart:tend])
        if not tex_name or len(structs) < 2:
            continue
        if len(structs[0]) < 4 or structs[0][:4] != b"PS2\x00":
            continue
        native = structs[1]
        if len(native) < 24:
            continue
        hc_id, hc_sz, _ = struct.unpack_from("<III", native, 0)
        if hc_id != 0x0001 or hc_sz < 64 or 12 + hc_sz + 12 > len(native):
            continue
        width, height, depth, fmt, tex0, tex1, _m1, _m2, texel_sz, pal_sz, _gpu_sz, _sky = struct.unpack_from(
            "<IIIIQQQQIIII", native, 12
        )
        dc_id, dc_sz, _ = struct.unpack_from("<III", native, 12 + hc_sz)
        if dc_id != 0x0001:
            continue
        data_start = 24 + hc_sz
        data_end = min(len(native), data_start + dc_sz)
        yield {
            "tex_name": tex_name,
            "width": width,
            "height": height,
            "depth": depth,
            "format": fmt,
            "tex0": tex0,
            "tex1": tex1,
            "texel_size": texel_sz,
            "palette_size": pal_sz,
            "raw": native[data_start:data_end],
        }


def decode_ps2_psmt8(width: int, height: int, raw: bytes, texel_size: int, palette_size: int,
                     swizzled: bool = True) -> bytes:
    """Decode a RenderWare PS2 PSMT8 texture + CSM1 32-bit CLUT to canonical RGBA bytes.

    Matches gpu.cpp's hd_convert() and mirror_load_clut() byte-for-byte, preserving
    the PS2 alpha range (0x80 = opaque) required by hd_tex::content_hash() and sample_hd().
    """
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid dimensions {width}x{height}")
    if len(raw) < texel_size + palette_size or palette_size < 80 + 1024:
        raise ValueError("Truncated PS2 PSMT8 texture or palette packet")

    # Palette GIF packet: 80 bytes GIFtag/TRX header + 1024 bytes (16x16 PSMCT32, CSM1-swizzled).
    pal_off = texel_size + 80
    pal_raw = raw[pal_off : pal_off + 1024]
    clut = [pal_raw[_CSM1_MAP[i] * 4 : _CSM1_MAP[i] * 4 + 4] for i in range(256)]

    # Texel GIF packet: 80 bytes GIFtag/TRX header followed by pixel data.
    if swizzled:
        tw32, th32 = width // 2, height // 2
        need = 80 + tw32 * th32 * 4
        if len(raw) < need:
            raise ValueError("Truncated swizzled PSMT8 texel payload")
        img32 = memoryview(raw)[80:need]
        vram = bytearray(width * height)
        pages_x32 = max(1, tw32 // 64)
        off32 = _GS_OFF32
        for y in range(th32):
            py = (y // 32) * pages_x32 * 8192
            oy_tbl = off32[y & 31]
            row_off = y * tw32 * 4
            for x in range(tw32):
                addr = py + (x // 64) * 8192 + oy_tbl[x & 63]
                src_off = row_off + x * 4
                vram[addr : addr + 4] = img32[src_off : src_off + 4]

        pages_x8 = max(1, width // 128)
        off8 = _GS_OFF8
        out = bytearray(width * height * 4)
        pos = 0
        for y in range(height):
            py = (y // 64) * pages_x8 * 8192
            oy_tbl = off8[y & 63]
            for x in range(width):
                out[pos : pos + 4] = clut[vram[py + (x // 128) * 8192 + oy_tbl[x & 127]]]
                pos += 4
        return bytes(out)

    # Unswizzled linear PSMT8 (80-byte GIF header + width*height index bytes).
    need = 80 + width * height
    if len(raw) < need:
        raise ValueError("Truncated linear PSMT8 texel payload")
    indices = raw[80:need]
    out = bytearray(width * height * 4)
    pos = 0
    for idx in indices:
        out[pos : pos + 4] = clut[idx]
        pos += 4
    return bytes(out)


def is_titlecard_name(name: str) -> bool:
    """Return True for chapter titlecard illustrations (including localized *_ufgis variants)."""
    return "title_bg" in name.lower()


def is_menu_bg_name(name: str) -> bool:
    """Return True for full-screen menu/gallery/clear backgrounds in INTER.BIN."""
    low = name.lower()
    return (
        low.startswith("menu_bg")
        or low.startswith("clear_bg")
        or low.startswith("bg_clear")
        or low in ("gallery_bg", "ranking_bg", "zako_bg")
    )


def discover_disc_textures(disc_path: pathlib.Path, include_menus: bool = False,
                           only: Optional[List[str]] = None) -> List[Dict[str, object]]:
    """Extract and deduplicate titlecards (and optional menu BGs) from INTER.BIN."""
    inter = find_inter_bin(disc_path)
    if inter is None:
        return []
    data = inter.read_bytes()
    needles = [s.lower() for s in (only or [])]
    seen_payloads: Dict[bytes, str] = {}
    items_by_hash: Dict[str, Dict[str, object]] = {}

    for _entry_idx, _entry_id, blob in iter_simb_entries(data):
        for tex in iter_rw_txd_textures(blob):
            tex_name = str(tex["tex_name"])
            want = is_titlecard_name(tex_name) or (include_menus and is_menu_bg_name(tex_name))
            if not want:
                continue
            width = int(tex["width"])
            height = int(tex["height"])
            depth = int(tex["depth"])
            if depth != 8 or width < 64 or height < 64:
                continue
            raw = tex["raw"]
            assert isinstance(raw, bytes)
            texel_sz = int(tex["texel_size"])
            pal_sz = int(tex["palette_size"])
            fmt = int(tex["format"])
            # RenderWare PS2 swizzle flag (bit 16 / 0x10000) or TRXREG=(w/2, h/2) for PSMT8.
            swizzled = bool(fmt & 0x10000)
            if not swizzled and len(raw) >= 40:
                rrw, rrh = struct.unpack_from("<II", raw, 32)
                if rrw == width // 2 and rrh == height // 2:
                    swizzled = True
            # Deduplicate repeated language/slot copies before running full deswizzle + FNV-1a.
            payload_key = hashlib.sha256(
                struct.pack("<III", width, height, 1 if swizzled else 0)
                + raw[: min(len(raw), 80 + width * height)]
                + raw[texel_sz : texel_sz + min(pal_sz, 80 + 1024)]
            ).digest()
            if payload_key in seen_payloads:
                continue
            rgba = decode_ps2_psmt8(width, height, raw, texel_sz, pal_sz, swizzled=swizzled)
            hhex = content_hash(width, height, rgba)
            seen_payloads[payload_key] = hhex
            if hhex in items_by_hash:
                continue
            canon_name = f"{hhex}_{width}x{height}.png"
            if needles and not any(
                n in tex_name.lower() or n in canon_name.lower() or n in hhex for n in needles
            ):
                continue
            sig = hashlib.sha256(f"{len(rgba)}:".encode("ascii") + rgba).hexdigest()
            items_by_hash[hhex] = {
                "hash": hhex,
                "width": width,
                "height": height,
                "src": None,
                "rgba": rgba,
                "name": canon_name,
                "tex_name": tex_name,
                "sha256_head": sig,
                "is_padded_card": width == 512 and height == 512,
            }

    return sorted(items_by_hash.values(), key=lambda it: (str(it["tex_name"]).lower(), str(it["hash"])))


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
        w, h = int(m.group(2)), int(m.group(3))
        items.append({
            "hash": m.group(1).lower(),
            "width": w,
            "height": h,
            "src": path,
            "name": path.name,
            "tex_name": path.stem,
            "is_padded_card": w == 512 and h == 512,
        })
    return items


def target_size(width: int, height: int, factor: int, max_width: int, max_height: int,
                visible_height: int = 0) -> Tuple[int, int]:
    """Upscale by factor, then fit inside the 1080p cap preserving aspect.

    When visible_height > 0 (e.g. 448 for 512x512 PS2 full-screen titlecards whose
    bottom 64 rows are off-screen padding), scales the height cap proportionally
    (max_height * height / visible_height -> 1234x1234 for 1080p) so all visible
    rows reach full 1080p resolution.
    """
    eff_max_w, eff_max_h = max_width, max_height
    if visible_height > 0 and width == 512 and height == 512 and visible_height < height:
        eff_max_h = max(max_height, int(round(max_height * float(height) / float(visible_height))))
        eff_max_w = max(max_width, eff_max_h)
    up_w, up_h = max(1, width * factor), max(1, height * factor)
    scale = min(1.0, float(eff_max_w) / up_w, float(eff_max_h) / up_h)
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


def ffmpeg_scaled(ffmpeg: str, src: pathlib.Path, dst: pathlib.Path, out_w: int, out_h: int,
                  sharpen: bool = False) -> None:
    vf = f"scale={out_w}:{out_h}:flags=lanczos+accurate_rnd"
    if sharpen:
        vf += ",cas=strength=0.25"
    # swscale Lanczos can round PS2's constant 0x80 (128) opaque alpha up to 0x81 (129);
    # snap 129 back to 128 so PS2 GS (Cs - Cd) * As / 128 + Cd stays exact 1.0 opaque.
    vf += ",lutrgb=a='if(eq(val,129),128,val)'"
    run_checked([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
                 "-vf", vf, "-pix_fmt", "rgba", "-frames:v", "1", str(dst)])


def process_texture(item: Dict[str, object], dst: pathlib.Path, out_w: int, out_h: int, factor: int,
                    engine: str, span_exe: Optional[str], span_models: Optional[pathlib.Path], model: str,
                    ffmpeg_exe: Optional[str]) -> Tuple[str, str]:
    """Write dst from one source texture (file path or decoded RGBA). Returns (engine_used, detail)."""
    src = item.get("src")
    rgba = item.get("rgba")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = dst.parent / ".tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_dst = dst.with_suffix(".partial.png")
    try:
        with tempfile.TemporaryDirectory(dir=tmp_dir) as work:
            work_dir = pathlib.Path(work)
            if isinstance(src, pathlib.Path):
                src_path = src
            elif isinstance(rgba, (bytes, bytearray)):
                src_path = work_dir / str(item["name"])
                src_path.write_bytes(encode_png_rgba(int(item["width"]), int(item["height"]), bytes(rgba)))
            else:
                raise RuntimeError("Texture item has neither source path nor decoded RGBA")

            if engine == "span" and span_exe and span_models:
                pass_w, pass_h = int(item["width"]) * factor, int(item["height"]) * factor
                if (pass_w, pass_h) != (out_w, out_h) and not ffmpeg_exe:
                    raise RuntimeError("ffmpeg not found in PATH (needed to fit SPAN output to cap)")
                pass1 = work_dir / "pass1.png"
                span_pass(span_exe, span_models, model, src_path, pass1)
                pass_src = pass1
                if factor >= 4:
                    pass2 = work_dir / "pass2.png"
                    span_pass(span_exe, span_models, model, pass1, pass2)
                    pass_src = pass2
                if (pass_w, pass_h) == (out_w, out_h):
                    tmp_dst.write_bytes(pass_src.read_bytes())
                else:
                    assert ffmpeg_exe is not None
                    ffmpeg_scaled(ffmpeg_exe, pass_src, tmp_dst, out_w, out_h, sharpen=False)
                engine_used = "span"
            else:
                if not ffmpeg_exe:
                    raise RuntimeError("ffmpeg not found in PATH (install ffmpeg or pass --ffmpeg-dir)")
                upscaling = out_w > int(item["width"]) or out_h > int(item["height"])
                ffmpeg_scaled(ffmpeg_exe, src_path, tmp_dst, out_w, out_h, sharpen=upscaling)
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
              factor: int, max_width: int, max_height: int, resume: bool,
              visible_height: int = 0) -> List[Dict[str, object]]:
    prev_files = manifest.get("files", {})
    if not isinstance(prev_files, dict):
        prev_files = {}
    jobs: List[Dict[str, object]] = []
    for item in items:
        out_w, out_h = target_size(
            int(item["width"]), int(item["height"]), factor, max_width, max_height,
            visible_height=visible_height,
        )
        name = output_name(item, out_w, out_h)
        dst = out_dir / name
        if item.get("sha256_head"):
            sig = str(item["sha256_head"])
        else:
            src = item["src"]
            assert isinstance(src, pathlib.Path)
            sig = partial_sha256(src)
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
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--input", type=pathlib.Path, help="Folder with dumped <hash16>_<w>x<h>.png textures")
    src_group.add_argument("--disc", type=pathlib.Path, help="Extracted disc folder or INTER.BIN to extract titlecards directly")
    parser.add_argument("--include-menus", action="store_true", help="With --disc, also extract menu/gallery/clear backgrounds")
    parser.add_argument("--out", type=pathlib.Path, default=default_output_dir(), help="Output hd-textures folder outside the repo")
    parser.add_argument("--only", action="append", help="Filter by substring (name or hash); repeatable")
    parser.add_argument("--factor", type=int, default=4, choices=[2, 4], help="Upscale factor (2 = one SPAN pass, 4 = two; default: 4)")
    parser.add_argument("--max-width", type=int, default=1440, help="Maximum output width (default: 1440)")
    parser.add_argument("--max-height", type=int, default=1080, help="Maximum output height for visible rows (default: 1080)")
    parser.add_argument("--visible-height", type=int, default=DEFAULT_VISIBLE_HEIGHT,
                        help=f"Visible row count for 512x512 PS2 cards (0 disables; default: {DEFAULT_VISIBLE_HEIGHT} -> 1234x1234 at 1080p)")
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
    out_dir = args.out.resolve()
    manifest_path = (args.manifest or (out_dir / MANIFEST_NAME)).resolve()

    if not args.dry_run and not args.allow_repo_output and is_within_repo(out_dir):
        print(
            f"[upscale-textures] ERROR: refusing to write HD textures inside repository ({out_dir}). "
            "Use a user data directory or --allow-repo-output.",
            file=sys.stderr,
        )
        return 2

    if args.disc is not None:
        source_path = args.disc.resolve()
        inter_path = find_inter_bin(source_path)
        if inter_path is None:
            print(f"[upscale-textures] ERROR: INTER.BIN not found under {source_path}", file=sys.stderr)
            return 1
        print(f"[upscale-textures] Scanning {inter_path} ...", flush=True)
        items = discover_disc_textures(inter_path, include_menus=args.include_menus, only=args.only)
        if not items:
            print(f"[upscale-textures] No matching titlecard textures found in {inter_path}", file=sys.stderr)
            return 1
    else:
        source_path = args.input.resolve()
        items = discover_textures(source_path, args.only)
        if not items:
            print(f"[upscale-textures] No <hash16>_<w>x<h>.png textures found in {source_path}", file=sys.stderr)
            return 1

    span_exe = detect_span(args.span_dir)
    span_models = find_span_models(span_exe, args.span_dir, args.span_model) if span_exe else None
    ffmpeg_exe = detect_ffmpeg(args.ffmpeg_dir)
    manifest = load_manifest(manifest_path)
    jobs = plan_jobs(
        items, out_dir, manifest, args.factor, args.max_width, args.max_height, args.resume,
        visible_height=args.visible_height,
    )
    pending = [j for j in jobs if not j["skip"]]
    needs_resize = any((int(j["width"]) * args.factor, int(j["height"]) * args.factor) != (int(j["out_w"]), int(j["out_h"]))
                       for j in pending)
    engine = choose_engine(args.engine, span_exe, span_models, ffmpeg_exe, needs_resize=needs_resize)

    print(
        f"[upscale-textures] Found {len(items)} texture(s) (factor {args.factor}x, cap {args.max_width}x{args.max_height}, "
        f"visible_h={args.visible_height}); {len(pending)} pending, {len(jobs) - len(pending)} skipped (resume={args.resume}).",
        flush=True,
    )
    print(
        f"[upscale-textures] Output: {out_dir}\n"
        f"[upscale-textures] Tools: span={'yes' if span_exe and span_models else 'no'}, "
        f"ffmpeg={'yes' if ffmpeg_exe else 'MISSING'}, engine={engine or 'unavailable'}",
        flush=True,
    )

    if args.dry_run:
        for j in jobs[:35]:
            state = "SKIP" if j["skip"] else "TODO"
            label = f"{j.get('tex_name', j['name'])} ({j['hash']})" if args.disc is not None else str(j["name"])
            print(
                f"  [{state}] {label} {j['width']}x{j['height']} -> {j['out_w']}x{j['out_h']} ({j['out_name']})"
            )
        if len(jobs) > 35:
            print(f"  ... ({len(jobs) - 35} more)")
        return 0

    if not engine:
        print("[upscale-textures] ERROR: no usable upscaler (install span-ncnn-vulkan or ffmpeg).", file=sys.stderr)
        return 3

    manifest["schema"] = MANIFEST_SCHEMA
    manifest["source_dir"] = str(source_path)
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
        label = str(job.get("tex_name") or job["name"])
        print(
            f"[upscale-textures] ({idx}/{len(pending)}) {label} -> {job['out_name']} "
            f"({job['out_w']}x{job['out_h']}, {engine}) ...",
            flush=True,
        )
        try:
            engine_used, _detail = process_texture(
                job, dst, int(job["out_w"]), int(job["out_h"]), args.factor, engine,
                span_exe, span_models, args.span_model, ffmpeg_exe,
            )
            manifest_files[str(job["name"])] = {
                "status": "done",
                "tex_name": label,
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
                "tex_name": label,
                "error": str(exc),
                "factor": args.factor,
                "engine": engine,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            }
            save_manifest(manifest_path, manifest)
            print(f"[upscale-textures] ERROR on {label}: {exc}", file=sys.stderr)

    print(
        f"[upscale-textures] Done. Completed={len(pending) - failures}, failed={failures}, manifest={manifest_path}",
        flush=True,
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
