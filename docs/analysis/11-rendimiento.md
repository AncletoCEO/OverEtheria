# 11 — Análisis y optimización de rendimiento del recomp nativo (2026-12-28)

Mediciones realizadas sobre el hardware de referencia: **Intel Core i5-8350U** (4C/8T,
AVX2), **Intel UHD Graphics 620**, 15,8 GB RAM, Windows 11, runtime `ps2-native-recomp`
en commit `2635083` + `patches/ps2-native-recomp-sword.patch`.

## Resumen de resultados

Cuatro cambios mínimos y aislados en el runtime multiplicaron el throughput de gameplay
a **1× hasta 2,03×** (llevando `chapter1`/`chapter2`/`play` por encima de los 50 Hz PAL y
eliminando casi todos los hitches >33,4 ms) y en **3× `PS2_UPSCALE2D=1` hasta 1,71×**, sin
diferencias de píxel:

| Escena | Baseline | Final (`final-v1`) | Mejora | p50 ms | p95 ms | Hitches (>33,4 ms) |
|---|---:|---:|---:|---:|---:|---:|
| `chapter1` 1× (ventana) | 27,54 fps | **55,80 fps** | **2,03×** | 54,38 → **17,27** | 81,38 → **26,89** | 165 → **1,5** |
| `chapter2` 1× (ventana) | 35,35 fps* | **63,67 fps** | **1,80×** | 36,74 → **15,38** | 70,05 → **24,68** | 165 → **0** |
| `play` 1× (ventana) | 30,70 fps | **57,28 fps** | **1,87×** | 34,57 → **18,54** | 84,59 → **29,49** | 165 → **6,5** |
| `modes` 1× (ventana) | 108,28 fps* | **116,84 fps** | **1,08×** | 8,99 → **8,31** | 12,41 → **10,23** | 0 → **0** |
| `menu` 1× (ventana) | 141,15 fps | **140,97 fps** | 1,00× | 6,92 → **6,94** | 8,55 → **8,86** | 0 → **0** |
| `movie` 1× (ventana) | 92,14 fps | **78,23 fps**† | — | 11,17 → **12,36** | 15,03 → **23,22** | 0 → **2,5** |
| `chapter1` 3× `upscale2d=1` | 7,75 fps | **12,39 fps** | **1,60×** | 231,80 → **43,15** | 262,68 → **142,86** | — |
| `movie` 3× `upscale2d=1` | 11,28 fps | **19,32 fps** | **1,71×** | 88,04 → **51,58** | 94,73 → **56,20** | — |
| `state-modes` f5350→8150 headless | 28,36 fps (98,73 s) | **63,84 fps (43,86 s)** | **2,25×** | — | — | — |
| `chapter1` 1× `PS2_ONE_THREAD=1` | 19,19 fps | **56,99 fps** | **2,97×** | 81,91 → **25,36** | 111,96 → **32,60** | 75 → **9** |

\* `chapter2` y `modes` baseline provienen de `work/perf/baseline-prof/summary.json`.
† En `movie` rep 1 hubo un pico transitorio (`p95=26,86 ms`, 5 hitches); rep 2 midió
`84,45 fps`, `p50=11,89 ms`, 0 hitches.

## Causas raíz medidas

El perfilado (`work/perf/baseline-prof/`, `work/perf/diag-render-cpu/`) mostró un escenario
muy distinto al estimado sólo leyendo código:

1. **`std::getenv("PS2_TRACE_WS")` sin cachear por primitiva** (`runtime/src/system.cpp:64`):
   llamado por `hud_safe_area()` en cada una de las ~10.000 primitivas/frame de `gs::kick()`.
   En Windows, `std::getenv` (`ucrtbase.dll`) toma el lock global del CRT y recorre todo el
   bloque de entorno. En `diag-render-cpu2`, `ucrtbase.dll` concentraba el **69,4 %** de las
   muestras (2.608 / 3.757).
