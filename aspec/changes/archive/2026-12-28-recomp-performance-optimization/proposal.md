# Proposal: Optimización de rendimiento del recompilador nativo (EE, overlays, VU1 y GPU)

## Problem

En el hardware de referencia (Intel Core i5-8350U 4C/8T + Intel UHD Graphics 620, 15,8 GB RAM),
el runtime nativo (`ps2-native-recomp` en commit `2635083` + `patches/ps2-native-recomp-sword.patch`)
funciona con alta fidelidad pero **no alcanza tiempo real de forma sostenida** (50 Hz PAL = 20 ms/frame,
60 Hz NTSC = 16,67 ms/frame):

| Escena | Modo | FPS medidos | Referencia |
|---|---|---:|---|
| Menú principal / video | ventana 1× | ~50 fps | `docs/analysis/07-runtime-nativo.md:71-73` |
| Cutscene inicial / diálogo | ventana 1× | 33–39 fps (stalls VU en vivo) | `docs/analysis/07-runtime-nativo.md:74-76,89` |
| Gameplay Cap. 1 (tick A/B) | ventana 1× | 34,48–34,95 fps (58–70 % real) | `docs/analysis/10-validacion.md:326-333` (`work/tick-{pal,ntsc}.json`) |
| Gameplay Cap. 3–20 | ventana 1× | 41,26–52,36 fps | `docs/analysis/10-validacion.md:372-523` |
| Arena / combate pesado | ventana 1× | 21,64–24,54 fps | `docs/analysis/10-validacion.md:639-640` |
| Meseta `state-modes` f7450+ | headless 1 hilo | ~9 fps (`PC ~0x0050B8B0`) | `docs/analysis/10-validacion.md:713-738` |
| Cap. 1 `PS2_SCALE` 1×–6× | `--frames-dir` (1 hilo) | 23,58 / 16,36 / 9,33 / 5,82 / 4,04 / 3,06 fps | `docs/analysis/07-runtime-nativo.md:512-520` |
| FMV `PS2_UPSCALE2D=1` | UHD 620, 2× / 3× | 15,81→13,16 / 11,14→7,73 fps | `docs/analysis/07-runtime-nativo.md:1277-1278` |

Como `SoundPipe` ajusta el `tempo` a la velocidad real del juego (`host/stretch.hpp`,
`docs/analysis/07-runtime-nativo.md:791-793`), cualquier caída bajo 50/60 fps degrada
directamente tanto la fluidez como el pitch/tempo del audio. Además, las barras de título
registraron **CPU 120–170 % y GPU 0–1 %** (`docs/analysis/07-runtime-nativo.md:244-245,393`),
evidenciando que a escala 1× el cuello de botella principal es **CPU/dispatch/sincronización**,
mientras que a 2×–6× (y con `PS2_UPSCALE2D=1`) domina el **shader de GPU**.

### Causas raíz identificadas en el código

1. **Cobertura AOT parcial de overlays y microprogramas VU1** (`29 %` del `.text` vive en `OL.BIN`):
   - Sólo **4 de 24** overlays con código están registrados AOT en `games/sword/overlays/`
     (`menu.bin` `46030C2F`, `mission01` `95593833`, `mission12` `1821BC73`, `prg_player_0` `EC72167A`/`2CB57FEF`,
     más `_static_init` `9A726358`).
   - Los 20 overlays de misión restantes caen a `[ee-live]`, que compila primero a **`-O0`** y luego
     actualiza en background a **`-O1`** (`tools/ps2-native-recomp/runtime/src/ee_live.cpp:887-895`),
     usando puntero indirecto `g_live_ram` en lugar de `g_ram[]` (`runtime/include/ps2/memory.hpp:14-20`).
   - En disco existen hoy **2 marcadores `fast`** en `games/sword/ee-live/*.mark`, confirmando DLLs
     vivas todavía en `-O0`. Además hay stalls medidos de **10,1 s** (Cap. 2, `10-validacion.md:355-357`).
   - `games/sword/vu1-live/` contiene **35 DLLs** además de 108 programas AOT en `vu1/`, causando
     stalls al iniciar escena (**8,2 s** para 2 programas en Cap. 2, `10-validacion.md:357`).

