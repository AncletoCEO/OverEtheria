# Port status

[ English | [Español](es/STATUS.md) ]

> Technical report generated from [`status/port_status.json`](status/port_status.json) and
> [`status/modules_tree.json`](status/modules_tree.json). The decomp numbers come from
> `decomp/modules.json` and `decomp/symbols/*.csv`. Regeneration:
> `python scripts/generate-status.py`. Dashboard: GitHub Pages (`site/`).

## Summary

**The game boots and runs natively** on `ps2-native-recomp`: video menu, memory card
dialog, main menu, cutscene, gameplay entry, Chapters 1–20 (Chapter 19 with three
entries) and the extra stages (`Soldados de OZ!`, `Caín`) from the 100% save, Japanese
`Oz` (windowed and headless), music and sound effects, plus a real memory-card save and
reload. Widescreen 16:9 uses real Hor+ FOV with the 2D HUD/dialogue in a 4:3 safe area
(or full-width HUD mode), FMV/menus and chapter title cards with a clean black pillarbox,
and opt-in HD 2D textures for title-card illustrations; the launcher exposes the HUD mode,
the opt-in runtime upscale of FMV/HUD 2D sampling and HD 2D textures (all off by default). It is
not yet playable end to end: the end-of-mission flow, the remaining galleries and the
mission overlays not yet registered are still pending.

| Metric | Value | Evidence |
|---|---:|---|
| Catalogued functions | 13,740 | `decomp/symbols/` (8,815 `main` + 4,925 overlays) |
| `MWo` overlays | 25 (24 with code) | `decomp/modules.json` |
| Decomp coverage in overlays | 98.81% | `decomp/analysis/decompilation-summary.md` |
| `.text` covered | 8,017,984 B | `main` 5,667,968 + `OL.BIN` 2,350,016 |
| Published platforms | Windows x86-64, Linux x86-64 | release v1.0.5 |
| PS Vita | pending | `aspec/changes/archive/2026-12-26-vita-native-port/` |

## By platform

| Platform | Status | Evidence |
|---|---|---|
| Windows x86-64 | working | `OverEtheria-1.0.5-windows-x86_64.zip` (v1.0.5) |
| Linux x86-64 | working | `OverEtheria-1.0.5-linux-x86_64.AppImage` (v1.0.5) |
| PS Vita | pending | requires a 100% AOT build and registered overlays |

CI: `.github/workflows/release.yml` builds and packages both x86-64 platforms.

## By runtime subsystem