2. **`gif::release()` cuadrático `O(N²)`** (`runtime/src/gs/gif.cpp:233`):
   `h.data.erase(h.data.begin(), ...)` usaba `std::vector<uint8_t>` como cola FIFO y
   ejecutaba `memmove` en cada paquete PATH3. Apareció como el principal caller de
   `ucrtbase.dll` (**302 muestras / 7,2 %** en `diag-render-cpu`).
3. **Chequeos de render targets por primitiva con `PS2_UPSCALE2D=0`** (`runtime/src/gs/gs.cpp:890,915`):
   `note_frame_target()`, `reads_framebuffer()` y `samples_frame_target()` se evaluaban en
   cada primitiva aunque `PS2_UPSCALE2D` estuviera apagado (el default).
4. **`sample_upscale` redundante en `gs.wgsl`** (`runtime/src/gs/gpu/gs.wgsl:668-700`):
   16 llamadas completas a `fetch_rgba()` (wrap/clamp, swizzle y CLUT 16 veces por píxel)
   sin fast-path para texturas decodificadas o de 32 bits.
5. **`g_frame_latency` en default (2) sobre Windows D3D12/Mailbox**:
   la comparación limpia `exp6-lat3-clean` vs `exp6-def-clean` (2 repeticiones) mostró que
   `PS2_FRAME_LATENCY=3` reduce `p50` **−16 %**, `p95` **−16 a −21 %** y hitches
   **−53 a −83 %**.
6. **Trampa de `--frames-dir` en `host/window.cpp:1968`**:
   pasar `--frames-dir` desactiva automáticamente el multihilo. `scripts/perf-bench.py`
   rechaza `--frames-dir` para medir throughput real.

También se descartó lo que **no** pesaba en el camino crítico actual:
- `IOP` (`sync_iop`): 0,93–1,49 ms/frame; `SPU2`: 0,20–0,29 ms/frame.
- `dispatch()`: 0,3–1,0 % del tiempo en `chapter1`.
- `PS2_GPU_BACKEND=vulkan` vs `d3d12`: idénticos a 1× (28,19 vs 27,54 fps antes de fixes);
  a 3× `upscale2d=1` **D3D12 supera a Vulkan en +52 a +65 %** (`chapter1` 7,75 vs 4,69 fps;
  `movie` 11,28 vs 7,44 fps).
- `PS2_TILE=4|16`, `PS2_SPIN_US=20|50`, `PS2_FRAME_LATENCY=1`: no mejoraron al default.
- `spin_watch` sobre `kDmacStat` (`dmac::cpcond0()`): 0 ciclos saltados (`[spin]` vacío),
  por lo que se revirtió `runtime/src/hw.cpp`.

## Cambios aplicados (en `patches/ps2-native-recomp-sword.patch`)

1. `runtime/src/gs/gif.cpp`: cursor `head` en `Held`; limpia en `head >= size()` y sólo
   compacta cuando `head >= 256 KiB` y `head * 2 >= size()`. `gif::release` bajó de
   **302 → 3 muestras** (`ucrtbase.dll` de **71,3 % → 5,8 %**).
2. `runtime/src/system.cpp`: `static const bool trace = std::getenv("PS2_TRACE_WS") != nullptr;`
   en `debug_wide()`. Eliminó el cuello de botella global del CRT en `gs::kick()`.
3. `runtime/src/gs/gpu/gpu.hpp`, `gpu.cpp`, `gs.cpp`: export `gpu::upscale2d_active()` y
   cortocircuito de `note_frame_target()` / `reads_framebuffer()` / `samples_frame_target()`
   cuando `PS2_UPSCALE2D` está desactivado.
4. `runtime/src/gs/gpu/gs.wgsl`: `sample_upscale()` calcula `texel_x`/`texel_y` 4+4 veces
   y agrega fast-paths directos para texturas decodificadas y `tpsm <= 1` (32 bits),
   manteniendo la fórmula Catmull-Rom 4×4 con clamp anti-ringing exacta bit a bit.
5. `runtime/src/gs/gpu/gpu.cpp`: `g_frame_latency = 3u` por default en `#ifdef _WIN32`
   (sigue sobrescribible con `PS2_FRAME_LATENCY=1..8`).

