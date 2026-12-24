# Roadmap

[ English | [Español](es/roadmap.md) ]

> Current phase: **0 (done) → 1**. Every phase has a measurable gate; nothing advances
> without it.

## Phase 0 — Repo and analysis ✅ (2026-11-03)

- Git repo with a `.gitignore` that excludes all game content.
- Analysis of the disc, the ELF, the overlays, the formats and the previous attempt.
- Reproducible tool: `scripts/inspect-disc.mjs`.
- Tool pins in `tools.lock.toml`.

**Gate**: `node scripts/inspect-disc.mjs --md5` reproduces the expected MD5 and the
overlay table.

## Phase 1 — Reproducible build

- Choose the toolchain (see `analysis/05-entorno.md`).
- Build `ps2_recomp` + `ps2_analyzer` from the pinned fork.
- Extract the ELF and `OL.BIN`; generate the ~18k `.cpp`; run `split_monsters.py`.
- Build the game and run it for 60 s.

**Gate**: the binary starts and emits the base logs (`vblank`, `gs:present`,
`frame-loop`) without crashing. Times and flags documented.

## Phase 2 — Visible menu

- Attack the measured lead: the single texture-upload pass processes 1 asset instead of
  6; the list of 6 UI objects (`0xA88874`) is never built.
- Method: control-flow traces + comparison with a real menu savestate.
- No triages: `SWORD_FORCE_STATE=0` and no emergency patches.

**Gate**: frame presented with `rgbNZ > 0` and the menu visible.

## Phase 3 — Overlays (the gate to the game)

- Recompile the 25 `MWo` modules with their base (`0x100000` / `0x154000`).
- Implement in the runtime:
  - `SIMB`/`MWo` loader (copy text/data, clear bss, run `_static_init`);
  - **overlay bank**: function table per module;
  - dispatch of indirect calls to the active module.
- Validate with `prg_player_0.bin` (229 KB) and `menu.bin` (369 KB).

**Gate**: the log shows `pc` inside `0x100000`/`0x154000` and the overlay runs its
recompiled code, without falling back to "function not found".

## Phase 4 — First playable level

- Load `mission01.bin` and run basic gameplay.
- Pad (real SIO2 or full HLE), camera, collisions.
- Resolve the tick timing (~9/s vs 60 fps).

**Gate**: one mission playable end to end (even with muted audio).

## Phase 5 — Per-module decompilation

Suggested order: `mission22.bin` (3,392 B) → `menu.bin` → missions.

- Versioned Ghidra project (metadata only: symbols, structs, comments).
- Names and types in `decomp/`.
- Structural verification (hash, coverage, prologues/epilogues, calls) and
  documentation of differences; byte-matching requires MWCC 2.4.x.

**Status 2026-11-03:** annotated decompilation **complete** for the 25 overlays: 24
modules with C (`mission98` empty), **4,925 functions** and **98.81%** coverage.
Semantics/names, byte-match (MWCC) and the playable runtime are missing.

**Gate**: every module has a verified function map, annotated C and documented
differences.

## Phase 6 — Portability

- Abstract the renderer (GS → modern backend) and audio (TYOSD → own mixer).
- Input and saving.
- Targets: Windows/Linux → Android/Vita → others.

**Gate**: a build without the hardware emulation layer for the menu and one mission.

## Open decisions

| Decision | Options | When |
|---|---|---|
| Toolchain | WSL2 / MSVC | before phase 1 |
| Code base | extend the legacy fork / rewrite a clean runtime | phase 1 |
| Game overrides | reuse `game_overrides.cpp` (250 hooks) / reimplement per module | phase 3 |
| Audio | resolved: emulate the SPU2 (current runtime; `analysis/09-audio-spu2.md`); offline `TYOSD` parsing discarded | — |
| Decomp | annotated / matching (if MWCC 2.4.x shows up) | phase 5 |
