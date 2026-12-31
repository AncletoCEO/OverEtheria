# Documentation

[ English | [Español](es/README.md) ]

## Language map

- **English**: this index, [`roadmap.md`](roadmap.md) and the product documents at the
  repo root (`README.md`, `PRODUCT.md`, `AGENTS.md`).
- **Spanish**: `docs/es/` mirrors the product documentation
  (`docs/es/roadmap.md`, `docs/es/README.md`); `README.es.md` at the repo root is the
  Spanish replica of `README.md`.
- **Spanish, frozen**: `docs/analysis/` and `docs/formats/` are **dated measurement with
  reproduction commands**. They are kept in Spanish on purpose: translating them would
  break cross-references and the evidence trail. They are not an unfinished translation.
- **Artifacts**: `aspec/` is written in the language of the conversation, per
  `AGENTS.md` §`LOCKED: artifacts-language`.

Everything below was measured on the disc `Sword of Etheria.iso`
(MD5 `b9c5115b77b7f05fbf14a67df8d3f99d`) and the `tools/` repos.
Every document includes how to reproduce the measurement.

## Analysis

| Document | Content |
|---|---|
| [`analysis/00-resumen.md`](analysis/00-resumen.md) | TL;DR, key numbers and findings |
| [`analysis/01-disco.md`](analysis/01-disco.md) | ISO content, sizes and formats |
| [`analysis/02-ejecutable-y-overlays.md`](analysis/02-ejecutable-y-overlays.md) | ELF, memory map, `MWo` and `SIMB` overlays |
| [`analysis/03-intento-anterior.md`](analysis/03-intento-anterior.md) | What the previous recomp achieved, where it got stuck and what is already refuted |
| [`analysis/04-estrategia-decomp.md`](analysis/04-estrategia-decomp.md) | Recompile vs decompile; what is viable and in what order |
| [`analysis/05-entorno.md`](analysis/05-entorno.md) | Machine, installed/missing toolchain and estimates |
| [`analysis/06-herramientas.md`](analysis/06-herramientas.md) | Verdict per tool (REA, PS2Recomp, Ghidra, PCSX2) |
| [`analysis/07-runtime-nativo.md`](analysis/07-runtime-nativo.md) | Native runtime: build, patches, measurement and reproduction |
| [`analysis/09-audio-spu2.md`](analysis/09-audio-spu2.md) | SPU2 audio: missing effects (issue #16), capture and analysis |
| [`analysis/10-validacion.md`](analysis/10-validacion.md) | Runtime/game validation: unit tests, `.psu` save import, Load Game flow and scenario runner |
| [`analysis/12-fmv-modes.md`](analysis/12-fmv-modes.md) | FMV quality modes (`none`/`realtime`/`hd`), HD pack and performance measurements |
| [`analysis/13-fmv-pillarbox-titlecards.md`](analysis/13-fmv-pillarbox-titlecards.md) | FMV 4:3 pillarbox, chapter title cards and HD 2D textures measurements |
| [`analysis/14-titlecards-generator-and-perf.md`](analysis/14-titlecards-generator-and-perf.md) | Direct `INTER.BIN` HD title cards generator and occluded pass culling performance |
| [`portmaster.md`](portmaster.md) | Handheld ARM64 / BananaOS / PortMaster port (paused): build, AOT, device notes, measurements and previous launcher |
| [`widescreen.md`](widescreen.md) ([Español](es/widescreen.md)) | 16:9 widescreen guide: Hor+ FOV, 4:3 HUD safe area, pillarbox and full-width HUD |

## Formats

| Document | Content |
|---|---|
| [`formats/simb.md`](formats/simb.md) | `SIMB` container (assets and overlays) |
| [`formats/mwo.md`](formats/mwo.md) | `MWo` overlay header |
| [`formats/tyosd.md`](formats/tyosd.md) | `TYOSD` audio file |

## Plan

- [`roadmap.md`](roadmap.md): phases, deliverables and gates.

## Status

- [`STATUS.md`](STATUS.md): technical report by platform, subsystem and module.
- [`status/port_status.json`](status/port_status.json) and
  [`status/milestones.json`](status/milestones.json): declarative source of the dashboard.
  The SVGs and `status/modules_tree.json` are generated with
  `python scripts/generate-status.py`.