## Verificación de correctitud y regresión

- `git apply --check patches/ps2-native-recomp-sword.patch` sobre worktree limpio en
  `2635083`: **exit 0**.
- Tests de runtime de CI: **8/8 PASS** (`ps2spu2test`, `ps2disctest`, `ps2vuregtest`,
  `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`, `ps2iopboundstest`, `ps2discinputtest`).
- `PS2_GS=cpu` (`work/perf/final-cpu.json`): **PASS**.
- Paridad SHA-256 exacta:
  - `PS2_UPSCALE2D=0` FMV 3× (`work/upscale2d/baseline/fmv43-s3/frame_08860.ppm` vs
    `work/perf/final-s3-u0/frame_08860.ppm`): `19A72B4DC294EB6879A73835EBB465D8F87D9FE90EB5E8E0EB97832562D95815` (idéntico).
  - `PS2_UPSCALE2D=1` FMV 3× (`work/upscale2d/final-fmv-on-s3/frame_08860.ppm` vs
    `work/perf/verify-fmv-s3-u1/frame_08860.ppm`): `1DC81ED8D2D8C9B6F9E48AFFA92224078C3798FCA1EA022DB33E7818FA9C9B52` (idéntico).
  - `PS2_UPSCALE2D=1` Cap. 1 3× (`work/upscale2d/final-ch1-on-s3/frame_13080.ppm` vs
    `work/perf/verify-ch1-s3-u1/frame_13080.ppm`): `1349AE4F5D387ADC671E9A3589B12F89C6F975164023BDA815F5DE2FC76055A1` (idéntico).

## Fase 1 y Fase 2 — Cobertura AOT de overlays `MWo` y fast path de `dispatch()`

### Fase 1: 24/24 overlays `MWo` con código registrados AOT

- Se inventariaron los 25 módulos `MWo` en `work/game/disc/OL.BIN` (24 con código; `mission98`
  es un stub de 192 bytes en cero) y se registraron los 20 faltantes (`mission02`–`mission25`,
  salvo `mission12` ya existente) más sus imágenes `_static_init`: **35 archivos `.bin`** en
  `tools/ps2-native-recomp/games/sword/overlays/` (34 generados por `register-overlay.py --all`
  + `00100000_2CB57FEF.bin` conservado).
- Se siembran **3.285 entradas verificadas** desde `decomp/symbols/*.csv` (+ `:40` y
  `_static_init:0`), manteniendo word-seeding completo sólo en los 4 overlays originales
  (`menu`, `prg_player_0`, `mission01`, `mission12`): **`entries.txt` = 192.111 líneas**
  (frente a 398.729 al sembrar palabra a palabra, que hacía inviable compilar con Clang `-O3`).
- `scripts/windows.py` (`trim()`): ahora omite imágenes con cabecera `MWo3`, evitando que los
  límites de ventana dinámica (`PER_BASE=8`, `TOTAL=32`, `TOTAL_BYTES=16 MiB`) expulsen
  overlays de misión AOT que comparten base `0x154000`.
- `scripts/register-overlay.py`: soporta `--all`, `--symbols-dir` y `--full-words-for`
  (manteniendo compatibilidad con `register-overlay.py OL.BIN menu.bin <out_dir>`).
  `scripts/prepare-game.ps1` y `scripts/prepare-game.sh` ahora invocan `--all` con
  `--symbols-dir decomp/symbols`.
- **Tests de pipeline**: `tests/python` **33/33 OK** (incluye nuevo test de `--all --symbols-dir`).
  Smoke test real sobre `work/game/disc/OL.BIN`: `--all` → 34 `.bin`, 192.022 líneas;
  `menu.bin` → 2 `.bin`, 92.241 líneas.
- **Delta de build**: `eerecomp` + `patch-horplus.py` en **7,8 s** (494 unidades, 636.654
  instrucciones de overlay = 2.486 KiB); build completo en **429,5 s**; `ps2run.exe` pasó de
  **82,0 → 99,47 MiB** (104.306.688 bytes).
