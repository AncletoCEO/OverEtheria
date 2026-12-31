#!/usr/bin/env python3
"""Reproducible AOT recompilation coverage audit for Sword of Etheria (PAL SLES_537.68).

Measures static coverage of `main` (against `decomp/symbols/main.csv` and strict
prologues), verifies 0 false entries / `stop()` calls in the rodata block
(`0x8752D8..0x9F1880`), checks all 24 MWo3 overlays + 10 `_static_init` slices,
and reports VU1 AOT program counts and unsupported instruction counts.

Usage:
    python3 scripts/audit-recomp-coverage.py --static [--check] [--json]
"""
import argparse
import binascii
import csv
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TEXT_BEGIN = 0x004C0000
DEFAULT_HEURISTIC_END = 0x008752D8
RODATA_END = 0x009F1880
HEADER = 0x40

RE_CASE = re.compile(r"\bcase\s+\d+u?\s*:\s*goto\s+L_([0-9A-Fa-f]{8})\s*;")
RE_LABEL = re.compile(r"\bL_([0-9A-Fa-f]{8})\s*:")
RE_STOP = re.compile(r'\bstop\s*\(\s*[^,]+,\s*0x([0-9A-Fa-f]+)u?\s*,\s*"([^"]*)"')
RE_UNIT_MAIN = re.compile(r"^unit_[0-9A-Fa-f]+\.cpp$")
RE_UNIT_OVL = re.compile(r"^m_([0-9A-Fa-f]{8}_[0-9A-Fa-f]{8})_unit_[0-9A-Fa-f]+\.cpp$")
RE_VU_ENTRY = re.compile(r"^\s*void\s+vu1_([0-9A-Fa-f]{16})\s*\(", re.MULTILINE)


def load_elf_exec(elf_path):
    data = Path(elf_path).read_bytes()
    phoff, = struct.unpack_from("<I", data, 28)
    phentsize, phnum = struct.unpack_from("<HH", data, 42)
    segs = []
    for i in range(phnum):
        p_type, p_off, p_va, _, p_fsz, _, p_fl, _ = struct.unpack_from("<8I", data, phoff + i * phentsize)
        if p_type == 1 and p_fsz and (p_fl & 1):
            segs.append((p_va, data[p_off:p_off + p_fsz]))
    return segs


def elf_word(segs, addr):
    for base, buf in segs:
        if base <= addr and addr + 4 <= base + len(buf):
            return struct.unpack_from("<I", buf, addr - base)[0]
    return None