2. **Camino caliente de dispatch de llamadas indirectas y overlays**:
   - En `tools/ps2-native-recomp/runtime/src/dispatch.cpp:54-153`, cada llamada a un overlay pasa por
     `instance_for()` (bucle lineal sobre `g_instances`), `in_place()` (operación módulo
     `g_spot_cursor++ % i.module->check_count`), `module_unit()` (búsqueda lineal en `m.units`) y
     posible búsqueda en `std::unordered_map` (`soft->groups.find` en línea 98).
   - No hay caché MRU / tabla directa para resoluciones repetidas de llamadas virtuales (`jalr`).

3. **Código generado EE y flags de compilación sin optimizar entre unidades**:
   - En `generated/sword/unit_0012.cpp:4677-4757` (`sub_0050b7e0`, el hotspot medido de ~9 fps en
     `10-validacion.md:721-738`):
     - Todos los registros viven en el struct global `Cpu &c` (`c.r[16..29]`).
     - Cada tienda (`st32`/`st64`/`st128`) evalúa `watched<T>()` (`if (g_watch_on && ...)`,
       `memory.hpp:35-38,93-121`) y `fast<T>()` (dos comparaciones: `< kRamSize` y scratchpad).
     - Al compilar `libps2game.a` (79,9 MB, 408 archivos, 116,1 MB de C++) con `-O3 -DNDEBUG -mavx2 -ffp-contract=off`
       **sin ThinLTO ni PGO**, las llamadas entre unidades (`unit_000D` 120/121/252 en líneas 4696, 4700, 4734, 4738)
       son opacas e impiden inlining y caching de registros; incluso llamadas intra-unidad diminutas como
       `L_0050B900` (2 instrucciones) pasan por `unit_0012(c, 426u, depth + 1u)` en vez de inlinearse.
     - Cada salto hacia atrás ejecuta `if (c.budget < 0 && preempt(c))` (`codegen.cpp:309`).
   - El build usa `-mavx2 -ffp-contract=off` (`scripts/cxx.sh:78-84`), pero no habilita BMI1/BMI2/LZCNT/POPCNT
     (`-march=x86-64-v3`), ThinLTO (`-flto=thin`) ni PGO.

4. **Costo de shader en `sample_upscale` y falta de perfilado GPU/Backend**:
   - `runtime/src/gs/gpu/gs.wgsl:668-700` ejecuta **16 llamadas completas a `fetch_rgba()`** por píxel
     en modo `PS2_UPSCALE2D=1` (recalculando wrap/clamp, swizzle y lookup de CLUT 16 veces), sin el
     fast-path de 32 bits que sí usa `sample()` (`gs.wgsl:721`).
   - No se midió aún `PS2_GPU_BACKEND=vulkan` vs `d3d12` ni `PS2_TILE=4|8|16` ni `PS2_GPU_PROFILE`
     en `Sword of Etheria` (el repo sólo tiene mediciones en D3D12).

5. **Limitaciones de medición actual (falsos positivos y puntos ciegos)**:
   - `host/window.cpp:1968` **desactiva el multihilo automáticamente** cuando se pasa `--frames-dir`
     (`threads = ... && ps2::g_options.frames_dir.empty()`). Por eso `scale-1..6` y los A/B de
     `upscale2d` midieron un solo hilo (23,58 fps a 1× vs ~35 fps con ventana sin `--frames-dir`).
   - `scripts/run-scenario.py` sólo registra `average_fps` de reloj de pared, sin p95/p99 de frame time,
     conteo de hitches, CPU% por hilo ni desglose de subsistemas.
   - Sin embargo, el runtime **ya incluye** instrumentación nativa lista para usar: `PS2_PROFILE`
     (`ps2run.exe` conserva 53.390 símbolos COFF y secciones `.debug_*`), `PS2_GPU_PROFILE` +
     `scripts/gpu_profile.py`, `PS2_GPU_BENCH`, `PS2_BATCH_LOG`, `PS2_HITCH_LOG`/`PS2_HITCH_PICTURES`,
     `PS2_FRAME_LOG`, `PS2_QUEUE_STATS`, `PS2_IOP_LOAD`, `PS2_VU_TIME`/`PS2_VU_COUNT`, `PS2_CORES`
     y `PS2_NO_LIMIT`.