- **Verificación headless con `PS2_EE_LIVE=0`** (`work/perf/f2-aot-*.json` y
  `work/perf/f2-swap-ch2.json`): **7/7 PASS** (`menu`, `modes`, `movie`, `chapter1`,
  `chapter2`, `play` y transición `state-stages` → Capítulo 2 en f12200), todos con
  **`missing code = 0`** y **`[ee-live] = 0`** (antes `chapter1` abortaba en `0x0015A400`).

### Fase 2: fast path en `runtime/src/dispatch.cpp`

- Cursor circular por instancia `i.spot` en `in_place()`, eliminando `% i.module->check_count`.
- Búsqueda binaria en `module_unit()` cuando `m.count > 4` (con fallback lineal).
- Caché direct-mapped de **256 entradas** (`g_ov_cache[(pc >> 2) & 255]`) para hits de
  overlays con `fixed_base`, `!soft`, `check_count <= 255` y sin `PS2_WINDOW_FULL`. Cada hit
  revalida en RAM la palabra rotatoria `cm->checks[2 * idx]` y limpia la caché ante mismatch;
  también se invalida en `register_units`, `register_modules`, `add_modules_ranked` y al
  expulsar una instancia en `instance_for()`.
- Tests de runtime de CI: **8/8 PASS** tras el rebuild de `libps2runtime.a` y `ps2run.exe`.

### Medición ventana con `PS2_EE_LIVE=0` (`work/perf/fase2-dispatch-check/`)

`perf-bench.py` ahora registra `cpu_load_pct` y `clock_mhz` en `meta.host`. En la corrida de
Fase 1 (`work/perf/fase1-aot-no-live/`) había carga externa elevada (OneDrive/Orca ~67–77 %);
en `fase2-dispatch-check` (1 rep, `cpu_load_pct = 7`, `clock_mhz = 1696`, batería 100 %):

| Escena | `final-v1` (2 reps, `ee=4`) | `fase1-aot-no-live` (2 reps, con carga) | `fase2-dispatch-check` (1 rep, `cpu=7 %`, `ee=0`) | p50 / p95 ms | Hitches | `missing` / `ee-live` / `vu-live` |
|---|---:|---:|---:|---:|---:|---:|
| `chapter1` | 55,80 fps | 42,64 fps | **53,24 fps** | 18,44 / 32,61 | 13 | 0 / 0 / 2 |
| `chapter2` | 63,67 fps | 50,74 fps | **55,56 fps** | 18,88 / 29,16 | 4 | 0 / 0 / 2 |
| `play` | 57,28 fps | 45,95 fps | **56,04 fps** | 16,84 / 30,20 | 11 | 0 / 0 / 2 |
| `movie` | 78,23 fps† | 60,98 fps | **83,55 fps** | 12,56 / 19,77 | 0 | 0 / 0 / 2 |

Lectura honesta: `dispatch()` representaba sólo **0,3–1,1 %** del tiempo en los perfiles
previos y `ps2run.exe` creció +17,5 MiB con los 20 overlays AOT. `fase2-dispatch-check`
confirma que las 4 escenas se mantienen por encima de los **50 Hz PAL** con **`ee-live = 0`**
y **`missing code = 0`** (sin stalls de traducción EE en vivo), pero no se atribuye una
ganancia neta de FPS aislada al caché de `dispatch()` (1 rep sin repetir `fase1` a igual
`cpu_load_pct`).

## Fase 3 — Perfilado post-Fase 2, `PS2_RECORD=0`, `spr_to_ram` y timestamps GPU

### Perfilado actualizado (`work/perf/fase3-prof/`)

Con los 24 overlays `MWo` AOT y el fast path de `dispatch()` (`cpu_load_pct = 8 %`):
- **`chapter1`** (`55,17 fps`, `p50=17,73 ms`, `p95=24,71 ms`, `hitches=3`):
  `gen::unit_0089` **14,3 %**, `ntdll.dll` 42,9 %, `iop::execute` 3,2 %, `vif::run` 2,9 %,
  `fp::ee::{add,mul,div,sub}` **2,5 %**, `vu::{maddabc,maddbc,macro_flags,arith_acc}` **2,9 %**,
  `st32`/`st128` 2,1 %, `quick::frame_digest()` 0,6 %, `watch_span()` 0,3 % (`70.053`
  transferencias `ch8` fromSPR en 180 frames), `dispatch()` 0,8 %.
