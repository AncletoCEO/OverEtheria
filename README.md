# OverEtheria

[ English | [Español](README.es.md) ]

Native PC recompilation of **Sword of Etheria** (*The Sword of Etheria*, PS2 PAL,
`SLES_537.68`), built on
[`ps2-native-recomp`](https://github.com/exoteric33/ps2-native-recomp). The goal is a
portable native runtime, without an emulator, that can later be brought to other consoles.

> **This repository contains no game content.** It does not distribute the ISO, BIOS,
> ELF, `.BIN`, `.PSS`, IRX, textures, generated C++ or decompiled C. You need your own
> copy of the game. Decompiled C is derivative work and stays local only.

## Downloads

Latest release: **[v1.0.5](https://github.com/AncletoCEO/OverEtheria/releases/latest)**

| Platform | File |
|---|---|
| Windows (x86-64) | `OverEtheria-1.0.5-windows-x86_64.zip` |
| Linux (x86-64) | `OverEtheria-1.0.5-linux-x86_64.AppImage` |

The package ships the launcher, the scripts and the patches. **It does not include game
content**: when you open it you pick your ISO, the launcher clones the runtime, builds the
game on your machine and extracts the content (afterwards the ISO is no longer needed).
You need the toolchain from [Requirements](#requirements).

## Status

**The game starts and runs natively.** The video menu, memory card dialog, main menu,
opening cutscene, Prologue, Chapters 1–20 (Chapter 19 with three entries) and both extra
stages from the 100% save and Japanese `Oz` (windowed and headless) work and respond to
input; music/effects, a real memory-card save/reload, internal 1×–6× scaling, presentation
filters and widescreen (Hor+ FOV, 4:3 HUD/dialogue safe area or full-width HUD, FMV/menus
pillarbox) are measured, plus an opt-in runtime upscale of the FMV and HUD 2D sampling
(Catmull-Rom, off by default). It is not yet playable end to end: the end-of-mission flow,
the remaining galleries and the remaining pre-registered mission overlays are still pending.

- **[Interactive dashboard](https://ancletoceo.github.io/OverEtheria/)** (GitHub Pages).
- **[Technical report](docs/STATUS.md)**: by platform, subsystem and module.

![Runtime subsystems](docs/status/port_status.svg)

![Decomp coverage per module](docs/status/modules_status.svg)

| Area | Status |
|---|---|
| ISO verification and disc extraction | ✅ `scripts/inspect-disc.mjs` |
| Annotated decompilation (metadata) | ✅ 25 overlays, 4,925 functions, 98.81% coverage |
| Portable toolchain (`clang 23`, Ninja, CMake, Python) | ✅ in `tools/`, no admin |
| Recompiler + runtime (`eerecomp`/`vurecomp`) | ✅ `ps2-native-recomp` |
| Game C++ generation | ✅ 377 units / 5,708 functions (PAL rebuild), 291 units / 3 overlays (JP) |
| Overlays loaded at runtime (`MWo3`) | ✅ `0x100000` window + `menu`/`mission01`/`prg_player_0` (JP) + `mission12` (PAL) |
| Video selection menu | ✅ ~50 fps |
| Memory card dialog | ✅ game text, Yes/No options |
| Main menu | ✅ `Story Mode / Start New` |
| Opening cutscene | ✅ 3D scene, portrait and dialogue, ~33 fps |
| Gameplay (Prologue, Chapters 1–20, extra stages, Aventura de secuaces) | ✅ HUD, combat, movement, camera, 50/60 Hz tick and pause/resume measured |
| Internal scaling / filters | ✅ 1×–6× (512×447→3072×2682 captures, fps table), integer/bilinear/CAS filters, opt-in FMV/HUD 2D upscale (`PS2_UPSCALE2D`) and 3 FMV quality modes (`PS2_FMV_MODE=none\|realtime\|hd`: deblock+EASU/RCAS decoupling `2×–6×`, opt-in `ffmpeg`/QuickSync HD pack with SCR sync and fallback) |
| Presented as 16:9 | ✅ Hor+ FOV, HUD/dialogue in 4:3 safe area (or full-width HUD), FMV/menus pillarbox; 4:3 pillarbox for FMV in `none`/`realtime`/`hd` (measured 512×320 band) and chapter title cards in HUD 4:3 and `--hud-wide` |
| Audio (SPU2) | ✅ music (ADMA) and effects; release leak fixed (#16); `PS2_TRACE_SPU2` + `REVERB=0` control PASS 10000 frames |
| 60 Hz (NTSC) | ✅ `SetGsCrt mode 0x2` and 60.0 fps |
| Languages | ✅ all 5 (EN/FR/DE/IT/ES) with accents |
| Japanese version (`Oz`, `SLPM_660.33`) | ✅ 291 units/3 overlays; window + headless menu/prologue/gameplay; PAL/JA differences documented |
| Memory card | ✅ detected; real save/reload on the 100% card (99 page writes, ECC fine, Load Game 36:03); new-game/tutorial + JP saves pending |
| Launcher (ISO + video + controls + launch) | ✅ Linux ISO picker, Video 1×–6× + filter + HUD mode + «Upscale FMV & HUD» + 3-way FMV quality mode (`none`/`realtime`/`hd`, one-click `ffmpeg` HD pack generator) + opt-in HD 2D textures (title cards, folder count/open), wrapped hints + scrollable Video tab, MD5 validation of the ISO, live progress, exact errors, CLI/config/i18n tests |
| Full mission | ⏳ pending (end of mission) |
| Port to other consoles | ⏳ pending (runtime backends) |

> The dashboard and SVGs above are **generated from the declarative status**: the editable
> source is [`docs/status/port_status.json`](docs/status/port_status.json) and the SVGs come
> from `python scripts/generate-status.py`. Keep the summary table above in sync with it.
> Do not edit the SVGs by hand.

Full measurements and patches: [`docs/analysis/07-runtime-nativo.md`](docs/analysis/07-runtime-nativo.md).
Validation and test harness: [`docs/analysis/10-validacion.md`](docs/analysis/10-validacion.md).
Widescreen (16:9) and HUD guide: [English](docs/widescreen.md) · [Español](docs/es/widescreen.md).
FMV quality modes & HD pack measurements: [`docs/analysis/12-fmv-modes.md`](docs/analysis/12-fmv-modes.md).
FMV pillarbox, chapter title cards & HD 2D textures measurements: [`docs/analysis/13-fmv-pillarbox-titlecards.md`](docs/analysis/13-fmv-pillarbox-titlecards.md).
HD titlecards `INTER.BIN` generator & titlecard performance measurements: [`docs/analysis/14-titlecards-generator-and-perf.md`](docs/analysis/14-titlecards-generator-and-perf.md).

## FMV quality modes

In the launcher's **Video** tab (or via `PS2_FMV_MODE=none|realtime|hd`):

- **`none`** (default): original runtime behavior, unchanged from `v1.0.1`.
- **`realtime`**: lightweight MPEG-2 deblocking (`ipu.cpp`) + edge-adaptive EASU/RCAS scaling and selective 8×8 deblocking once per frame (`blit.wgsl`). Decouples `PS2_UPSCALE2D` from `raster()` starting at `2×` (`+23.6%` to `+50.6%` FPS at `3×`/`6×`, `blockiness -28.0%`).
- **`hd`** (opt-in): replaces `MOVIE/xx/*.PSS` live via an `ffmpeg` pipe synced to MPEG-2 PS SCR timestamps (with RCAS 4-tap sharpening in `blit.wgsl` and automatic fallback to `realtime` when a video is missing).
  - Click **Generate HD pack** in the launcher to run the bundled `scripts/upscale-fmv.py` (`--scale 2` → `1024×896` / `1024×640`, **independent of the 3D internal resolution** `1×–6×`, resumable, written to `<data_dir>/hd-movies`).
  - Uses `ffmpeg` (`--filter anime`, `--crf 16`, `--hw auto` with Intel QuickSync when available).
  - For custom scales (`3×`/`4×`) or single videos (`--only TITLE.PSS`), run the script directly:

```bash
python3 scripts/upscale-fmv.py \
  --disc ~/.local/share/OverEtheria/game/disc \
  --scale 2 --filter anime --crf 16 --resume \
  --out ~/.local/share/OverEtheria/hd-movies
```

HD videos are never generated by `prepare-game`, never required, and never stored inside the repository.

## HD 2D textures (title cards)

Opt-in replacement of clean 2D asset textures (chapter title-card illustrations) with
HD PNGs, leaving the animated title letters and the rest of the game untouched. It is
disabled by default and does not change the 4:3 output or any scene without matching
PNGs.

- In the launcher's **Video** tab, click **Generate HD titlecards** to extract and upscale
  all 29 chapter title-card illustrations directly from your extracted `INTER.BIN`
  (resumable, live progress + `hd-textures.log`, auto-enables **HD 2D textures** on
  completion), or toggle **HD 2D textures (titlecards)** (`hd_textures = 0|1`,
  `PS2_HD_TEXTURES=1` + `PS2_HD_TEXTURES_DIR` at runtime). The tab shows how many `.png`
  files were found and has buttons to open `<data_dir>/hd-textures` and `hd-textures.log`.
- From the command line, extract directly from `INTER.BIN` (no manual gameplay dump
  needed; add `--include-menus` to include menu/gallery backgrounds) or upscale a dump
  folder from `PS2_DUMP_TEXTURES_DIR`:

```bash
python3 scripts/upscale-textures.py \
  --disc ~/.local/share/OverEtheria/game/disc --resume \
  --out ~/.local/share/OverEtheria/hd-textures
```

The script prefers `span-ncnn-vulkan` (`2x_AniSD_G6i1_SPAN_215K`, one 2× pass or two
passes for 4×) and falls back to `ffmpeg` (`lanczos+accurate_rnd` + gentle CAS, snapping
`0x81` alpha back to PS2 `0x80`), scales `512×512` title cards to `1234×1234` so all
448 visible rows reach full 1080p, keeps a resumable `hd-textures-manifest.json`, and
rejects outputs inside the repository. HD PNGs are never generated by `prepare-game`,
never required, and never stored inside the repository.

## How it is built

### Requirements

- Windows or Linux, Git, 7-Zip or `bsdtar`.
- Your copy of the game: PAL (`SLES_537.68`) or Japanese (`SLPM_660.33`).
  The PAL *undub* patch works because it uses the same executable.
- Windows: the portable toolchain in `tools/` (ignored): llvm-mingw UCRT, Ninja, CMake, Python.
- Linux: a Clang C++20 compiler with `<format>`, CMake ≥ 3.20, Python 3, Git and Ninja or
  GNU Make (for example `sudo apt-get install -y clang cmake python3 git ninja-build`;
  if Ninja is absent, CMake builds with Unix Makefiles).

### Steps

```bash
# 1. verify the disc
node scripts/inspect-disc.mjs "Sword of Etheria.iso" --md5
python scripts/check-iso-md5.py "Sword of Etheria.iso"

# 2. clone the tool and apply our patches
git clone https://github.com/exoteric33/ps2-native-recomp tools/ps2-native-recomp
git -C tools/ps2-native-recomp apply ../../patches/ps2-native-recomp-sword.patch

# 3. build the tool and the runtime
cd tools/ps2-native-recomp
bash scripts/setup.sh --native-only

# 4. build the game from the ISO
bash scripts/port.sh sword isos/sword.iso --native-only

# 5. play
build/native-sword/ps2run games/sword/disc/SLES_537.68 \
  --disc games/sword/disc.iso --window
```

Or with the launcher, which does steps 2–4 and starts the game with the ISO, the memory
card and the video/controls settings:

```bash
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/launcher
build/launcher/bin/overetheria-launcher
```

On Windows, `powershell -File scripts/prepare-game.ps1 -Iso "D:\Sword of Etheria.iso"`
does the same as steps 2–4 from the command line.

`games/sword/` (ELF, `disc.iso`, overlays, entries) and `build/` are local and ignored.

## Layout

```
decomp/     module map, symbols, ABI and reports (decompiled C is local)
launcher/   desktop launcher (ISO, video, controls, memory card, CI)
recomp/     PS2Recomp baseline (historical) and function maps
docs/       analysis, formats, roadmap and native runtime
scripts/    disc inspection, preparation, overlay entries, capture
patches/    our patches on top of ps2-native-recomp
aspec/      spec-driven change artifacts
site/       GitHub Pages dashboard (status data from docs/status/)
tests/      Python tests for the scripts (synthetic fixtures)
work/       local artifacts (ignored)
tools/      external tools (ignored)
```

## Roadmap

The [technical report](docs/STATUS.md) keeps the measured state and the known gaps.
Remaining work: the end-of-mission flow, the remaining galleries, the mission overlays not
yet registered and the portable render/audio backends.

Development and releases happen on `main`.

## Legal

- Our code is **MIT** (see [`LICENSE`](LICENSE)). `ps2-native-recomp` is **MIT**;
  its third-party components keep their license.
- The repository does not distribute game content. You need the game and its BIOS.
- The annotated decompilation (symbols, addresses, reports) is metadata; the decompiled C
  and the generated C++ are derivative work and are **not published**.
- Do not open issues with ISO/BIOS links, asset hashes or copyrighted files.

## Credits

- [`exoteric33/ps2-native-recomp`](https://github.com/exoteric33/ps2-native-recomp)
  (recompiler and runtime).
- The previous annotated decompilation in this repo (symbols, overlay ABI, module map)
  as diagnostic input.
- Ghidra and
  [ghidra-emotionengine-reloaded](https://github.com/chaoticgd/ghidra-emotionengine-reloaded)
  (R5900 support).
- [REA](https://github.com/morluto/rea) as tooling reference.
- PCSX2 as comparison reference (no code is copied).
- llvm-mingw, Ninja, CMake and Python (portable toolchain).

## History

The previous attempt with PS2Recomp is documented in
[`docs/analysis/03-intento-anterior.md`](docs/analysis/03-intento-anterior.md) and
[`recomp/baseline.md`](recomp/baseline.md). It was abandoned after a month without a
picture: PS2Recomp does not support the overlays that are 29% of the code.