6. **Subsistema secundario pendiente de medir**:
   - `runtime/src/iop/spu2.cpp:378-427` (`run_reverb`) ejecuta `% size` en cada lectura de celda del
     anillo de reverb (~12 divisiones enteras por paso estéreo). Conviene medirlo con `PS2_IOP_LOAD=1`
     antes de optimizarlo.

## Proposed change

Ejecutar un programa incremental, **medido antes y después de cada paso**, en 6 fases con gate
explícito. Ninguna optimización se acepta sin ganancia reproducible y sin verificación de
determinismo e imagen.

1. **Fase 0 — Suite reproducible de benchmark y perfilado (línea base real)**:
   - Crear `scripts/perf-bench.py` (y opcionalmente escenario JSON en `tests/perf/` sin binarios)
     usando los savestates locales existentes (`state-menu`, `state-movie`, `state-modes`,
     `state-chapter1`, `state-chapter2`, `state-play`).
   - Medir en modo ventana multihilo real **sin `--frames-dir`** (y en modo `PS2_NO_LIMIT=1` para
     desacoplar el pacing de audio): fps promedio, p50/p95/p99 de frame time (`PS2_FRAME_LOG`),
     hitches (`PS2_HITCH_LOG`), `PS2_PROFILE` (top funciones EE), `PS2_VU_TIME`, `PS2_IOP_LOAD`,
     `PS2_QUEUE_STATS` y `PS2_GPU_PROFILE`.
   - Diagnosticar explícitamente `sub_0050b7e0` (`0x50B8B0`) en la meseta de ~9 fps y comparar
     `d3d12` vs `vulkan` y `PS2_TILE=4|8|16`.

2. **Fase 1 — Cobertura AOT de overlays y programas VU1 (elimina `-O0`/`-O1` y stalls)**:
   - Automatizar el registro AOT de los **20 overlays `MWo` faltantes** de `OL.BIN` (sobre los 4
     actuales) y la compilación AOT de los **35 programas de `vu1-live/`** (sumados a los 108 de `vu1/`).
   - Validar el tamaño de `ps2run.exe`/tiempo de build y evaluar `PS2_EE_LIVE_OPT=-O2`/`-O3` como
     respaldo si queda código vivo residual.

3. **Fase 2 — Fast path de `dispatch()` y overlays en el runtime**:
   - Optimizar `runtime/src/dispatch.cpp`:
     - caché MRU / direct-mapped `(pc >> 2) -> {UnitInfo*, entry, base, instance_gen}` en `dispatch()`/`call()`;
     - reemplazar la búsqueda lineal en `module_unit()` por tabla/búsqueda binaria cuando `count > 4`;
     - evitar el operador módulo en `in_place()` (máscara potencia de dos o verificación periódica cada N llamadas);
     - preservar intacta la invalidación al cargar/cambiar overlays o al ejecutar `PS2_WINDOW_FULL=1`.

4. **Fase 3 — Optimización de build y codegen EE (respetando `-ffp-contract=off`)**:
   - Experimentar A/B sobre la suite de Fase 0 con:
     - **ThinLTO** (`-flto=thin`) en `libps2game.a` + `ps2run` (mide impacto real en llamadas cross-unit y tamaño/tiempo de enlace);
     - **`-march=x86-64-v3`** (opt-in si hay compatibilidad, manteniendo `-ffp-contract=off`);
     - **watchpoint de memoria fuera del camino caliente** en builds Release sin `PS2_ENABLE_WATCH` (`memory.hpp:35,93-121`) y/o evaluación de `restrict` sobre `PS2_RAM`;
     - **inlining intra-unidad de funciones hoja cortas** en `recomp/codegen.cpp` (evita pasar por el `switch` de la propia unidad como `unit_0012(c, 426u, ...)`);
     - **PGO** opcional (`-fprofile-instr-generate` / `llvm-profdata`) con perfil de gameplay determinista.
   - Adoptar sólo los cambios con ganancia clara (>3–5 % fuera del ruido) y regresiones nulas en tests.