- **`modes`** (`103,04 fps` con profiler): `gen::unit_0089` **48,1 %**, `iop::execute` 8,3 %,
  `spu2` 2,9 %, `quick::frame_digest()` **2,0 %**, `dispatch()` 0,6 %.
- **VU1 AOT**: los **108 `.bin`** de `games/sword/vu1/` (más reciente: `2026-12-25 16:06:09`)
  ya estaban compilados AOT en `ps2run.exe` (`455` programas registrados estáticamente). Los
  `vu-live = 2` previos eran sólo las 2 líneas informativas de arranque (`loaded`/`compiling`);
  `scripts/perf-bench.py` ahora los excluye del conteo.
- **Hitches de arranque**: en `chapter1-r1.log`, los frames `13002–13024` tardaron 51–97 ms
  principalmente en el hilo de ventana (`gif 1862 msgs`). Tras el warmup, sólo fields impares
  puntuales llegan a 33–39 ms en el hilo de emulación.

### A/B `PS2_RECORD=0` (`work/perf/fase3-ab-rec-on/` vs `fase3-ab-rec-off/`, 2 reps)

Sin contención externa (`cpu_load_pct = 10 %`), la build de `9e99179` (`fase3-ab-rec-on`)
igualó/superó a `final-v1` con **`ee-live = 0`** (`chapter1` 56,08 vs 55,80 fps y CPU
32,51 → 28,45 ms; `play` 58,42 vs 57,28 fps; `modes` 117,36 vs 116,84 fps).

| Escena | `PS2_RECORD` default (`ee=0`) | `PS2_RECORD=0` (`ee=0`, `vu=0`) | Delta |
|---|---:|---:|---:|
| `chapter1` | 56,08 fps (p50 17,48 ms) | 57,02 fps (p50 16,84 ms) | +1,7 % |
| `chapter2` | 63,65 fps (p50 14,60 ms) | 64,84 fps (p50 15,25 ms) | +1,9 % |
| `play` | 58,42 fps (p50 17,64 ms) | 56,98 fps (p50 17,02 ms) | −2,5 % |
| `modes` | 117,36 fps (p50 8,23 ms) | 115,94 fps (p50 8,32 ms) | −1,2 % |

Al caer dentro del ruido (<2 %), **no se desactiva el auto-grabado de replays**.

### Ajustes aplicados (`dmac.cpp`, `gpu.cpp`, `perf-bench.py`)

1. `runtime/src/dmac.cpp` (`spr_to_ram`): fast path con `std::memcpy` contiguo (respetando
   el wrap de 16 KiB del scratchpad) cuando `!wrap && !g_watch_on`, y `if (g_watch_on)`
   antes de `watch_span()` en el fallback (elimina 70.053 llamadas out-of-line por cada
   180 frames en `chapter1`).
2. `runtime/src/gs/gpu/gpu.cpp`: lee `wgpuQueueGetTimestampPeriod(g_queue)` (bajo
   `#ifndef __EMSCRIPTEN__`) y escala ticks a nanosegundos en `profile_submit()` y
   `g_measured_ns`. Verificado en Intel UHD 620 que ni Direct3D 12 ni Vulkan activan
   `WGPUFeatureName_TimestampQuery` (`gpuprof.txt` = 0 bytes en ambos backends).
3. `scripts/perf-bench.py`: deja de contar los banners de arranque `[ee-live]`/`[vu-live]`
   como eventos de traducción/compilación en vivo.