def audit_generated_main(generated_dir, elf_path, main_csv_path, text_begin, heuristic_end, rodata_end):
    gen = Path(generated_dir)
    main_entries = set()
    main_labels = set()
    stops_text = []
    stops_rodata = []
    stops_post = []
    main_units = sorted(p for p in gen.glob("unit_*.cpp") if RE_UNIT_MAIN.match(p.name))

    for p in main_units:
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in RE_CASE.finditer(text):
            main_entries.add(int(m.group(1), 16))
        for m in RE_LABEL.finditer(text):
            main_labels.add(int(m.group(1), 16))
        for sm in RE_STOP.finditer(text):
            pc = int(sm.group(1), 16)
            item = (hex(pc), sm.group(2), p.name)
            if text_begin <= pc < heuristic_end:
                stops_text.append(item)
            elif heuristic_end <= pc < rodata_end:
                stops_rodata.append(item)
            else:
                stops_post.append(item)

    # Also read dispatch.cpp (or table files) for registered entry points in switch tables
    for extra in sorted(gen.glob("*.cpp")):
        if RE_UNIT_MAIN.match(extra.name) or extra.name.startswith("m_") or extra.name.startswith("vu1_"):
            continue
        text = extra.read_text(encoding="utf-8", errors="replace")
        for m in RE_CASE.finditer(text):
            val = int(m.group(1), 16)
            if text_begin <= val < 0x01000000:
                main_entries.add(val)

    csv_addrs = []
    with open(main_csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            csv_addrs.append(int(row["address"], 16))

    covered_csv = [a for a in csv_addrs if a in main_entries or a in main_labels]
    missing_csv = [hex(a) for a in csv_addrs if a not in main_entries and a not in main_labels]

    # Strict stack prologues after jr ra in main .text
    segs = load_elf_exec(elf_path)
    prologues_total = 0
    prologues_covered = 0
    for pc in range(text_begin + 8, heuristic_end, 4):
        w = elf_word(segs, pc)
        if w is None or (w & 0xFFFF8000) not in (0x27BD8000, 0x67BD8000):
            continue
        at = pc - 4
        while at > text_begin + 4 and (pc - at) < 20 and elf_word(segs, at) == 0:
            at -= 4
        if elf_word(segs, at) == 0x03E00008 or elf_word(segs, at - 4) == 0x03E00008:
            prologues_total += 1
            if pc in main_entries or pc in main_labels:
                prologues_covered += 1

    rodata_entries = [a for a in main_entries if heuristic_end <= a < rodata_end]
    rodata_labels = [a for a in main_labels if heuristic_end <= a < rodata_end]
    gap_6c1d60_covered = (0x006C1D60 in main_entries or 0x006C1D60 in main_labels)
    post_rodata_covered = sorted(a for a in main_entries if a >= rodata_end)

    return {
        "units": len(main_units),
        "entries_total": len(main_entries),
        "labels_total": len(main_labels),
        "main_csv_total": len(csv_addrs),
        "main_csv_covered": len(covered_csv),
        "main_csv_missing_sample": missing_csv[:20],
        "prologues_total": prologues_total,
        "prologues_covered": prologues_covered,
        "gap_006C1D60_covered": gap_6c1d60_covered,
        "rodata_entries": len(rodata_entries),
        "rodata_labels": len(rodata_labels),
        "stops_in_text": len(stops_text),
        "stops_in_text_detail": stops_text,
        "stops_in_rodata": len(stops_rodata),
        "stops_in_post": len(stops_post),
        "post_rodata_entries": len(post_rodata_covered),
    }


def audit_overlays(overlays_dir, generated_dir):
    ovl_dir = Path(overlays_dir)
    gen = Path(generated_dir)

    mwo_files = []
    init_files = []
    for p in sorted(ovl_dir.glob("*.bin")):
        blob = p.read_bytes()
        if len(blob) >= HEADER and blob[:4] == b"MWo3":
            _ident, base, text_sz, dsize, _bss = struct.unpack_from("<5I", blob, 4)
            if not text_sz or HEADER + text_sz > len(blob):
                continue
            name = blob[0x20:0x40].split(b"\x00")[0].decode("ascii", "replace")
            nonzero_words = sum(
                1 for off in range(HEADER, HEADER + text_sz, 4)
                if struct.unpack_from("<I", blob, off)[0] != 0
            )
            mwo_files.append({
                "stem": p.stem,
                "name": name,
                "base": base,
                "text_words": text_sz // 4,
                "nonzero_words": nonzero_words,
            })
        elif len(blob) == 0x400:
            init_files.append(p.stem)

    # Collect generated labels per overlay stem
    labels_by_stem = {}
    entries_by_stem = {}
    for p in sorted(gen.glob("m_*_unit_*.cpp")):
        m = RE_UNIT_OVL.match(p.name)
        if not m:
            continue
        stem = m.group(1)
        text = p.read_text(encoding="utf-8", errors="replace")
        lset = labels_by_stem.setdefault(stem, set())
        eset = entries_by_stem.setdefault(stem, set())
        for lm in RE_LABEL.finditer(text):
            lset.add(int(lm.group(1), 16))
        for cm in RE_CASE.finditer(text):
            eset.add(int(cm.group(1), 16))

    # Group MWo3 files by module name so runtime RAM captures with identical code
    # signature (deduplicated by eerecomp) count once per distinct MWo3 module.
    by_name = {}
    for info in mwo_files:
        stem = info["stem"]
        lset = labels_by_stem.get(stem, set())
        eset = entries_by_stem.get(stem, set())
        entry = {
            "name": info["name"],
            "stem": stem,
            "base": hex(info["base"]),
            "text_words": info["text_words"],
            "nonzero_words": info["nonzero_words"],
            "entries": len(eset),
            "labels": len(lset),
        }
        prev = by_name.get(info["name"])
        if prev is None or entry["labels"] > prev["labels"]:
            by_name[info["name"]] = entry

    per_overlay = [by_name[k] for k in sorted(by_name)]
    missing_mwo_gen = [e["name"] for e in per_overlay if e["labels"] == 0 and e["entries"] == 0]

    inits_generated = [s for s in init_files if s in labels_by_stem or s in entries_by_stem]
    return {
        "mwo3_files": len(mwo_files),
        "mwo3_count": len(per_overlay),
        "mwo3_generated": len(per_overlay) - len(missing_mwo_gen),
        "mwo3_missing_generated": missing_mwo_gen,
        "static_init_files": len(init_files),
        "static_init_generated": len(inits_generated),
        "overlays": per_overlay,
    }


def audit_vu1(generated_dir):
    gen = Path(generated_dir)
    table = gen / "vu1_table.cpp"
    programs = 0
    if table.is_file():
        programs = len(RE_VU_ENTRY.findall(table.read_text(encoding="utf-8", errors="replace")))
    vu_files = sorted(gen.glob("vu1_*.cpp"))
    unsupported = 0
    dispatch_jpc = 0
    fallout_next = 0
    for p in vu_files:
        if p.name == "vu1_table.cpp":
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        unsupported += t.count("unsupported_insn")
        dispatch_jpc += t.count("dispatch_jpc")
        fallout_next += t.count("fallout_next")
    return {
        "compiled_programs": programs,
        "vu1_cpp_files": len(vu_files),
        "unsupported_insns": unsupported,
        "dispatch_jpc_exits": dispatch_jpc,
        "fallout_next_exits": fallout_next,
    }


def run_eerecomp_dry(eerecomp, elf, entries, overlays, heuristic_end):
    cmd = [
        str(eerecomp), str(elf),
        "--entries", str(entries),
        "--overlays", str(overlays),
        "--heuristic-end", hex(heuristic_end),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "returncode": proc.returncode,
        "stdout": [line.strip() for line in proc.stdout.splitlines() if line.strip()],
        "stderr": [line.strip() for line in proc.stderr.splitlines() if line.strip()],
    }


def check_gates(report):
    failures = []
    m = report["main"]
    o = report["overlays"]
    v = report["vu1"]

    if m["main_csv_covered"] < m["main_csv_total"]:
        failures.append(f"main.csv coverage {m['main_csv_covered']}/{m['main_csv_total']} (< 100%)")
    if m["prologues_covered"] < m["prologues_total"]:
        failures.append(f"strict prologues {m['prologues_covered']}/{m['prologues_total']} (< 100%)")
    if not m["gap_006C1D60_covered"]:
        failures.append("gap 0x006C1D60 not covered")
    if m["rodata_entries"] > 0 or m["rodata_labels"] > 0:
        failures.append(f"rodata polluted: entries={m['rodata_entries']}, labels={m['rodata_labels']}")
    if m["stops_in_rodata"] > 0:
        failures.append(f"false stop() in rodata: {m['stops_in_rodata']}")
    allowed_stops = {"Tlbwi", "Tlbwr", "Tlbr", "Tlbp"}
    bad_text_stops = [s for s in m["stops_in_text_detail"] if s[1] not in allowed_stops]
    if bad_text_stops:
        failures.append(f"unexpected non-TLB stop() in main .text: {bad_text_stops}")
    if m["post_rodata_entries"] == 0:
        failures.append("post-rodata static constructors not covered")
    if o["mwo3_count"] < 24:
        failures.append(f"MWo3 overlays registered: {o['mwo3_count']} (< 24)")
    if o["mwo3_generated"] < o["mwo3_count"]:
        failures.append(f"MWo3 overlays missing in generated C++: {o['mwo3_missing_generated']}")
    if o["static_init_generated"] < 10:
        failures.append(f"_static_init generated: {o['static_init_generated']} (< 10)")
    if v["unsupported_insns"] > 0:
        failures.append(f"VU1 unsupported instructions: {v['unsupported_insns']}")
    if "eerecomp_dry" in report and report["eerecomp_dry"]["returncode"] != 0:
        failures.append(f"eerecomp dry-run failed with code {report['eerecomp_dry']['returncode']}")
    return failures


def format_markdown(report, failures):
    m = report["main"]
    o = report["overlays"]
    v = report["vu1"]
    lines = [
        "# AOT Recompilation Coverage Audit",
        "",
        "## Summary",
        "",
        "| Metric | Measured | Gate |",
        "|---|---:|---|",
        f"| `main.csv` coverage | {m['main_csv_covered']}/{m['main_csv_total']} | 100 % |",
        f"| Strict prologues (`main`) | {m['prologues_covered']}/{m['prologues_total']} | 100 % |",
        f"| Gap `0x006C1D60` covered | {'yes' if m['gap_006C1D60_covered'] else 'NO'} | yes |",
        f"| Post-rodata entries (`>= 0x9F1880`) | {m['post_rodata_entries']} | > 0 |",
        f"| False entries in `rodata` | {m['rodata_entries']} | 0 |",
        f"| False `stop()` in `rodata` | {m['stops_in_rodata']} | 0 |",
        f"| `stop()` in `main` `.text` | {m['stops_in_text']} (TLB only) | 0 non-TLB |",
        f"| `main` generated units | {m['units']} | — |",
        f"| `MWo3` overlays registered / generated | {o['mwo3_count']} / {o['mwo3_generated']} | 24 / 24 |",
        f"| `_static_init` slices registered / generated | {o['static_init_files']} / {o['static_init_generated']} | >= 10 |",
        f"| VU1 AOT compiled programs | {v['compiled_programs']} | > 0 |",
        f"| VU1 unsupported instructions | {v['unsupported_insns']} | 0 |",
        f"| VU1 `dispatch_jpc` / `fallout_next` exits | {v['dispatch_jpc_exits']} / {v['fallout_next_exits']} | info |",
    ]
    if "eerecomp_dry" in report:
        lines.append("")
        lines.append("## `eerecomp` dry-run")
        lines.append("")
        for s in report["eerecomp_dry"]["stdout"]:
            lines.append(f"- `{s}`")
    lines.append("")
    if failures:
        lines.append("## Gate Status: FAIL")
        for f in failures:
            lines.append(f"- {f}")
    else:
        lines.append("## Gate Status: PASS")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit AOT recompilation coverage for Sword of Etheria")
    ap.add_argument("--runtime", default=str(ROOT / "tools" / "ps2-native-recomp"),
                    help="path to ps2-native-recomp checkout")
    ap.add_argument("--game-id", default="sword", help="game id under games/ and generated/")
    ap.add_argument("--symbols", default=str(ROOT / "decomp" / "symbols" / "main.csv"),
                    help="path to main.csv")
    ap.add_argument("--eerecomp", default=None, help="path to eerecomp binary (auto-detected if omitted)")
    ap.add_argument("--heuristic-end", default=hex(DEFAULT_HEURISTIC_END), help="heuristic end hex")
    ap.add_argument("--static", action="store_true", help="run static audit over generated C++ and eerecomp dry-run")
    ap.add_argument("--check", action="store_true", help="exit non-zero if any coverage gate fails")
    ap.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = ap.parse_args(argv)

    rt = Path(args.runtime)
    game_dir = rt / "games" / args.game_id
    gen_dir = rt / "generated" / args.game_id
    elf_path = game_dir / "disc" / "SLES_537.68"
    entries_path = game_dir / "entries.txt"
    overlays_dir = game_dir / "overlays"
    heuristic_end = int(args.heuristic_end, 16)

    if not elf_path.is_file():
        print(f"error: ELF not found: {elf_path}", file=sys.stderr)
        return 2
    if not gen_dir.is_dir():
        print(f"error: generated directory not found: {gen_dir}", file=sys.stderr)
        return 2

    report = {
        "main": audit_generated_main(
            gen_dir, elf_path, args.symbols, DEFAULT_TEXT_BEGIN, heuristic_end, RODATA_END
        ),
        "overlays": audit_overlays(overlays_dir, gen_dir),
        "vu1": audit_vu1(gen_dir),
    }

    eerecomp_bin = Path(args.eerecomp) if args.eerecomp else None
    if eerecomp_bin is None:
        for cand in (rt / "build" / "tools" / "eerecomp", rt / "build" / "runtime" / "eerecomp"):
            if cand.is_file():
                eerecomp_bin = cand
                break
    if eerecomp_bin and eerecomp_bin.is_file():
        report["eerecomp_dry"] = run_eerecomp_dry(
            eerecomp_bin, elf_path, entries_path, overlays_dir, heuristic_end
        )

    failures = check_gates(report)
    report["failures"] = failures
    report["pass"] = len(failures) == 0

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_markdown(report, failures))

    if args.check and failures:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
