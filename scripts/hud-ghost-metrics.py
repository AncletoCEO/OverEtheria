#!/usr/bin/env python3
"""Measure the duplicated-HUD ghost of the 4:3 safe area in 16:9 frames.

  python scripts/hud-ghost-metrics.py --reference work/43.ppm \
      --case before=work/before-169.ppm:0.75 --case after=work/after-169.ppm:0.75 \
      --json work/ghost-metrics.json

A frame captured at the mode's HUD scale s (0.75 for --widescreen with the 4:3 safe area,
1.0 for 4:3 and --hud-wide) should show the 4:3 reference squeezed horizontally by s around
x=256. The known defect adds a second copy of the screen buffer squeezed once more by 0.75
(s*0.75 = 0.5625 for the safe area): its HUD lands outside the crisp HUD footprint and is
measured by the edge correlation (normalised cross-correlation of gradient magnitudes)
between the frame and the 4:3 reference squeezed by s*0.75 over that ghost-only footprint,
restricted to the HUD boxes. Background edges are uncorrelated, so a correlation at or above
--threshold (default 0.20) means a ghost copy is present.

Images are game content: keep them in work/ and never commit captures.
"""
import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def load_video_metrics():
    spec = importlib.util.spec_from_file_location("video_metrics", HERE / "video-metrics.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vm = load_video_metrics()


def luma(path):
    w, h, rows = vm.load(path)
    return w, h, vm.luma_rows(w, h, rows)


def squeeze(gray, w, h, scale):
    out = [[0] * w for _ in range(h)]
    for y in range(h):
        row = gray[y]
        orow = out[y]
        for x in range(w):
            ix = int(round(256.0 + (x - 256.0) / scale))
            orow[x] = row[ix] if 0 <= ix < w else 0
    return out


def dilate(mask, w, h, radius):
    out = [[False] * w for _ in range(h)]
    for y in range(h):
        row = mask[y]
        for x in range(w):
            if not row[x]:
                continue
            for yy in range(max(0, y - radius), min(h, y + radius + 1)):
                outrow = out[yy]
                for xx in range(max(0, x - radius), min(w, x + radius + 1)):
                    outrow[xx] = True
    return out


def edges(gray, w, h):
    out = [[0.0] * w for _ in range(h)]
    for y in range(1, h - 1):
        prev, row, nxt = gray[y - 1], gray[y], gray[y + 1]
        orow = out[y]
        for x in range(1, w - 1):
            gx = row[x + 1] - row[x - 1]
            gy = nxt[x] - prev[x]
            orow[x] = (gx * gx + gy * gy) ** 0.5
    return out


def ncc(a, b):
    n = len(a)
    if n < 10:
        return None
    ma = sum(a) / n
    mb = sum(b) / n
    va = sum((v - ma) ** 2 for v in a)
    vb = sum((v - mb) ** 2 for v in b)
    if not va or not vb:
        return 0.0
    cov = sum((v - ma) * (f - mb) for v, f in zip(a, b))
    return cov / ((va * vb) ** 0.5)


def measure(ref_gray, w, h, frame_gray, hud_scale, boxes, ink=130):
    expected = squeeze(ref_gray, w, h, hud_scale)
    ghost = squeeze(ref_gray, w, h, hud_scale * 0.75)
    crisp_mask = dilate([[expected[y][x] >= ink for x in range(w)] for y in range(h)], w, h, 2)
    ghost_ink = [[ghost[y][x] >= ink for x in range(w)] for y in range(h)]
    ghost_only = [[ghost_ink[y][x] and not crisp_mask[y][x] for x in range(w)] for y in range(h)]
    eg = edges(ghost, w, h)
    ef = edges(frame_gray, w, h)
    per_box = {}
    for name, (x0, y0, x1, y1) in boxes.items():
        a, b = [], []
        for y in range(max(1, y0), min(h - 1, y1)):
            for x in range(max(1, x0), min(w - 1, x1)):
                if ghost_only[y][x]:
                    a.append(eg[y][x])
                    b.append(ef[y][x])
        score = ncc(a, b)
        per_box[name] = dict(ghost_pixels=len(a), edge_ncc=None if score is None else round(score, 4))
    scores = [v["edge_ncc"] for v in per_box.values() if v["edge_ncc"] is not None]
    return per_box, (max(scores) if scores else 0.0)


def parse_boxes(items):
    boxes = {}
    for item in items:
        name, _, spec = item.partition(":")
        coords = [int(v) for v in spec.split(",")]
        if len(coords) != 4 or not name:
            raise SystemExit("--box expects NAME:X0,Y0,X1,Y1, got %r" % item)
        boxes[name] = tuple(coords)
    return boxes


def parse_cases(items):
    cases = []
    for item in items:
        name, _, rest = item.partition("=")
        if not name or not rest:
            raise SystemExit("--case expects NAME=PATH[:SCALE], got %r" % item)
        path, sep, scale = rest.rpartition(":")
        if sep and scale.replace(".", "", 1).isdigit():
            cases.append((name, path, float(scale)))
        else:
            cases.append((name, rest, None))
    return cases


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure the duplicated-HUD ghost of the 4:3 safe area in 16:9 frames.")
    parser.add_argument("--reference", required=True, help="4:3 reference frame (PPM/PNG/BMP)")
    parser.add_argument("--case", action="append", required=True, metavar="NAME=PATH[:SCALE]",
                        help="frame to measure and its HUD scale (default: --hud-scale)")
    parser.add_argument("--hud-scale", type=float, default=0.75, help="expected HUD scale for cases without :SCALE (default 0.75)")
    parser.add_argument("--box", action="append", metavar="NAME:X0,Y0,X1,Y1",
                        help="HUD region to measure (repeatable; default top and bottom rows)")
    parser.add_argument("--threshold", type=float, default=0.20, help="ghost score that decides ghost present (default 0.20)")
    parser.add_argument("--json", help="write the results JSON here")
    args = parser.parse_args(argv)

    boxes = parse_boxes(args.box) if args.box else {"top": (8, 8, 430, 130), "bottom": (8, 356, 430, 446)}
    cases = parse_cases(args.case)
    rw, rh, ref_gray = luma(args.reference)
    results = {}
    for name, path, scale in cases:
        hud_scale = args.hud_scale if scale is None else scale
        w, h, gray = luma(path)
        per_box, score = measure(ref_gray, rw, rh, gray, hud_scale, boxes)
        results[name] = dict(file=str(path), width=w, height=h, hud_scale=hud_scale, boxes=per_box,
                             ghost_score=round(score, 4), ghost_detected=score >= args.threshold)
        print("%-18s scale=%.4f score=%.4f ghost=%s %s" % (
            name, hud_scale, score, "YES" if score >= args.threshold else "no",
            " ".join("%s=%.4f" % (k, v["edge_ncc"] if v["edge_ncc"] is not None else float("nan")) for k, v in per_box.items())))
    payload = dict(reference=str(args.reference), threshold=args.threshold,
                   boxes={k: list(v) for k, v in boxes.items()},
                   method="edge NCC (gradient magnitude) between the frame and the 4:3 reference squeezed by "
                          "hud_scale*0.75 around x=256, over the ghost-only footprint (outside the crisp HUD mask); "
                          "ghost present when the maximum box score is >= threshold",
                   cases=results)
    if args.json:
        pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(args.json).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("wrote", args.json)
    return 0


if __name__ == "__main__":
    sys.exit(main())