**Verificación**: rebuild runtime + `ps2run.exe` en **14 s**; tests de CI **8/8 PASS**;
`git apply --check` en worktree limpio `2635083` **exit=0**; `PS2_GS=cpu`
(`work/perf/f3-cpu-ch1.json`) **PASS**; swap `state-stages` → Cap. 2 (`f3-swap-ch2.json`)
**PASS**. Rechequeo limpio (`work/perf/fase3-spr-recheck/`, 2 reps): `chapter1`
**56,05 fps** (`p50=17,07 ms`, `hitches=3,5`, `ee=0`, `vu=0`), `modes` **115,18 fps**
(`cpu=8,18 ms`, `hitches=0`, `ee=0`, `vu=0`).

> Nota de medición: `Win32_Processor.CurrentClockSpeed` reporta el reloj base (`1696 MHz`),
> no el turbo real bajo carga térmica; una corrida back-to-back (`fase3-spr-ts`) mostró
> caída transitoria en `chapter1` rep 2 (`49,06 fps`) y `modes` (`109,50 fps`), que no se
> reprodujo en `fase3-spr-recheck`.

## Pendientes / trabajo futuro

- **`gen::unit_0089`** (13 lazos `!cpcond0(c)` + polling `CHCR`/`VIF1`/`GIF`/`VPU_STAT`) y
  **float software en `fpu.hpp`** (`fp::ee::*` + `vu::*`, ~5,4 % en `chapter1`, usando
  `std::countl_zero`): candidatos reales si se decide invertir en Fase 3 de build/codegen.
- **ThinLTO (`-flto=thin`), `-march=x86-64-v3`, PGO** (las herramientas `ld.lld.exe`,
  `llvm-ar.exe`, `llvm-profdata.exe` están disponibles en `tools/llvm-mingw/bin/`): requieren
  recompilar las 494 unidades (~7+ min cada variante) y quedan como experimentos opcionales.
- **Sincronización de `docs/STATUS.md` / `docs/es/STATUS.md`** y archivado del change
  `recomp-performance-optimization`.

## Comandos de reproducción

```powershell
# Línea base perfilada (sin --frames-dir)
tools\python\python.exe scripts\perf-bench.py --all --repeat 1 --no-limit `
  --profile --gpu-profile --vu-time --iop-load --queue-stats `
  --out work\perf\baseline-prof --timeout 180

# Matriz final 1x (2 repeticiones) y 3x upscale2d
tools\python\python.exe scripts\perf-bench.py --all --repeat 2 --no-limit `
  --out work\perf\final-v1 --timeout 180
tools\python\python.exe scripts\perf-bench.py --scene chapter1 --scene movie `
  --scale 3 --upscale2d --repeat 1 --no-limit `
  --out work\perf\final-v1-s3-u1 --timeout 180

# Fase 1/2: verificación headless PS2_EE_LIVE=0 y swap state-stages -> Capítulo 2
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-stages.state --frames 12200 `
  --press 7500:down:5 --press 7700:cross:8 --press 8000:cross:8 `
  --press 8800:cross:8 --press 9600:cross:8 --press 10400:cross:8 `
  --env PS2_EE_LIVE=0 --log work\perf\f2-swap-ch2.log --out work\perf\f2-swap-ch2.json --timeout 180

# Fase 2: benchmark ventana con PS2_EE_LIVE=0 y metadatos cpu_load_pct/clock_mhz
tools\python\python.exe scripts\perf-bench.py --scene chapter1 --scene chapter2 `
  --scene play --scene movie --repeat 1 --no-limit --env PS2_EE_LIVE=0 `
  --out work\perf\fase2-dispatch-check --timeout 180

# Tests de pipeline Python (incluye register-overlay --all --symbols-dir)
tools\python\python.exe -m unittest discover -s tests\python -v

# Meseta state-modes headless
tools\python\python.exe scripts\run-scenario.py --game sword `
  --memcard work\memcard-100.ps2 --load-state work\state-modes.state --frames 8150 `
  --press 5600:cross:8 --press 7000:cross:5 --press 7140:cross:5 --press 7280:cross:5 `
  --press 7420:cross:5 --press 7560:cross:5 --press 7700:cross:5 --press 7840:cross:5 `
  --press 7980:cross:5 --press 8120:cross:5 --timeout 150 `
  --log work\perf\plateau-after.log --out work\perf\plateau-after.json
```