| Subsystem | Status | Measurement / evidence |
|---|---|---|
| `0x100000` code window | working | `[ee-live] switched in the library of window 0x00100000` (commit `5385d82`) |
| `MWo3` header | working | `menu.bin` loaded verbatim; executable text only (`5385d82`) |
| Prologues as seeds | working | every `addiu sp,sp,-N` seeded as an entry (`5385d82`) |
| Live translation | working | 480 s without `missing code`, 36–50 fps (`docs/analysis/07-runtime-nativo.md`) |
| Mission overlays | working | 24/24 `MWo` code overlays registered AOT from `OL.BIN` (35 `.bin`, 192,111 entries); 7/7 headless scenes + `state-stages`→Ch. 2 PASS with `PS2_EE_LIVE=0` (`9e99179`, `11-rendimiento.md`) |
| Native runtime performance | working | 1×: `chapter1` 27.54→55.80 fps (2.03×), `chapter2` 35.35→63.67 fps, `play` 30.70→57.28 fps, `modes` 108.28→116.84 fps; 3× `UPSCALE2D=1`: `movie` 11.28→19.88 fps (1.76×), `chapter1` 7.75→12.34 fps; generic `ram_spin_watch` −14 to −53 % CPU (`unit_0089` 12.7→1.7 % `ch1`, 25.0→1.1 % `modes`); 8/8 CI tests, 33/33 Python tests (`30311ed`, `9e99179`, `98a29cf`, `11-rendimiento.md`) |
| ISO boot and extraction | working | 87 files, 4.5 GB; the ISO can be deleted (`c7e4f0c`) |
| Folder mode (`--disc`) | working | `read(lba,count)` from the file that contains it (`c7e4f0c`) |
| Video and presentation | working | 3D scene, portraits/dialogue; internal resolution 1×–6×, filters integer/bilinear/CAS; 16:9 Hor+ with HUD 4:3 safe area / `--hud-wide`; FMV/menus pillarbox; 4:3 FMV pillarbox in `none`/`realtime`/`hd` (measured 512×320 band, `PS2_TRACE_MOVIE`/`PS2_TRACE_BLIT`) and chapter title cards in 16:9 safe and `--hud-wide` (5/6/7 cards, 2D cover + prims2d detector); exact opaque-blend VRAM read skip (`gs.wgsl`) + full-screen opaque-cover dead-pass culling (`gpu.cpp`, RX 6600 6× `27.9→4.97 ms` GPU = `7.7×` net speedup, 0 window hitches, bit-for-bit parity); opt-in HD 2D textures (`PS2_HD_TEXTURES`, canonical hash + extended `decoded`, direct `INTER.BIN` extractor to `1234×1234` for 448 visible rows, launcher one-click generator); opt-in FMV/HUD 2D upscale (`PS2_UPSCALE2D`) and 3 FMV quality modes (`PS2_FMV_MODE=none\|realtime\|hd`: deblock+EASU/RCAS decoupling `2×–6×`, live `ffmpeg` HD pipe with SCR sync + RCAS 4-tap and fallback) (`ce4c937`, `c8e70aa`, `f68b3cf`, `0bb09a4`, `fe09e7f`, `a168bc5`, `8aa858e`, `12-fmv-modes.md`, `13-fmv-pillarbox-titlecards.md`, `14-titlecards-generator-and-perf.md`) |
| Portable render backend | pending | `docs/roadmap.md` phase 6 |
| Audio (SPU2) | working | ADMA music/effects; release leak fixed, 23 → 1 stuck voices; `PS2_TRACE_SPU2` + `REVERB=0` control PASS 10000 frames (`09-audio-spu2.md`, `abc243a`) |
| Input (pad / 26 actions) | working | measured button sequence; `keys.ini` (`5385d82`, `fa17b56`) |
| Memory card | working | 8 MB card; `Load Game` + real save/reload on the 100% card (`3e96fc1`, `d9f14b1`) |
| Savestates | working | `--load-state` resumes in gameplay (`1d5ea75`) |
| Post-tutorial save | partial | Modo Bonific.→Guardar wrote 99 pages/9 erases, ECC fine; `Load Game` shows NO.01 36:03; new-game/tutorial and JP save pending |
| Five languages (EN/FR/DE/IT/ES) | working | text and accents rendered (`5385d82`) |
| NTSC 60 Hz / PAL 50 Hz | working | `SetGsCrt mode 0x2` → 60 fps; `0x3` → ~50 fps |
| Japanese version (`Oz`) | working | 291 units / 3 overlays; window and headless menu/prologue/gameplay with combos; PAL/JA differences documented (`fe73c76`, `4c19cc0`) |
| Launcher | working | prepares/launches from ISO; Linux ISO picker; Video tab 1×–6× + filter + HUD safe/wide + «Upscale FMV & HUD» + 3 FMV modes + one-click `ffmpeg` HD pack generator (`--scale 2`) + opt-in HD 2D textures (toggle, PNG count, one-click `INTER.BIN` generator with live progress/log, open/create `hd-textures`, `PS2_HD_TEXTURES=1` + dir); wrapped hints + scroll; MD5 validation of the user ISO; progress/exact error; CLI smoke tests (`58834ce`, `c5bbd85`, `2c04dcb`, `13-fmv-pillarbox-titlecards.md`, `14-titlecards-generator-and-perf.md`) |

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

- **Missions**: Prologue, Aventura de secuaces, Chapters 1–20 (Chapter 19 with three
  entries) and both extra stages (`Soldados de OZ!`, `Caín`) have measured gameplay;
  all 24 stage-select entries are validated. The remaining mission overlays are pending.
- **End of mission and camera**: camera (right stick), combat, tick 50/60 Hz,
  pause/resume and the pause state in the log (`PS2_TRACK=00A27CF4,4`) are measured in
  Prologue/Chapters; collisions are measured in Chapter 2; end-of-mission and JP
  HUD/mission label/completion are pending.
- **ISO validation**: `scripts/check-iso-md5.py` validates the user ISO MD5 (PAL, JP,
  UNDUB) before `prepare-game` builds; `release.yml` job `verify` runs the table and its
  6 tests and the release notes publish the hashes.
- **Saving**: real save/reload from the 100% card is verified (99 page writes, ECC fine,
  Load Game 36:03); new-game/tutorial save and JP card save are still pending (JP save
  screen showed only the logo, 0 writes).
- **Japanese**: windowed and headless boot/menu/prologue/gameplay work without
  `ee-live`/`missing code`; JP save screen and PAL/JA differences are recorded in
  `07-runtime-nativo.md` (`4c19cc0`).
- **Known DIFF**: `vu/lower/efu` (13/223 lines, last bits of EFU approximations) is
  accepted in `KNOWN_DIFF`; 54 PASS, 1 DIFF, 0 HANG/FAIL across 55 autotests.
- **Port to Vita**: blocked by the live compiler (`<dlfcn.h>`/`<spawn.h>`) and by
  overlays not precompiled; see `aspec/changes/archive/2026-12-26-vita-native-port/proposal.md`.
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
