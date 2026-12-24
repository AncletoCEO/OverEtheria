#!/usr/bin/env python3
"""Import a PS2 .psu save into a formatted 8 MB memory card (.ps2).

  python scripts/mc-import-psu.py SAVE.psu CARD.ps2 [--force] [--date "YYYY-MM-DD HH:MM:SS"]

The .psu layout (a single-save archive, as exported by PCSX2 / PSU tools):
  - one 512-byte directory entry header: the save folder (name, entry count, dates);
  - then, per entry, a 512-byte directory entry followed by its file data, padded to a
    1024-byte cluster boundary with 0xFF ("." and ".." carry no data).
The allocation fields stored in the .psu are zero, so this tool allocates clusters on the
card (root directory, save directory, files), writes the FAT entries and the ECC.

Card format rules follow the public documentation summarised in ps2-native-recomp's
scripts/mcformat.py (MIT; derived from mymc, public domain, and ps2sdk's mcman, AFL 2.0):
16384 pages of 512 data + 16 spare bytes, superblock at page 0, indirect FAT at 0x2000,
FAT in clusters 9-40, first allocatable cluster at 41, 1024-byte clusters. No GPL code is
used. The card is checked with `mcformat.py check` in the tests.

The input save is the user's own game data: never commit it or the generated card.
"""
import argparse
import os
import struct
import sys
import time

PAGE_SIZE = 512
SPARE_SIZE = 16
RAW_PAGE = PAGE_SIZE + SPARE_SIZE
PAGES_PER_CARD = 16384
PAGES_PER_CLUSTER = 2
PAGES_PER_BLOCK = 16
CLUSTER_SIZE = 1024
CLUSTERS_PER_CARD = PAGES_PER_CARD // PAGES_PER_CLUSTER
CLUSTERS_PER_BLOCK = PAGES_PER_BLOCK // PAGES_PER_CLUSTER
BLOCKS_PER_CARD = PAGES_PER_CARD // PAGES_PER_BLOCK
CARD_BYTES = PAGES_PER_CARD * RAW_PAGE

MAGIC = b"Sony PS2 Memory Card Format "
VERSION = b"1.2.0.0"
FAT_ALLOCATED_BIT = 0x80000000
FAT_CHAIN_END = 0xFFFFFFFF
FAT_FREE = 0x7FFFFFFF
MAX_INDIRECT_FAT_CLUSTERS = 32
INDIRECT_FAT_OFFSET = 0x2000
ENTRIES_PER_CLUSTER = CLUSTER_SIZE // 4

DIRENT_FORMAT = "<HHL8sLL8sL28x448s"
DIRENT_LENGTH = 512
DIR_ENTRIES_PER_CLUSTER = CLUSTER_SIZE // DIRENT_LENGTH

DF_READ, DF_WRITE, DF_EXECUTE, DF_DIR = 0x0001, 0x0002, 0x0004, 0x0020
DF_0400, DF_HIDDEN, DF_EXISTS = 0x0400, 0x2000, 0x8000
MODE_DOT = DF_READ | DF_WRITE | DF_EXECUTE | DF_DIR | DF_0400 | DF_EXISTS
MODE_DOTDOT = DF_WRITE | DF_EXECUTE | DF_DIR | DF_0400 | DF_HIDDEN | DF_EXISTS

SUPERBLOCK_FORMAT = "<28s12sHHHHLLLLLL8x128s128sbbxx"
SUPERBLOCK_BYTES = struct.calcsize(SUPERBLOCK_FORMAT)
CARD_TYPE_PS2 = 2
CARD_FLAGS = 0x2B


class SaveError(Exception):
    """The input .psu is not a save this tool can import."""


# --- ECC (rules from mymc / mcman; see the module docstring) --------------------------

_PARITY = [bin(b).count("1") & 1 for b in range(256)]
_COLUMN_MASKS = (0x55, 0x33, 0x0F, 0x00, 0xAA, 0xCC, 0xF0)
_COLUMN = [sum(_PARITY[b & m] << i for i, m in enumerate(_COLUMN_MASKS)) for b in range(256)]


