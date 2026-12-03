#!/usr/bin/env python3
"""Registers an `MWo` overlay from OL.BIN for ps2-native-recomp.

    python scripts/register-overlay.py OL.BIN menu.bin games/oz/overlays

Does what was done by hand for the PAL version:

1. finds the module by name in `OL.BIN` and copies the full blob
   (header + text + data) to `<overlays>/<base>_<crc>.bin`, which the runtime
   loads exactly as it sits in RAM;
2. also writes a small image at the `_static_init` address, because that code lives
   in the data area and the translator only analyzes the text range;
3. prints to stdout the entries for `entries.txt`:
   - one per word of the text range,
   - one for the `_static_init` module.

The MWo3 header is used by the runtime patch to know where the text starts and ends;
no size has to be passed by hand.
"""
import binascii
import os
import struct
import sys

HEADER = 0x40


def modules(data):
    at = 0
    while True:
        at = data.find(b'MWo', at)
        if at < 0:
            return
        if at + HEADER <= len(data) and data[at + 3] in (ord('1'), ord('2'), ord('3')):
            ident, base, text, dsize, bss = struct.unpack_from('<5I', data, at + 4)
            name = data[at + 0x20:at + 0x40].split(b'\x00')[0].decode('ascii', 'replace')
            if 0x100000 <= base <= 0x200000 and text and name:
                yield {
                    'at': at,
                    'id': ident,
                    'base': base,
                    'text': text,
                    'data': dsize,
                    'bss': bss,
                    'static_init': struct.unpack_from('<I', data, at + 0x18)[0],
                    'static_init_end': struct.unpack_from('<I', data, at + 0x1C)[0],
                    'name': name,
                }
        at += 1


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    ol_path, wanted, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
    data = open(ol_path, 'rb').read()
    module = next((m for m in modules(data) if m['name'].lower() == wanted.lower()), None)
    if not module:
        sys.exit('%s is not in %s' % (wanted, ol_path))
    size = HEADER + module['text'] + module['data']
    blob = data[module['at']:module['at'] + size]
    if len(blob) != size:
        sys.exit('the module runs past the end of the file')

    os.makedirs(out_dir, exist_ok=True)
    crc = binascii.crc32(blob) & 0xFFFFFFFF
    image = '%08X_%08X.bin' % (module['base'], crc)
    open(os.path.join(out_dir, image), 'wb').write(blob)
    print('# image %s: base 0x%x, text 0x%x, data 0x%x' %
          (image, module['base'], module['text'], module['data']), file=sys.stderr)

    init_names = []
    start, end = module['static_init'], module['static_init_end']
    if start and end > start:
        # `_static_init` is the table of function pointers to run, not the code itself:
        # in the PAL menu it is 0x1A1B20 and the one pointer inside is 0x1A1B00, where
        # the code lives. Each pointed address gets its own small image.
        offset = start - module['base']
        table = blob[offset:offset + (end - start)]
        starts = []
        for at in range(0, len(table) - 3, 4):
            target = struct.unpack_from('<I', table, at)[0]
            if module['base'] <= target < module['base'] + len(blob) and target not in starts:
                starts.append(target)
        if not starts:  # no table: the field points at the code
            starts = [start]
        for target in starts[:64]:
            code = blob[target - module['base']:target - module['base'] + 0x400]
            code += b'\x00' * ((4 - len(code) % 4) % 4)
            if len(code) < 0x400:
                code += b'\x00' * (0x400 - len(code))
            init_crc = binascii.crc32(code) & 0xFFFFFFFF
            init_name = '%08X_%08X' % (target, init_crc)
            open(os.path.join(out_dir, init_name + '.bin'), 'wb').write(code)
            init_names.append(init_name)
            print('# static init 0x%x: %s' % (target, init_name), file=sys.stderr)

    for offset in range(HEADER, HEADER + module['text'], 4):
        print('%s:%x' % (image[:-4], offset))
    for init_name in init_names:
        print('%s:0' % init_name)


if __name__ == '__main__':
    main()
