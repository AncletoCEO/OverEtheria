# Port status

[ English | [Español](es/STATUS.md) ]

> Technical report generated from [`status/port_status.json`](status/port_status.json) and
> [`status/modules_tree.json`](status/modules_tree.json). The decomp numbers come from
> `decomp/modules.json` and `decomp/symbols/*.csv`. Regeneration:
> `python scripts/generate-status.py`. Dashboard: GitHub Pages (`site/`).

## Summary

**The game boots and runs natively** on `ps2-native-recomp`: video menu, memory card
dialog, main menu, cutscene, gameplay entry, music and sound effects. It is not yet
playable end to end: the 25 missions still need registering, and camera and end of mission
need polishing.

| Metric | Value | Evidence |
|---|---:|---|
| Catalogued functions | 13,740 | `decomp/symbols/` (8,815 `main` + 4,925 overlays) |
| `MWo` overlays | 25 (24 with code) | `decomp/modules.json` |
| Decomp coverage in overlays | 98.81% | `decomp/analysis/decompilation-summary.md` |
| `.text` covered | 8,017,984 B | `main` 5,667,968 + `OL.BIN` 2,350,016 |
| Published platforms | Windows x86-64, Linux x86-64 | release v0.1.10 |
| PS Vita | pending | `aspec/changes/vita-native-port/` |

## By platform

| Platform | Status | Evidence |
|---|---|---|
| Windows x86-64 | working | `OverEtheria-0.1.10-windows-x86_64.zip` (v0.1.10) |
| Linux x86-64 | working | `OverEtheria-0.1.10-linux-x86_64.AppImage` (v0.1.10) |
| PS Vita | pending | requires a 100% AOT build and registered overlays |

CI: `.github/workflows/release.yml` builds and packages both platforms.

## By runtime subsystem

| Subsystem | Status | Measurement / evidence |
|---|---|---|
| `0x100000` code window | working | `[ee-live] switched in the library of window 0x00100000` (commit `5385d82`) |
| `MWo3` header | working | `menu.bin` loaded verbatim; executable text only (`5385d82`) |
| Prologues as seeds | working | every `addiu sp,sp,-N` seeded as an entry (`5385d82`) |
| Live translation | working | 480 s without `missing code`, 36–50 fps (`docs/analysis/07-runtime-nativo.md`) |
| Mission overlays | pending | only `menu.bin` registered |
| ISO boot and extraction | working | 87 files, 4.5 GB; the ISO can be deleted (`c7e4f0c`) |
| Folder mode (`--disc`) | working | `read(lba,count)` from the file that contains it (`c7e4f0c`) |
| Video and presentation | working | 3D scene, portraits and dialogue (`5385d82`) |
| Portable render backend | pending | `docs/roadmap.md` phase 6 |
| Audio (SPU2) | working | ADMA music and effects; release leak fixed, 23 → 1 stuck voices (`docs/analysis/09-audio-spu2.md`) |
| Input (pad / 26 actions) | working | measured button sequence; `keys.ini` (`5385d82`, `fa17b56`) |
| Memory card | working | 8 MB card; the game offers `Load Game` (`5385d82`) |
| Savestates | working | `--load-state` resumes in gameplay (`1d5ea75`) |
| Post-tutorial save | pending | the game does not save until the tutorial ends |
| Five languages (EN/FR/DE/IT/ES) | working | text and accents rendered (`5385d82`) |
| NTSC 60 Hz / PAL 50 Hz | working | `SetGsCrt mode 0x2` → 60 fps; `0x3` → ~50 fps |
| Japanese version (`Oz`) | working | builds (223 units) and shows the «OZ» attract at 60 fps (`5f7efe4`) |
| Launcher | working | prepares and launches from the ISO (`fa17b56`) |

## MWo modules

Per-module totals computed from `decomp/modules.json` plus the CSVs. Full table in
[`status/modules_tree.json`](status/modules_tree.json); treemap in
[`status/modules_status.svg`](status/modules_status.svg).

| Module | Base | Functions | Coverage |
|---|---|---|---|
| `main` | `0x4c0000` | 8,815 | 62.6% |
| `menu` | `0x100000` | 1,029 | 98.79% |
| `prg_player_0` | `0x100000` | 269 | 98.75% |
| `mission01` | `0x154000` | 29 | 100.0% |
| `mission20` | `0x154000` | 564 | 96.75% |
| `mission12` | `0x154000` | 322 | 96.91% |
| `mission21` | `0x154000` | 314 | 96.69% |
| `mission09` | `0x154000` | 271 | 99.52% |
| `mission15`–`mission25` | `0x154000` | … | 96.7–100% |
| `mission98` | `0x154000` | 0 | stub (192 B of zeros) |

Each overlay's coverage is in `decomp/analysis/decompilation-summary.md` and in the
generated `modules_tree.json`. `main` measures 62.6% because it covers 8,815 functions out
of 9,318 discoverable ones; the rest are 50.8 KB of code gaps. The Ghidra measurement in
`decomp/analysis/main-coverage.md` reports 61.69% for the same baseline (different metric:
bytes discovered over the ELF `.text`).

## Gaps and known issues

- **Missions**: only the start of a mission is playable; `mission01` is the only flow with
  measured gameplay. The other 24 are not registered at runtime.
- **End of mission and camera**: not measured (`docs/roadmap.md` phase 4).
- **Saving**: the card is detected and `Load Game` shows up, but the manual gate of saving
  and reloading after the tutorial is missing.
- **Vita port**: blocked by the live compiler (`<dlfcn.h>`/`<spawn.h>`) and by overlays
  that are not precompiled; see `aspec/changes/vita-native-port/proposal.md`.
- **`main` at 61.69%**: reference-discovery debt, not lost code.

## Reproduction

```bash
# regenerate artifacts and verify
python scripts/generate-status.py
python scripts/generate-status.py --check

# decomp measurement
node scripts/summarize-decomp.mjs
node scripts/validate-decomp.mjs

# runtime/game validation (unit tests, .psu save import, scenario runner)
# see docs/analysis/10-validacion.md
```

Every claim in this report references a commit or a document with its command; if
`--check` fails, the report and the dashboard drifted from the sources.
