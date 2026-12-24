#!/usr/bin/env python3
"""Measure captured frames (PPM, PNG or BMP) without external libraries.

  python scripts/video-metrics.py work/video-43/*.ppm --json work/video-43.json
  python scripts/video-metrics.py work/video-win/win43.png --yellow-bbox 30,140,220,240
  python scripts/video-metrics.py --compare work/video-win/win43.png work/video-win/win169.png

Outputs JSON with image size, aspect ratio, non-black pixel ratio, mean RGB and, with
--yellow-bbox X0,Y0,X1,Y1, the bounding box/aspect of bright-yellow pixels in that region
(used to measure HUD stretch: the coin next to "x 0"). Frames are game content: keep them
in work/ and never commit captures.
"""
import argparse
import json
import pathlib
import struct
import sys
import zlib


def read_ppm(data):
    if data[:2] != b"P6":
        raise ValueError("not a binary PPM (P6)")
    parts, idx = [], 2
    while len(parts) < 3:
        while data[idx:idx + 1].isspace():
            idx += 1
        if data[idx:idx + 1] == b"#":
            while data[idx:idx + 1] != b"\n":
                idx += 1
            continue
        start = idx
        while not data[idx:idx + 1].isspace():
            idx += 1
        parts.append(int(data[start:idx]))
    idx += 1
    w, h, maxv = parts
    if maxv != 255:
        raise ValueError("only 8-bit PPM is supported")
    raw = data[idx:idx + w * h * 3]
    rows = [raw[y * w * 3:(y + 1) * w * 3] for y in range(h)]
    return w, h, rows


def read_bmp(data):
    if data[:2] != b"BM":
        raise ValueError("not a BMP")
    off = struct.unpack_from("<I", data, 10)[0]
    w, h = struct.unpack_from("<ii", data, 18)
    bpp = struct.unpack_from("<H", data, 28)[0]
    if bpp not in (24, 32):
        raise ValueError("only 24/32-bit BMP is supported")
    step = ((abs(w) * bpp + 31) // 32) * 4
    rows = [data[off + y * step: off + (y + 1) * step] for y in range(abs(h))]
    if h > 0:
        rows.reverse()
    byte_step = bpp // 8
    rows = [bytes(b for i in range(abs(w)) for b in (row[i * byte_step + 2], row[i * byte_step + 1], row[i * byte_step])) for row in rows]
    return abs(w), abs(h), rows


def read_png(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos = 8
    width = height = color = None
    idat = bytearray()
    while pos < len(data):
        length, kind = struct.unpack_from(">I4s", data, pos)
        payload = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, color, comp, filt, interlace = struct.unpack(">IIBBBBB", payload)
            if depth != 8 or comp or filt or interlace:
                raise ValueError("only 8-bit non-interlaced PNG is supported")
        elif kind == b"IDAT":
            idat += payload
        elif kind == b"IEND":
            break
    if color == 6:
        bpp = 4
    elif color == 2:
        bpp = 3
    else:
        raise ValueError("only RGB/RGBA PNG is supported (color type %s)" % color)
    raw = zlib.decompress(bytes(idat))
    stride = width * bpp
    rows = []
    prev = bytearray(stride)
    at = 0
    for _ in range(height):
        kind = raw[at]
        at += 1
        line = bytearray(raw[at:at + stride])
        at += stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if kind == 1:
                line[i] = (line[i] + a) & 0xFF
            elif kind == 2:
                line[i] = (line[i] + b) & 0xFF
            elif kind == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 0xFF
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
            elif kind != 0:
                raise ValueError("unknown PNG filter %d" % kind)
        prev = bytearray(line)
        if bpp == 4:
            rows.append(bytes(line[i] for i in range(stride) if i % 4 != 3))
        else:
            rows.append(bytes(line))
    return width, height, rows


def load(path):
    data = pathlib.Path(path).read_bytes()
    if data[:2] == b"P6":
        return read_ppm(data)
    if data[:2] == b"BM":
        return read_bmp(data)
    if data[:4] == b"\x89PNG":
        return read_png(data)
    raise ValueError("unsupported image format (expected PPM, PNG or BMP)")


def metrics(path, yellow_region=None):
    w, h, rows = load(path)
    n = w * h
    sums = [0, 0, 0]
    nonblack = 0
    for row in rows:
        for i in range(0, len(row), 3):
            r, g, b = row[i], row[i + 1], row[i + 2]
            sums[0] += r
            sums[1] += g
            sums[2] += b
            if r or g or b:
                nonblack += 1
    result = dict(file=pathlib.Path(path).name, width=w, height=h, aspect=round(w / h, 4),
                  nonblack_ratio=round(nonblack / n, 4), mean_rgb=[round(s / n, 2) for s in sums])
    if yellow_region:
        x0, y0, x1, y1 = yellow_region
        xs, ys = [], []
        for y in range(max(0, y0), min(h, y1)):
            row = rows[y]
            for x in range(max(0, x0), min(w, x1)):
                r, g, b = row[x * 3], row[x * 3 + 1], row[x * 3 + 2]
                if r > 170 and g > 130 and b < 150 and r + g > 2.5 * b:
                    xs.append(x)
                    ys.append(y)
        if xs:
            bw, bh = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
            result["yellow_bbox"] = dict(x=[min(xs), max(xs)], y=[min(ys), max(ys)],
                                         width=bw, height=bh, aspect=round(bw / bh, 3), pixels=len(xs))
        else:
            result["yellow_bbox"] = None
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Measure frames (PPM/PNG/BMP) and print JSON metrics.")
    parser.add_argument("images", nargs="+", help="image files")
    parser.add_argument("--yellow-bbox", metavar="X0,Y0,X1,Y1", help="region to measure bright-yellow pixels in")
    parser.add_argument("--json", help="write the results JSON here (default: print it)")
    parser.add_argument("--compare", action="store_true", help="print only the files and key ratios (for two captures)")
    args = parser.parse_args(argv)
    region = None
    if args.yellow_bbox:
        region = tuple(int(v) for v in args.yellow_bbox.split(","))
        if len(region) != 4:
            parser.error("--yellow-bbox expects X0,Y0,X1,Y1")
    results = [metrics(path, region) for path in args.images]
    text = json.dumps(results if len(results) != 1 else results[0], indent=2)
    if args.json:
        pathlib.Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(args.json).write_text(text + "\n", encoding="utf-8")
        print("wrote", args.json)
    if not args.compare:
        print(text)
    else:
        for r in results:
            yb = r.get("yellow_bbox")
            extra = "" if not yb else " yellow=%dx%d ratio=%.2f" % (yb["width"], yb["height"], yb["aspect"])
            print("%s %dx%d aspect=%.3f%s" % (r["file"], r["width"], r["height"], r["aspect"], extra))
    return 0


if __name__ == "__main__":
    sys.exit(main())
