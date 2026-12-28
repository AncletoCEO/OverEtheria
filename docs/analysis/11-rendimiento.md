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

## Pendientes / trabajo futuro

- **Fase 1 (AOT completo de overlays y VU1)**: quedan 20 overlays con código en `OL.BIN`
  sin registrar AOT (`mission02`–`mission25`, excepto `mission12`; `mission98` es stub) y
  35 DLLs en `vu1-live/`. `state-chapter1` headless sin `PS2_EE_LIVE=1` todavía detiene en
  `missing code at 0x0015A400`. Nota: `scripts/windows.py:39` tiene `PER_BASE = 8`, que
  recortaría los 22 `mission*.bin` en `0x154000` si no se ajusta.
- **`gen::unit_0089`**: sigue siendo el símbolo EE principal (11 % en `chapter1`, 30 % en
  `modes`), pero ya no impide tiempo real 50/60 Hz a 1×.
- **Fase 2/3 (cache de `dispatch()`, ThinLTO, `-march=x86-64-v3`, PGO, `watched<T>()`)**:
  de baja prioridad inmediata tras alcanzar 55–64 fps en gameplay a 1×; quedan como
  experimentos opcionales en el change.
- **Escala de timestamps GPU en D3D12**: `gpu.cpp:1045` escribe ticks crudos sin
  multiplicar por `wgpuQueueGetTimestampPeriod` (por eso `PS2_GPU_PROFILE` reportó 0,18 ms
  en `play`).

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

# Meseta state-modes headless
tools\python\python.exe scripts\run-scenario.py --game sword `
  --memcard work\memcard-100.ps2 --load-state work\state-modes.state --frames 8150 `
  --press 5600:cross:8 --press 7000:cross:5 --press 7140:cross:5 --press 7280:cross:5 `
  --press 7420:cross:5 --press 7560:cross:5 --press 7700:cross:5 --press 7840:cross:5 `
  --press 7980:cross:5 --press 8120:cross:5 --timeout 150 `
  --log work\perf\plateau-after.log --out work\perf\plateau-after.json
```
