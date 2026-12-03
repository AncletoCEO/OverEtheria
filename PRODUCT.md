# Product Context — Sword of Etheria

## Project Type

Preservation and reverse-engineering project of a PS2 video game: native
recompilation to PC C++ plus annotated decompilation per module.

## Goal

1. A native executable (Windows/Linux) that runs the complete game.
2. A readable reconstruction of the code and the engine, module by module, that
   allows porting the game to other platforms and modifying it.

## Stack

- **Runtime / game**: C++20, CMake, `ps2-native-recomp`
  ([MIT](https://github.com/exoteric33/ps2-native-recomp)).
- **Recompiler**: `eerecomp` + `vurecomp` from `ps2-native-recomp`; it translates at
  build time and at runtime (`[ee-live]`, `[vu-live]`).
- **Analysis**: Ghidra 12.x + JDK 21, our own Node.js scripts.
- **Reference**: PCSX2 2.9 (savestates + PINE).
- **Scripts**: Node.js 22+ for the disc; embedded Python for the pipeline.
- **Toolchain**: llvm-mingw UCRT (clang 23), Ninja, CMake and Python in `tools/`.

## Structure

```
docs/            analysis, formats and native runtime
scripts/         disc inspection, overlay entries, capture
patches/         our patches on top of ps2-native-recomp
recomp/          historical PS2Recomp baseline and function maps
aspec/           spec-driven configuration
work/            local artifacts (ignored)
tools/           external tools (ignored)
```

## Status

The game boots natively and reaches the main menu and the opening cutscene
(see `docs/analysis/07-runtime-nativo.md`). There is no playable mission yet.

## Commands

```bash
node scripts/inspect-disc.mjs "Sword of Etheria.iso"
node scripts/inspect-disc.mjs "Sword of Etheria.iso" --md5
node scripts/validate-decomp.mjs

# native build (requires tools/ and the local ISO)
cd tools/ps2-native-recomp
bash scripts/port.sh sword isos/sword.iso --native-only
build/native-sword/ps2run games/sword/disc/SLES_537.68 --disc games/sword/disc.iso --window
```

## Language policy

- **English by default** in code, comments, log and console messages, commit messages
  and product documentation: `README.md`, `PRODUCT.md`, `AGENTS.md`, `docs/roadmap.md`
  and the site.
- **Spanish is a first-class option**: `README.es.md` is a complete replica of
  `README.md` with a switcher, `docs/es/` holds the Spanish documentation mirrors, and
  the launcher UI can switch language at runtime (`--lang en|es`, `OE_LANG`, or the
  header selector persisted in `launcher.ini`).
- **`docs/analysis/` stays in Spanish**: it is dated evidence with reproduction
  commands; `docs/README.md` states this explicitly so it does not look like an
  unfinished translation.
- **aspec artifacts** (`aspec/`) are written in the language of the conversation, as
  fixed by `AGENTS.md` §`LOCKED: artifacts-language`.
