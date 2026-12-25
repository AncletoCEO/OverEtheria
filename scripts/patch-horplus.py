#!/usr/bin/env python3
"""Apply the Hor+ projection patch to the C++ generated for the game.

The game computes its projection with a 4/3 constant and stores two values; the
widescreen Hor+ patch inserts `mul.s f2, f0, f1` and stores `f2` in place of
`f0` (see docs/analysis/07-runtime-nativo.md, "Hor+"). Here the same two
instruction effects are added to the generated C++ behind `widescreen_horplus()`
so they apply only when the runtime runs with --widescreen, without touching the
extracted ELF or breaking 4:3.

Usage: patch-horplus.py <generated-dir>

It is idempotent: a file that already calls widescreen_horplus() is skipped.
"""
import re
import sys
from pathlib import Path

SITE = re.compile(
    r"(?m)"
    r"^(?P<indent>    )c\.r\[2\]\.sd\[0\] = static_cast<std::int32_t>\(0x3FAA0000u\);\n"
    r"    set32\(c\.r\[5\], c\.r\[29\]\.w\[0\] \+ (?P<off>\d+)u\);\n"
    r"    c\.r\[2\]\.d\[0\] = c\.r\[2\]\.d\[0\] \| 43691ull;\n"
    r"    c\.f\[1\] = c\.r\[2\]\.w\[0\];\n"
    r"    st32\(\(c\.r\[29\]\.w\[0\] \+ (?P=off)u\), c\.f\[0\]\);\n"
    r"    c\.f\[0\] = fp::ee::div\(c\.fcr31, c\.f\[0\], c\.f\[1\]\);\n"
    r"    st32\(\(c\.r\[29\]\.w\[0\] \+ (?P<off2>\d+)u\), c\.f\[0\]\);\n"
)


def replace_site(match):
    indent = match.group("indent")
    off = match.group("off")
    store = (
        f"{indent}if (widescreen_horplus()) {{ c.f[2] = fp::ee::mul(c.fcr31, c.f[0], c.f[1]); "
        f"st32((c.r[29].w[0] + {off}u), c.f[2]); }} else st32((c.r[29].w[0] + {off}u), c.f[0]);"
    )
    text = match.group(0)
    old_store = f"{indent}st32((c.r[29].w[0] + {off}u), c.f[0]);"
    return text.replace(old_store, store, 1)


def patch_generated(root):
    root = Path(root)
    if not root.is_dir():
        raise SystemExit(f"patch-horplus: not a directory: {root}")
    sites = files = 0
    for path in sorted(root.glob("*.cpp")):
        text = path.read_text(encoding="utf-8")
        if "widescreen_horplus()" in text:
            continue
        new, count = SITE.subn(replace_site, text)
        if count:
            path.write_text(new, encoding="utf-8", newline="\n")
            sites += count
            files += 1
    print(f"horplus: {sites} site(s) in {files} file(s) under {root}")
    return sites


def main(argv):
    if len(argv) != 2 or argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 2
    patch_generated(argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
