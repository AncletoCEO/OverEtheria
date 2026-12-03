#!/usr/bin/env python3
"""Generates the `entries.txt` entries of an `MWo3` overlay for ps2-native-recomp.

The ps2-native-recomp runtime translates code from known entries (direct calls,
pointers, prologues). This game's menus call many short functions through tables
built at runtime, so none of those heuristics see them and the game stops with
`missing code at ...`.

Usage:
    python scripts/make-overlay-entries.py menu.bin 00100000_46030C2F

Writes to stdout one line per word of the overlay text range:

    00100000_46030C2F:40
    00100000_46030C2F:44
    ...

The module name is that of the file in `games/<game>/overlays/` without `.bin`
(`<base>_<crc>`). They are appended to `games/<game>/entries.txt` along with the
main program entries.
"""
import struct
import sys

HEADER = 0x40


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    blob_path, module = sys.argv[1], sys.argv[2]
    blob = open(blob_path, "rb").read()
    if blob[:4] != b"MWo3":
        sys.exit("the file does not start with the MWo3 header")
    base = struct.unpack_from("<I", blob, 0x08)[0]
    text = struct.unpack_from("<I", blob, 0x0C)[0]
    if not text or HEADER + text > len(blob):
        sys.exit("the header does not describe a valid text range")
    for offset in range(HEADER, HEADER + text, 4):
        print(f"{module}:{offset:x}")
    print(f"# base 0x{base:x}, text 0x{text:x} ({len(range(HEADER, HEADER + text, 4))} words)",
          file=sys.stderr)


if __name__ == "__main__":
    main()