5. **Fase 4 — Optimización de GPU (`sample_upscale`), threading y subsistemas medidos**:
   - Si Fase 0 confirma coste relevante en `PS2_UPSCALE2D=1`: optimizar `sample_upscale` en
     `runtime/src/gs/gpu/gs.wgsl` precalculando `texel_x`/`texel_y` una vez por fila/columna (4+4 en vez
     de 16+16) y agregando fast-path de 32 bits (`s.dec == 0xFFFFFFFFu && s.tpsm <= 1u`).
   - Aplicar ajustes de `PS2_SPIN_US`, `PS2_VU_SPIN`, `PS2_QOS=1`, `PS2_TILE`, `PS2_GPU_BACKEND`,
     `PS2_FRAME_LATENCY`, `PS2_PRESENT_MODE` y `spu2::run_reverb` **sólo si** Fase 0 demuestra que
     pesan >3 % del frame time.
   - Actualizar la lógica de `--frames-dir` o agregar `--perf` / documentación para no mezclar capturas
     con medición de throughput real.

6. **Fase 5 — Regeneración del parche, regresión, documentación y cierre**:
   - Regenerar `patches/ps2-native-recomp-sword.patch` sobre el commit pineado `2635083` y comprobar
     `git apply --check`.
   - Verificar tests de runtime de CI (8/8), comparativa perceptual de capturas (SSIM/RMSE/hashes),
     determinismo de replay y ejecución de `scripts/port.sh --native-only --no-explore`.
   - Registrar tabla completa antes/después en `docs/analysis/11-rendimiento.md` (o sección fechada)
     y sincronizar `docs/STATUS.md`, `docs/es/STATUS.md` y specs.

## Scope

**In of scope**

- Harness reproducible de benchmark (`scripts/perf-bench.py`) y línea base por subsistema.
- Diagnóstico de `sub_0050b7e0` (`0x50B8B0`) en la meseta de ~9 fps.
- Registro AOT de los 20 overlays `MWo` faltantes y precompilación de los 35 programas `vu1-live`.
- Optimización de `runtime/src/dispatch.cpp`, `runtime/include/ps2/memory.hpp`, `recomp/codegen.cpp`
  (solo si Fase 0/3 lo justifican) y flags de build en `CMakeLists.txt` / `scripts/cxx.sh` / `runtime.sh`.
- Optimización del shader `sample_upscale` en `runtime/src/gs/gpu/gs.wgsl` (si Fase 0/4 lo confirman).
- Ajustes puntuales de threading/GPU/SPU2 respaldados por medición.
- Actualización de `patches/ps2-native-recomp-sword.patch`, tests, documentación y delta specs.

**Out of scope**

- Quitar `-ffp-contract=off` o activar `-ffast-math` (rompe redondeo IEEE/VU y autotests).
- Modificar la política de estiramiento de audio (`host/stretch.hpp`) para ocultar bajos fps.
- Reescribir el renderer GPU (`wgpu`) o migrar a otro backend gráfico (ej. D3D11/Vulkan nativo).
- Cambiar `kFlagFeedback` (`340b5f7`), el muestreo en capa sub-pixel 0, el Hor+ o el comportamiento
  byte-a-byte de `PS2_UPSCALE2D=0` y `PS2_SCALE=1`.
- Repetir enfoques ya descartados: `catmull_fast` (`07-runtime-nativo.md:1214`), offset de medio píxel
  en `gs.wgsl` (`07-runtime-nativo.md:529-537`), fusionar las 6 pasadas `0x3F00` en 1 batch
  (`07-runtime-nativo.md:816-817`).