def ecc_chunk(chunk):
    """The 3 ECC bytes of one 128-byte chunk of a page."""
    column, line0, line1 = 0x77, 0x7F, 0x7F
    for i, b in enumerate(chunk):
        column ^= _COLUMN[b]
        if _PARITY[b]:
            line0 ^= ~i
            line1 ^= i
    return bytes((column, line0 & 0x7F, line1 & 0x7F))


def ecc_page(data):
    """12 ECC bytes (4 chunks) followed by the 4 spare bytes the console leaves zero."""
    return b"".join(ecc_chunk(data[i:i + 128]) for i in range(0, PAGE_SIZE, 128)) + bytes(SPARE_SIZE - 12)


# --- card geometry ---------------------------------------------------------------------

def layout():
    first_ifc = -(-INDIRECT_FAT_OFFSET // CLUSTER_SIZE)
    allocatable = CLUSTERS_PER_CARD - (first_ifc + 2)
    fat_clusters = -(-allocatable // ENTRIES_PER_CLUSTER)
    ifc_clusters = min(-(-fat_clusters // ENTRIES_PER_CLUSTER), MAX_INDIRECT_FAT_CLUSTERS)
    if ifc_clusters == MAX_INDIRECT_FAT_CLUSTERS:
        fat_clusters = ifc_clusters * ENTRIES_PER_CLUSTER
    fat_entries = fat_clusters * ENTRIES_PER_CLUSTER
    alloc_offset = first_ifc + ifc_clusters + fat_clusters
    backup1, backup2 = BLOCKS_PER_CARD - 1, BLOCKS_PER_CARD - 2
    alloc_end = backup2 * CLUSTERS_PER_BLOCK - alloc_offset
    return dict(first_ifc=first_ifc, fat_clusters=fat_clusters, ifc_clusters=ifc_clusters,
                fat_entries=fat_entries, alloc_offset=alloc_offset, alloc_end=alloc_end,
                backup1=backup1, backup2=backup2)


def tod(when):
    """Directory-entry date (8 bytes): zero, second, minute, hour, day, month, year (year BE)."""
    return struct.pack("<xBBBBBH", when.tm_sec, when.tm_min, when.tm_hour, when.tm_mday, when.tm_mon, when.tm_year)


def tod_to_time(raw):
    """Parse an 8-byte directory-entry date; returns a struct_time or None if implausible."""
    try:
        sec, minute, hour, day, month, year = struct.unpack("<xBBBBBH", raw)
        when = time.struct_time((year, month, day, hour, minute, sec, 0, 0, -1))
        if not (2000 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
            return None
        return when
    except (struct.error, ValueError):
        return None


def dirent(mode, length, cluster, parent_entry, created, name, modified=None):
    """One 512-byte directory entry. `cluster` is relative to the first allocatable cluster."""
    if isinstance(name, str):
        name = name.encode("latin-1")
    if len(name) > 32:
        raise SaveError("name is longer than 32 bytes: %r" % name)
    name = name.ljust(32, b"\0")
    return struct.pack(DIRENT_FORMAT, mode, 0, length, created, cluster, parent_entry,
                       created if modified is None else modified, 0, name)


def parse_dirent(block):
    mode, _zero, length, created, cluster, parent_entry, modified, attribute, name = struct.unpack(DIRENT_FORMAT, block)
    return dict(mode=mode, length=length, created=created, cluster=cluster,
                parent_entry=parent_entry, modified=modified, attribute=attribute,
                name=name.split(b"\0")[0].decode("latin-1"))


def make_card(when):
    """A formatted, empty 8 MB card (same layout a console writes)."""
    lay = layout()
    data = bytearray(PAGES_PER_CARD * PAGE_SIZE)
    used = bytearray(PAGES_PER_CARD)

    def put_cluster(cluster, content):
        start = cluster * CLUSTER_SIZE
        data[start:start + len(content)] = content
        for page in range(start // PAGE_SIZE, -(-(start + len(content)) // PAGE_SIZE)):
            used[page] = 1

    ifc = [lay["first_ifc"] + lay["ifc_clusters"] + i for i in range(lay["fat_clusters"])]
    ifc += [0xFFFFFFFF] * (ENTRIES_PER_CLUSTER - len(ifc))
    put_cluster(lay["first_ifc"], struct.pack("<%dL" % ENTRIES_PER_CLUSTER, *ifc))

    fat = [FAT_FREE] * lay["fat_entries"]
    fat[0] = FAT_CHAIN_END
    for i in range(lay["alloc_end"], lay["fat_entries"]):
        fat[i] = FAT_CHAIN_END
    for n in range(lay["fat_clusters"]):
        put_cluster(ifc[n], struct.pack("<%dL" % ENTRIES_PER_CLUSTER, *fat[n * ENTRIES_PER_CLUSTER:(n + 1) * ENTRIES_PER_CLUSTER]))

    created = tod(when)
    root = dirent(MODE_DOT, 2, 0, 0, created, b".") + dirent(MODE_DOTDOT, 0, 0, 0, created, b"..")
    put_cluster(lay["alloc_offset"], root)

    ifc_list = [lay["first_ifc"] + i for i in range(lay["ifc_clusters"])] + [0] * (MAX_INDIRECT_FAT_CLUSTERS - lay["ifc_clusters"])
    superblock = struct.pack(SUPERBLOCK_FORMAT, MAGIC, VERSION, PAGE_SIZE, PAGES_PER_CLUSTER, PAGES_PER_BLOCK, 0xFF00,
                             CLUSTERS_PER_CARD, lay["alloc_offset"], lay["alloc_end"], 0, lay["backup1"], lay["backup2"],
                             struct.pack("<32L", *ifc_list), struct.pack("<32L", *([0xFFFFFFFF] * 32)), CARD_TYPE_PS2, CARD_FLAGS)
    data[0:PAGE_SIZE] = superblock + bytes(PAGE_SIZE - len(superblock))
    used[0] = 1

    out = bytearray()
    for page in range(PAGES_PER_CARD):
        if not used[page]:
            out += b"\xFF" * RAW_PAGE
        else:
            chunk = bytes(data[page * PAGE_SIZE:(page + 1) * PAGE_SIZE])
            out += chunk + ecc_page(chunk)
    return bytes(out)


class RawCard:
    """Reads and writes whole card pages (data + ECC)."""

    def __init__(self, raw):
        if len(raw) != CARD_BYTES:
            raise ValueError("not a whole card image")
        self.raw = bytearray(raw)
        self.lay = layout()

    def page_data(self, page):
        return bytes(self.raw[page * RAW_PAGE:page * RAW_PAGE + PAGE_SIZE])

    def write_page(self, page, chunk):
        if len(chunk) > PAGE_SIZE:
            raise ValueError("page overflow")
        chunk = chunk.ljust(PAGE_SIZE, b"\0")
        base = page * RAW_PAGE
        self.raw[base:base + PAGE_SIZE] = chunk
        self.raw[base + PAGE_SIZE:base + RAW_PAGE] = ecc_page(chunk)

    def read_cluster(self, cluster):
        return b"".join(self.page_data(cluster * PAGES_PER_CLUSTER + i) for i in range(PAGES_PER_CLUSTER))

    def write_cluster(self, cluster, content):
        if len(content) > CLUSTER_SIZE:
            raise ValueError("cluster overflow")
        content = content.ljust(CLUSTER_SIZE, b"\0")
        for i in range(PAGES_PER_CLUSTER):
            self.write_page(cluster * PAGES_PER_CLUSTER + i, content[i * PAGE_SIZE:(i + 1) * PAGE_SIZE])

    def set_fat(self, index, value):
        if not 0 <= index < self.lay["fat_entries"]:
            raise ValueError("FAT index out of range")
        fat_cluster = self.lay["first_ifc"] + self.lay["ifc_clusters"] + index // ENTRIES_PER_CLUSTER
        data = bytearray(self.read_cluster(fat_cluster))
        struct.pack_into("<L", data, (index % ENTRIES_PER_CLUSTER) * 4, value)
        self.write_cluster(fat_cluster, bytes(data))

    def bytes(self):
        return bytes(self.raw)


# --- .psu parsing ----------------------------------------------------------------------

def parse_psu(raw):
    """Returns (header, entries, when). Each entry has mode, length, dates, name and data."""
    if len(raw) % DIRENT_LENGTH != 0 or len(raw) < 3 * DIRENT_LENGTH:
        raise SaveError("not a .psu archive: size %d is not a whole number of 512-byte blocks (>= 3)" % len(raw))
    total_blocks = len(raw) // DIRENT_LENGTH
    header = parse_dirent(raw[:DIRENT_LENGTH])

    def check_name(entry, what):
        name = entry["name"]
        if not name or len(name) > 32 or any(c in name for c in "/\\") or name.startswith("="):
            raise SaveError("invalid %s name: %r" % (what, name))
        return name

    if header["mode"] == 0xFFFF or not header["mode"] & DF_DIR or not header["mode"] & DF_EXISTS:
        raise SaveError("header block is not a save directory entry")
    check_name(header, "save directory")
    if not 2 <= header["length"] <= 32:
        raise SaveError("save directory says %d entries; expected 2..32" % header["length"])
    when = tod_to_time(header["created"]) or tod_to_time(header["modified"])

    p = 1
    entries = []
    while p < total_blocks:
        block = raw[p * DIRENT_LENGTH:(p + 1) * DIRENT_LENGTH]
        if block == b"\xFF" * DIRENT_LENGTH:
            p += 1
            continue
        entry = parse_dirent(block)
        check_name(entry, "entry")
        if not entry["mode"] & DF_EXISTS:
            raise SaveError("entry %r does not have the exists flag" % entry["name"])
        if entry["name"] in (".", ".."):
            entry["data"] = b""
            entry_blocks = 0
        else:
            entry_blocks = PAGES_PER_CLUSTER * ((entry["length"] + CLUSTER_SIZE - 1) // CLUSTER_SIZE) if entry["length"] else 0
            start = (p + 1) * DIRENT_LENGTH
            if start + entry["length"] > len(raw):
                raise SaveError("entry %r is truncated: needs %d bytes of data" % (entry["name"], entry["length"]))
            entry["data"] = raw[start:start + entry["length"]]
        entries.append(entry)
        p += 1 + entry_blocks

    if [e["name"] for e in entries[:2]] != [".", ".."]:
        raise SaveError("the save directory must start with '.' and '..' entries")
    if len(entries) != header["length"]:
        raise SaveError("header says %d entries, archive has %d" % (header["length"], len(entries)))
    names = [e["name"] for e in entries]
    if len(set(n.lower() for n in names)) != len(names):
        raise SaveError("two entries share the same name")
    return header, entries, when


# --- import ----------------------------------------------------------------------------

def import_psu(raw_psu, when=None, verbose=False):
    """Builds a formatted card with the save from raw_psu. Returns (card_bytes, summary)."""
    header, entries, header_when = parse_psu(raw_psu)
    when = when or header_when or time.gmtime(time.time() + 9 * 3600)
    lay = layout()
    card = RawCard(make_card(when))
    alloc_offset = lay["alloc_offset"]

    files = [e for e in entries if e["name"] not in (".", "..")]
    root_clusters = 2                                    # root: ".", "..", save directory
    dir_clusters = -(-len(entries) // DIR_ENTRIES_PER_CLUSTER)
    dir_start = root_clusters
    next_index = dir_start + dir_clusters
    allocations = []
    for entry in files:
        clusters = -(-entry["length"] // CLUSTER_SIZE) if entry["length"] else 0
        allocations.append((entry, next_index, clusters))
        next_index += clusters
    if next_index > lay["alloc_end"]:
        raise SaveError("the save needs %d clusters but the card only has %d allocatable" % (next_index, lay["alloc_end"]))

    # FAT: root (indices 0, 1), save directory, files
    card.set_fat(0, FAT_ALLOCATED_BIT | 1)
    card.set_fat(1, FAT_CHAIN_END)
    chain = list(range(dir_start, dir_start + dir_clusters))
    for i, index in enumerate(chain):
        card.set_fat(index, FAT_CHAIN_END if i + 1 == len(chain) else FAT_ALLOCATED_BIT | chain[i + 1])
    for _entry, start, clusters in allocations:
        for i in range(clusters):
            card.set_fat(start + i, FAT_CHAIN_END if i + 1 == clusters else FAT_ALLOCATED_BIT | (start + i + 1))

    # Root directory: ".", "..", the save directory entry
    root_time = tod(when)
    root_entries = [
        dirent(MODE_DOT, 3, 0, 0, root_time, b"."),
        dirent(MODE_DOTDOT, 0, 0, 0, root_time, b".."),
        dirent(header["mode"], len(entries), dir_start, 2, header["created"], header["name"], header["modified"]),
    ]
    root_bytes = b"".join(root_entries).ljust(root_clusters * CLUSTER_SIZE, b"\0")
    for i in range(root_clusters):
        card.write_cluster(alloc_offset + i, root_bytes[i * CLUSTER_SIZE:(i + 1) * CLUSTER_SIZE])

    # Save directory: ".", "..", files
    allocation_by_name = {entry["name"]: (start, clusters) for entry, start, clusters in allocations}
    directory_entries = []
    for position, entry in enumerate(entries):
        if entry["name"] == ".":
            block = dirent(entry["mode"], 0, dir_start, 0, entry["created"], b".", entry["modified"])
        elif entry["name"] == "..":
            block = dirent(entry["mode"], 0, 0, 0, entry["created"], b"..", entry["modified"])
        else:
            start, _clusters = allocation_by_name[entry["name"]]
            block = dirent(entry["mode"], entry["length"], start, position, entry["created"], entry["name"], entry["modified"])
        directory_entries.append(block)
    directory_bytes = b"".join(directory_entries).ljust(dir_clusters * CLUSTER_SIZE, b"\0")
    for i in range(dir_clusters):
        card.write_cluster(alloc_offset + dir_start + i, directory_bytes[i * CLUSTER_SIZE:(i + 1) * CLUSTER_SIZE])

    # File contents
    for entry, start, clusters in allocations:
        if not clusters:
            continue
        content = entry["data"].ljust(clusters * CLUSTER_SIZE, b"\0")
        for i in range(clusters):
            card.write_cluster(alloc_offset + start + i, content[i * CLUSTER_SIZE:(i + 1) * CLUSTER_SIZE])

    summary = dict(name=header["name"], entries=len(entries), files=len(files),
                   used_clusters=next_index, allocatable=lay["alloc_end"], date=time.strftime("%Y-%m-%d %H:%M:%S", when),
                   files_list=[(e["name"], e["length"]) for e in files])
    if verbose:
        for name, length in summary["files_list"]:
            print("  %-32s %8d bytes" % (name, length))
    return card.bytes(), summary


def parse_date(text):
    try:
        return time.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise argparse.ArgumentTypeError('expected "YYYY-MM-DD HH:MM:SS", got %r' % text)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Import a PS2 .psu save into a formatted 8 MB memory card (.ps2).")
    parser.add_argument("psu", help="input .psu archive (your own save)")
    parser.add_argument("card", nargs="?", help="output .ps2 memory card (not needed with --list)")
    parser.add_argument("--force", action="store_true", help="replace the output card if it exists (it deletes its saves)")
    parser.add_argument("--date", type=parse_date, metavar='"YYYY-MM-DD HH:MM:SS"',
                        help="clock value for the formatted card (default: the save's date, else now)")
    parser.add_argument("--list", action="store_true", help="list the entries of the archive and exit")
    args = parser.parse_args(argv)
    if not args.list and not args.card:
        parser.error("the following arguments are required: card")

    try:
        with open(args.psu, "rb") as f:
            raw_psu = f.read()
    except OSError as error:
        parser.error("cannot read %s: %s" % (args.psu, error))
    try:
        if args.list:
            header, entries, when = parse_psu(raw_psu)
            print("save directory: %s (%d entries)" % (header["name"], header["length"]))
            for entry in entries:
                print("  %04X %-32s %8d bytes%s" % (entry["mode"], entry["name"], entry["length"],
                                                 "  [%s]" % entry["name"] if entry["name"] in (".", "..") else ""))
            return 0
        if os.path.exists(args.card) and not args.force:
            print("%s exists already; it may hold saves. Use --force to replace it." % args.card, file=sys.stderr)
            return 2
        card_bytes, summary = import_psu(raw_psu, args.date, verbose=True)
    except SaveError as error:
        print("cannot import %s: %s" % (args.psu, error), file=sys.stderr)
        return 1

    temp = args.card + ".tmp"
    with open(temp, "wb") as f:
        f.write(card_bytes)
    os.replace(temp, args.card)
    print("wrote %s: %d bytes (%.2f MB card), save %s, %d files, %d of %d allocatable clusters, date %s" % (
        args.card, len(card_bytes), len(card_bytes) / (1024 * 1024), summary["name"], summary["files"],
        summary["used_clusters"], summary["allocatable"], summary["date"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
