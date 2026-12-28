#!/usr/bin/env python3
"""Measure sharpness and blocking of captured frames (PPM, PNG or BMP), no external libraries.

  python scripts/upscale-metrics.py work/upscale2d/on/fmv43-s3/frame_08860.ppm \
      --compare work/upscale2d/baseline/fmv43-s3/frame_08860.ppm \
      --scale 3 --block-size 8 --json work/upscale2d/fmv-s3.json

Per image: size, SHA-256, mean luma, edge energy (mean gradient magnitude), Laplacian
energy (mean |Laplacian|), Laplacian variance, and, with --block-size B and --scale N,
the blocking metric on the game-pixel grid: the luma differences between neighbours that
cross an 8x8 MPEG block boundary (`(x / N) % B == 0` in the captured frame) divided by the
differences inside blocks (a boundary/interior ratio; baseline ~1, more blockiness > 1).

With --compare it also reports SSIM (global luma on a 128x128 grid, as video-metrics.py),
RMSE and pixel-difference counts against the same-size reference.  Metrics are relative:
compare images of the same size (on vs off at one PS2_SCALE).
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys


def _load_video_metrics():
    path = pathlib.Path(__file__).resolve().parent / "video-metrics.py"
    spec = importlib.util.spec_from_file_location("video_metrics", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vm = _load_video_metrics()


def block_metric(gray, scale, size):
    """Boundary/interior ratio of luma differences across 8-pixel MPEG blocks.

    The captured frame is box-downsampled to the game-pixel grid (scale x scale sub-pixels per
    game pixel) before measuring, so nearest and filtered reconstructions are compared on the
    same grid.  A larger ratio means the 8x8 block edges stand out more (more blockiness).
    """
    h, w = len(gray), len(gray[0])
    gh, gw = h // scale, w // scale
    grid = [[0.0] * gw for _ in range(gh)]
    for gy in range(gh):
        for gx in range(gw):
            total = 0.0
            for j in range(scale):
                row = gray[gy * scale + j]
                total += sum(row[gx * scale:gx * scale + scale])
            grid[gy][gx] = total / (scale * scale)
    boundary = 0.0
    boundary_n = 0
    interior = 0.0
    interior_n = 0
    for y in range(gh):
        row = grid[y]
        for x in range(1, gw):
            diff = abs(row[x] - row[x - 1])
            if x % size == 0:
                boundary += diff
                boundary_n += 1
            else:
                interior += diff
                interior_n += 1
    return (boundary / boundary_n if boundary_n else 0.0,
            interior / interior_n if interior_n else 0.0)


def sharpness(gray):
    h, w = len(gray), len(gray[0])
    edge = 0.0
    lap = 0.0
    lap_sq = 0.0
    lap_n = 0
    edge_n = 0
    for y in range(h):
        row = gray[y]
        up = gray[y - 1] if y > 0 else row
        down = gray[y + 1] if y + 1 < h else row
        for x in range(w):
            gx = (row[x + 1] - row[x - 1]) * 0.5 if 0 < x < w - 1 else 0.0
            gy = (down[x] - up[x]) * 0.5
            edge += (gx * gx + gy * gy) ** 0.5
            edge_n += 1
            if 0 < x < w - 1 and 0 < y < h - 1:
                v = 4.0 * row[x] - row[x - 1] - row[x + 1] - up[x] - down[x]
                lap += abs(v)
                lap_sq += v * v
                lap_n += 1
    edge_energy = edge / edge_n if edge_n else 0.0
    lap_energy = lap / lap_n if lap_n else 0.0
    lap_var = lap_sq / lap_n if lap_n else 0.0
    return edge_energy, lap_energy, lap_var


def measure(path, scale=None, block_size=8):
    data = pathlib.Path(path).read_bytes()
    w, h, rows = vm.load(path)
    gray = vm.luma_rows(w, h, rows)
    edge, lap, lap_var = sharpness(gray)
    mean_luma = sum(v for row in gray for v in row) / (w * h)
    result = dict(file=str(path), width=w, height=h,
                  sha256=hashlib.sha256(data).hexdigest(),
                  mean_luma=round(mean_luma, 3),
                  edge_energy=round(edge, 4),
                  laplacian_energy=round(lap, 4),
                  laplacian_variance=round(lap_var, 4))
    if scale:
        boundary, interior = block_metric(gray, scale, block_size)
        result["blockiness"] = dict(scale=scale, block_size=block_size,
                                    boundary=round(boundary, 4), interior=round(interior, 4),
                                    ratio=round(boundary / interior, 4) if interior else None)
    result["_gray"] = gray
    return result


def compare(a, b, rows_a=None, rows_b=None):
    if a["width"] != b["width"] or a["height"] != b["height"]:
        return dict(same_size=False, ssim=None, rmse=None)
    ssim, rmse = vm.ssim_pair(a["_gray"], b["_gray"])
    ga, gb = a["_gray"], b["_gray"]
    w, h = a["width"], a["height"]
    diff = 0
    total = 0
    worst = 0
    for ya, yb in zip(ga, gb):
        for xa, xb in zip(ya, yb):
            d = abs(xa - xb)
            if d:
                diff += 1
                total += d
            if d > worst:
                worst = d
    return dict(same_size=True, ssim=round(ssim, 5), rmse=round(rmse, 3),
                differing_pixels=diff, differing_ratio=round(diff / (w * h), 6),
                mean_abs_diff=round(total / (w * h), 4), max_abs_diff=worst)


def seam_metric(path, scale):
    """Count pixels exactly 0 on the FMV mesh diagonals ((x+y) mod 64*scale = 64*scale-3).

    The pillarbox side bars (width/8 at each side in a 16:9 safe-area capture) are skipped:
    they are black by design and would dominate the count.
    """
    w, h, rows = vm.load(path)
    period = 64 * scale
    bar = w // 8
    zero = 0
    diag = 0
    subpixels = {}
    for y in range(h):
        row = rows[y]
        for x in range(bar, w - bar):
            if row[x * 3] == 0 and row[x * 3 + 1] == 0 and row[x * 3 + 2] == 0:
                zero += 1
                if (x + y) % period == period - 3:
                    diag += 1
                    key = "%d,%d" % (x % scale, y % scale)
                    subpixels[key] = subpixels.get(key, 0) + 1
    return dict(zero_pixels=zero, diagonal_zero_pixels=diag, subpixels=subpixels)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure sharpness and blocking of frames.")
    parser.add_argument("images", nargs="+", help="image files")
    parser.add_argument("--compare", help="reference image for SSIM/RMSE/diff (same size)")
    parser.add_argument("--scale", type=int, help="PS2_SCALE of the capture, for the blocking metric")
    parser.add_argument("--seams", action="store_true", help="also count zero pixels on the FMV mesh diagonals (needs --scale)")
    parser.add_argument("--block-size", type=int, default=8, help="MPEG block size in game pixels (default 8)")
    parser.add_argument("--json", help="write the results JSON here (default: print it)")
    args = parser.parse_args(argv)

    full = [measure(p, args.scale, args.block_size) for p in args.images]
    if args.seams:
        if not args.scale:
            parser.error("--seams needs --scale")
        for item, p in zip(full, args.images):
            item["seams"] = seam_metric(p, args.scale)
    comparisons = []
    if args.compare:
        ref = measure(args.compare, args.scale, args.block_size)
        for item in full:
            c = compare(item, ref)
            c["a"] = item["file"]
            c["b"] = ref["file"]
            comparisons.append(c)
    for item in full:
        item.pop("_gray", None)
    if len(full) == 1 and not comparisons:
        payload = full[0]
    else:
        payload = dict(images=full, comparisons=comparisons)
    if args.json:
        pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(args.json).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("wrote", args.json)
    for item in full:
        line = "%s %dx%d edge=%.3f lap=%.3f sha=%s" % (pathlib.Path(item["file"]).name, item["width"], item["height"],
                                                        item["edge_energy"], item["laplacian_energy"], item["sha256"][:12])
        if "blockiness" in item:
            line += " blockiness=%.3f" % item["blockiness"]["ratio"] if item["blockiness"]["ratio"] else ""
        if "seams" in item:
            line += " diag_zero=%d (of %d zero px)" % (item["seams"]["diagonal_zero_pixels"], item["seams"]["zero_pixels"])
        print(line)
    for c in comparisons:
        print("%s vs %s: ssim=%s rmse=%s diff=%s worst=%s" % (pathlib.Path(c["a"]).name, pathlib.Path(c["b"]).name,
                                                              c["ssim"], c["rmse"], c.get("differing_pixels"), c.get("max_abs_diff")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