- Versionar contenido del juego, savestates, logs, perfiles o código C++ generado.

## Risks

- **Ruido de medición en laptop compartida / throttling térmico**: *Mitigación*: usar `PS2_NO_LIMIT=1`,
  repeticiones (mediana de 3 corridas), alimentación conectada, calentamiento previo y separar cambios
  uno a uno; guardar JSON/logs con metadatos de entorno en `work/perf/`.
- **Divergencia numérica o de determinismo en codegen/flags (LTO, PGO, `-march`)**: *Mitigación*:
  mantener siempre `-ffp-contract=off`, correr suite de tests de runtime (`ps2vuregtest`, `ps2spu2test`,
  etc.) y comparar hashes de capturas y `PS2_VU_CHECK` donde aplique.
- **Invalidación incorrecta en caché de `dispatch()` al cambiar overlays**: *Mitigación*: invalidar
  la caché en `add_modules_ranked()`, `register_modules()`, `register_units()` y al expulsar instancias
  en `instance_for()`; probar transiciones menú → Cap. 1 → Cap. 2 → extra stages sin `missing code`.
- **Aumento excesivo de tiempo de compilación/enlace (ThinLTO + 24 overlays AOT + PGO)**:
  *Mitigación*: medir tiempo de build y tamaño de `ps2run.exe` en cada paso; dejar ThinLTO/PGO como
  opciones configurables (p. ej. `PS2_LTO`, `PS2_PGO`) si penalizan demasiado el flujo de `prepare-game`.
- **Compatibilidad de CPU con `-march=x86-64-v3`**: *Mitigación*: mantener detección en tiempo de build
  igual que `PS2_AVX2=auto|0|1` en `scripts/cxx.sh` y desactivar para builds redistribuibles genéricos.
- **Regresión visual en `sample_upscale` o batching GPU**: *Mitigación*: comparar capturas con
  `scripts/upscale-metrics.py` y `scripts/hud-ghost-metrics.py` en 4:3, safe y `--hud-wide` a 1×–3×.
- **Tamano del parche sobre `ps2-native-recomp`**: *Mitigación*: mantener los cambios mínimos,
  aislados y fáciles de proponer upstream; regenerar `patches/ps2-native-recomp-sword.patch` y correr
  `git apply --check` en cada cierre de fase.

## Decisiones

### perf-measure-before-optimize

- **memory_key**: `perf-measure-before-optimize`
- **Elección**: construir primero `scripts/perf-bench.py` reutilizando la instrumentación existente
  (`PS2_FRAME_LOG`, `PS2_PROFILE`, `PS2_GPU_PROFILE`, `PS2_VU_TIME`, `PS2_IOP_LOAD`, `PS2_NO_LIMIT`)
  y ejecutando en modo ventana multihilo **sin `--frames-dir`**, antes de modificar código de runtime.
- **Descartado**: seguir midiendo sólo `average_fps` con `scripts/run-scenario.py --frames-dir` o
  aplicar optimizaciones a ciegas.
- **Justificación**: `host/window.cpp:1968` desactiva el multihilo cuando `--frames-dir` está activo,
  lo que distorsionó las tablas previas (23,58 fps a 1× vs ~35 fps real). `ps2run.exe` ya contiene
  53.390 símbolos COFF, por lo que `PS2_PROFILE` funciona hoy sin reconstruir.
- **Refs**: `host/window.cpp:1968`, `host/profile_win.cpp:1-120`, `runtime/src/gs/gpu/gpu.cpp:1904`,
  `scripts/gpu_profile.py`, `scripts/speedcheck.py`, `AGENTS.md`.
- **Estado**: propuesta (2026-12-28).

### perf-aot-overlays-and-vu1

- **memory_key**: `perf-aot-overlays-and-vu1`
- **Elección**: priorizar el registro AOT de los 20 overlays `MWo` faltantes y la precompilación de
  los 35 programas `vu1-live` sobre optimizaciones agresivas del compilador en vivo.
- **Descartado**: depender de `[ee-live]` en `-O0`/`-O1` para las misiones jugables.
- **Justificación**: el 29 % del `.text` del juego está en overlays y actualmente 20/24 corren vía
  `ee-live` (`-O0`→`-O1`, puntero indirecto `g_live_ram`) con stalls de hasta 10,1 s y 8,2 s en VU1.
  AOT otorga `-O3` + `g_ram[]` directo, elimina stalls y además desbloquea el port futuro a PS Vita.
- **Refs**: `games/sword/overlays/`, `games/sword/ee-live/*.mark`, `games/sword/vu1-live/`,
  `runtime/src/ee_live.cpp:887-895`, `runtime/include/ps2/memory.hpp:14-20`,
  `docs/analysis/10-validacion.md:355-357`.
- **Estado**: propuesta (2026-12-28).

### perf-preserve-fp-determinism

- **memory_key**: `perf-preserve-fp-determinism`
- **Elección**: mantener `-ffp-contract=off` obligatorio en todos los experimentos de build (ThinLTO,
  PGO, `-march=x86-64-v3`) y rechazar `-ffast-math`.
- **Descartado**: habilitar FMA implícito o `-ffast-math` para ganar velocidad.
- **Justificación**: `scripts/cxx.sh:69-70` documenta que fusionar multiply-add redondea una vez en
  lugar de dos y altera los resultados de las unidades vectoriales (VU), rompiendo determinismo y
  autotests.
- **Refs**: `tools/ps2-native-recomp/scripts/cxx.sh:68-73`, `tools/ps2-native-recomp/runtime/src/live_build.cpp:372`.
- **Estado**: aceptada (2026-12-28).

### perf-gate-dispatch-and-codegen

- **memory_key**: `perf-gate-dispatch-and-codegen`
- **Elección**: evaluar caché de `dispatch()`/`instance_for()`, eliminación de `watched<T>()` en
  builds Release sin watchpoint, ThinLTO/PGO e inlining hoja de forma individual (A/B aislado),
  exigiendo ganancia fuera del ruido (>3 %) sin regresiones de correctitud ni build inviable.
- **Descartado**: mezclar múltiples cambios de codegen/flags en un solo commit sin aislar impacto.
- **Justificación**: las barras de título muestran CPU 120–170 % / GPU 0–1 %, y `unit_0012.cpp`
  confirma overhead claro en llamadas cross-unit y `watched<T>()`, pero sin aislar cada palanca no se
  puede saber qué rinde realmente frente al costo de build.
- **Refs**: `runtime/src/dispatch.cpp:54-153`, `runtime/include/ps2/memory.hpp:35-38,93-121`,
  `generated/sword/unit_0012.cpp:4677-4757`, `docs/analysis/07-runtime-nativo.md:244-245,393`.
- **Estado**: propuesta (2026-12-28).

### perf-upscale2d-no-regression

- **memory_key**: `perf-upscale2d-no-regression`
- **Elección**: optimizar `sample_upscale` en `gs.wgsl` manteniendo el mismo resultado matemático
  (precalculando coordenadas y agregando fast-path de 32 bits) en vez de cambiar el filtro Catmull-Rom
  4×4 clampeado.
- **Descartado**: reintroducir `catmull_fast` (descartado sin mejora en UHD 620) o quitar el clamp
  anti-ringing.
- **Justificación**: `docs/analysis/07-runtime-nativo.md:1214` ya midió y descartó `catmull_fast`;
  en cambio eliminar 16 llamadas redundantes a `texel_x`/`texel_y`/CLUT mantiene exactamente la calidad
  actual reduciendo el coste de 2×–6× en FMV y diálogos.
- **Refs**: `runtime/src/gs/gpu/gs.wgsl:668-730`, `docs/analysis/07-runtime-nativo.md:1214,1274-1292`.
- **Estado**: propuesta (2026-12-28).
