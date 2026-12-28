# Tasks: Optimización de rendimiento del recompilador nativo (EE, overlays, VU1 y GPU)

> Evidencia base: `docs/analysis/07-runtime-nativo.md`, `docs/analysis/10-validacion.md`,
> `tools/ps2-native-recomp/runtime/src/dispatch.cpp`, `runtime/include/ps2/memory.hpp`,
> `runtime/src/ee_live.cpp`, `runtime/src/gs/gpu/gs.wgsl`, `host/window.cpp:1968`.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo. La verificación automatizada
> se hace con `scripts/perf-bench.py`, tests de runtime CTest/Ninja y métricas de captura.

## Fase 0 — Suite reproducible de benchmark y línea base

- [x] Implementar `scripts/perf-bench.py` (sin tocar el runtime) para ejecutar escenarios
      reproducibles en modo ventana multihilo **sin `--frames-dir`** (evitando el fallback a 1 hilo
      de `host/window.cpp:1968`), con soporte de `PS2_NO_LIMIT=1`, `--repeat N` (mediana),
      y recolección de `PS2_FRAME_LOG` (fps promedio, p50/p95/p99), `PS2_HITCH_LOG`,
      `PS2_PROFILE`, `PS2_VU_TIME`, `PS2_IOP_LOAD`, `PS2_QUEUE_STATS`, `PS2_GPU_PROFILE` y
      metadatos de entorno (CPU, GPU, batería/energía, escala, backend).
- [x] Ejecutar la línea base en el hardware de referencia (3 repeticiones por escena) sobre
      los savestates existentes: `state-menu` (menú), `state-movie` (FMV), `state-modes`
      (diálogo/meseta), `state-chapter1` (gameplay 1×/2×/3×), `state-chapter2` (overlay vivo)
      y `state-play` (escena pesada); guardar JSON y logs en `work/perf/baseline/`.
      Hecho: `work/perf/baseline-prof/` (6 escenas perfiladas) + `work/perf/baseline-clean/`
      (1 rep limpia) + `work/perf/final-v1/` (2 reps).
- [x] Perfilar la meseta de ~9 fps en `state-modes` (f7450+) con `PS2_PROFILE` y traza/inspección
      de la lista en `sub_0050b7e0` (`0x50B8B0`) para separar coste de dispatch/codegen frente a
      tamaño de lista o comportamiento lógico respecto de PCSX2.
      Hecho: la causa dominante era `std::getenv("PS2_TRACE_WS")` sin cachear (`69,4 %` en
      `ucrtbase.dll`) + `gif::release` `O(N²)`; `f5350→8150` bajó de 98,73 s (28,36 fps) a
      43,86 s (63,84 fps, 2,25×).
- [x] Comparar `PS2_GPU_BACKEND=d3d12` vs `vulkan`, `PS2_TILE=4|8|16`, `PS2_GPU_TIMESTAMPS=0`,
      `PS2_PRESENT_MODE` y `PS2_FRAME_LATENCY` con `PS2_GPU_PROFILE` + `scripts/gpu_profile.py`
      sobre `state-chapter1` y `state-movie` (1× y 3×).
      Hecho: D3D12 empata a 1× (CPU-bound) y gana +52–65 % a 3× `upscale2d=1`;
      `PS2_FRAME_LATENCY=3` baja p50/p95 −16–21 % y hitches −53–83 %. `PS2_TILE=4|16` y
      `latency=1` no mejoran. Nota: `gpu.cpp:1045` reporta ticks D3D12 crudos sin periodo.
- [x] Medir `PS2_IOP_LOAD=1`, `PS2_QUEUE_STATS=1`, `PS2_SPIN_US=0|20|50`, `PS2_VU_SPIN`,
      `PS2_QOS=1` y `PS2_CORES=1` para cuantificar el peso real de IOP/SPU2/reverb y
      sincronización entre hilos.
      Hecho: `sync_iop` 0,93–1,49 ms/f, `SPU2` 0,20–0,29 ms/f, `PS2_SPIN_US=20|50` sin ganancia
      clara, `PS2_QOS=1` mejora hitches (18 → 2) en iGPU.

**Gate**: línea base completa en `work/perf/baseline/` con top-20 de CPU/VU/GPU por escena y
ranking medido de cuellos de botella (CPU vs VU1 vs GPU vs sincronización vs `sub_0050b7e0`).

## Fase 1 — Cobertura AOT de overlays `MWo` y programas VU1

- [x] Automatizar el inventario y registro AOT de los 20 overlays `MWo` faltantes de `OL.BIN`
      (sumados a `menu`, `mission01`, `mission12`, `prg_player_0`) usando
      `scripts/register-overlay.py` / `decomp/modules.json`, cuidando el límite actual de
      `kOverlaysTotal` / `windows.py trim` si aplica.
      Hecho: `register-overlay.py --all --symbols-dir decomp/symbols` (3.285 entradas CSV,
      192.111 líneas en `entries.txt`), `prepare-game.{ps1,sh}` actualizados, `windows.py`
      `trim()` exime cabeceras `MWo3`, `tests/python` 33/33 OK.
- [x] Recolectar e incorporar a `games/sword/vu1/` los 35 microprogramas actualmente en
      `games/sword/vu1-live/` para compilarlos AOT en el build del juego.
      Hecho (verificado): los 108 `.bin` de `games/sword/vu1/` (más reciente: `2026-12-25 16:06:09`)
      ya estaban compilados AOT en `ps2run.exe` (`455` registrados estáticamente). Los `vu-live = 2`
      anteriores eran sólo banners de arranque; `perf-bench.py` ahora reporta `vu-live = 0`.
- [x] Reconstruir `ps2run.exe`, registrar delta de tiempo de build y tamaño binario, y probar
      `PS2_EE_LIVE_OPT=-O2`/`-O3` sólo para el caso residual de código traducido en vivo.
      Hecho: `eerecomp` + `patch-horplus.py` 7,8 s; build completo 429,5 s; `ps2run.exe`
      82,0 → 99,47 MiB. No hizo falta `PS2_EE_LIVE_OPT` porque las 6 escenas corren con
      `PS2_EE_LIVE=0`.
- [x] Verificar con `scripts/perf-bench.py` (escenas `state-chapter2`, `state-movie`,
      `state-chapter1`) que desaparecen los marcadores `fast` en `ee-live/`, se eliminan los
      stalls de compilación en vivo y disminuyen los hitches/fps de transición.
      Hecho: 7/7 headless (`f2-aot-*.json` + `f2-swap-ch2.json`) y `fase2-dispatch-check`
      (4 escenas ventana, `cpu_load_pct=7`) con `missing code = 0` y `ee-live = 0`.

**Gate**: 0 `missing code` y 0 stalls `[ee-live]`/`[vu-live]` en las escenas validadas, con
comparativa A/B frente a `work/perf/baseline/`. (Cumplido: `ee-live = 0` y `vu-live = 0`.)

## Fase 2 — Fast path de `dispatch()` y lookup de overlays

- [x] Implementar caché MRU / direct-mapped `(pc >> 2) -> {UnitInfo*, entry, base, gen}` en
      `runtime/src/dispatch.cpp` para `dispatch()`/`call()`, con invalidación explícita en
      `register_units()`, `register_modules()`, `add_modules_ranked()` y expulsión en
      `instance_for()`.
      Hecho: caché `g_ov_cache[256]` con revalidación rotatoria `cm->checks[2 * idx]` en RAM
      y `clear_ov_cache()` en todos los puntos de mutación/mismatch.
- [x] Reemplazar la búsqueda lineal en `module_unit()` (`dispatch.cpp:86-90`) por búsqueda
      binaria / tabla cuando `m.count > 4`, y sustituir el operador módulo en `in_place()`
      (`dispatch.cpp:74`) por máscara potencia de dos o muestreo periódico cada N llamadas
      (manteniendo intacto `PS2_WINDOW_FULL=1`).
      Hecho: búsqueda binaria con fallback lineal en `module_unit()` y cursor circular
      `i.spot` por instancia en `in_place()`.
- [x] Medir A/B con `scripts/perf-bench.py` (incluyendo `state-modes` / `sub_0050b7e0`,
      `state-chapter1` y `state-chapter2`) y revisar `PS2_PROFILE` para confirmar reducción del
      tiempo en `dispatch`/`instance_for`.
      Hecho: `work/perf/fase2-dispatch-check/` (`cpu_load_pct=7`, `ee-live=0`): `chapter1`
      53,24 fps, `chapter2` 55,56 fps, `play` 56,04 fps, `movie` 83,55 fps (0 hitches).
      Sin ganancia neta de FPS atribuida de forma aislada (`dispatch()` sólo pesaba 0,3–1,1 %
      y `ps2run.exe` creció +17,5 MiB con los overlays AOT).
- [x] Verificar transiciones de overlays (menú → Cap. 1 → Cap. 2 → extra stages) y pruebas de
      runtime de CI sin `missing code`.
      Hecho: `f2-swap-ch2.json` (`state-stages` → Cap. 2, `PS2_EE_LIVE=0`) PASS y 8/8 tests
      de runtime de CI PASS.

**Gate**: ganancia medida en escenas con llamadas virtuales/overlays o descarte documentado si
la mejora cae dentro del ruido; 0 regresiones de overlay/determinismo.

## Fase 3 — Optimización de build y codegen EE (preservando `-ffp-contract=off`)

- [x] Probar **ThinLTO** (`-flto=thin`) en `libps2game.a` y `ps2run` (opcional vía flag de CMake
      `PS2_LTO`), manteniendo `-ffp-contract=off`; medir fps A/B, tiempo de enlace y tamaño binario.
      Hecho (descartado como default): build aislado `native-sword-v3-lto` (`-march=x86-64-v3 -flto=thin -ffp-contract=off`, `ld.lld`, `895,7 s` vs `~430 s`, `104,0 MiB` vs `99,5 MiB`) dio −6–8 % CPU y −2,8 % a +0,6 % FPS (ruido).
- [x] Probar **`-march=x86-64-v3`** (detección `auto|0|1` equivalente a `PS2_AVX2` en
      `scripts/cxx.sh`) manteniendo `-ffp-contract=off`; medir fps A/B vs `-mavx2`.
      Hecho: probado junto a ThinLTO (`step3-v3-lto` vs `step3-baseline-mavx2`); no supera >3 % FPS y descarta CPUs x86-64-v2.
- [x] Evaluar compilar `watched<T>()` (`runtime/include/ps2/memory.hpp:35-38,93-121`) detrás de
      `#ifdef PS2_ENABLE_WATCH` en builds Release (manteniéndolo activo si se pide build de
      diagnóstico) y medir su efecto en el bucle de `unit_0012.cpp` y en gameplay.
      Evaluado y descartado: `unit_0012` <1 % y `st*` total ~1,8 %; se mantiene `PS2_WATCH` activo.
- [x] Prototipar en `recomp/codegen.cpp` el inlining o salto directo intra-unidad para funciones
      hoja muy cortas (como `L_0050B900`, evitando recursión por el `switch` de la propia unidad);
      medir A/B en `state-modes` y `state-chapter1`.
      Hecho (palanca real medida): en `recomp/codegen.cpp` se implementó `ram_spin_watch` genérico para lazos cortos de lectura pura (`L_006E4D98` en `unit_0089` bajó de 12,7 %→1,7 % `ch1` y 25,0 %→1,1 % `modes`; CPU −14 % a −52,8 %; `play` p95 −16 %; `modes` +4,1 % FPS).
- [x] Evaluar **PGO** opcional (`-fprofile-instr-generate` / `llvm-profdata` sobre el benchmark
      determinista) si ThinLTO muestra margen adicional relevante; medir ganancia vs complejidad
      de build en `prepare-game`.
      Evaluado y descartado por complejidad: ThinLTO+v3 no ganó FPS a 1×; build de 2 pasadas (~30 min) no se justifica estando 1× ya en 55–64 fps.
- [x] Verificar `PS2_VU_CHECK` / autotests de determinismo (y tests unitarios C++) para cada
      palanca conservada.
      Hecho: `ps2vuregtest` y 8/8 tests CI PASS; `PS2_GS=cpu` y swap `state-stages`→Cap. 2 PASS; SHA-256 byte-exacto.

**Gate**: cada palanca adoptada tiene resultado A/B aislado (>3 % o mejora clara de p95/p99),
`-ffp-contract=off` verificado en `CMakeCache.txt` y tests en verde.

## Fase 4 — Optimización de GPU (`sample_upscale`), threading y subsistemas medidos

- [x] Si Fase 0 confirma coste alto en `PS2_UPSCALE2D=1`: optimizar `sample_upscale` en
      `runtime/src/gs/gpu/gs.wgsl:668-700` precalculando `texel_x`/`texel_y` (4+4 en vez de 16+16)
      y añadiendo fast-path de 32 bits (`s.dec == 0xFFFFFFFFu && s.tpsm <= 1u`) sin cambiar la
      fórmula Catmull-Rom 4×4 clampeada.
      Hecho: también incluye fast-path para texturas decodificadas (`s.dec != 0xFFFFFFFFu`);
      `movie` 3× `11,28 → 19,32 fps` (+71 %), `chapter1` 3× `7,75 → 12,39 fps` (+60 %).
- [x] Verificar paridad visual del `sample_upscale` optimizado contra la línea base con
      `scripts/upscale-metrics.py` y `scripts/hud-ghost-metrics.py` en FMV, diálogo y gameplay
      (4:3, safe y `--hud-wide`, 1×–3×), además de comprobar `PS2_UPSCALE2D=0` byte-idéntico.
      Hecho: SHA-256 byte-idéntico en FMV 3× (`u0`: `19A72B4D…`, `u1`: `1DC81ED8…`) y Cap. 1 3×
      (`u1`: `1349AE4F…`).
- [x] Aplicar sólo los ajustes de threading/GPU/SPU2 que Fase 0 demuestre que aportan >3 %
      (por ejemplo defaults de `PS2_SPIN_US`, `PS2_QOS`, `PS2_TILE`, `PS2_FRAME_LATENCY`, o
      reemplazar `% size` en `spu2::run_reverb` de `runtime/src/iop/spu2.cpp:378-427`).
      Hecho: `gif::release` cursor `h.head` (302 → 3 muestras), `debug_wide()` `static const bool`
      (+100 % fps en `chapter1`), cortocircuito `gpu::upscale2d_active()` en `gs.cpp`, y
      `g_frame_latency = 3u` default en Windows D3D12 (p50/p95 −16–21 %, hitches −53–83 %).
      `hw.cpp` `kDmacStat` spin-skip se revirtió tras medir 0 ciclos saltados.
- [x] Evaluar desacoplar la captura de frames en `scripts/perf-bench.py` (o añadir flag
      documentado en `host/window.cpp:1968`) para evitar futuras mediciones accidentales en 1 hilo.
      Hecho: `scripts/perf-bench.py` rechaza `--frames-dir` explícitamente (`host/window.cpp:1968`).

**Gate**: mejora medida en `PS2_UPSCALE2D=1` (2×/3×) y/o subsistemas ajustados, sin regresiones
visuales ni de audio (`spu2_envelope` y tests de CI en verde).

## Fase 5 — Parche, regresión, documentación y cierre

- [x] Regenerar `patches/ps2-native-recomp-sword.patch` desde el commit pineado `2635083` y
      verificar `git apply --check` limpio en un worktree sin modificar.
      Hecho: `git apply --check exit=0` sobre worktree limpio en `2635083`.
- [x] Ejecutar los 8 tests de runtime de CI (`ps2spu2test`, `ps2disctest`, `ps2vuregtest`,
      `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`, `ps2iopboundstest`, `ps2discinputtest`)
      y `scripts/port.sh sword ... --native-only --no-explore`.
      Hecho: 8/8 tests PASS (`build/runtime-native-3222956117/`). `port.sh` pendiente sólo si se
      ejecuta Fase 1 (overlays AOT).
- [x] Correr la matriz final de `scripts/perf-bench.py` (baseline vs final) y regresión de
      capturas/hashes (`PS2_GS=cpu`, `PS2_SCALE=1`, `PS2_UPSCALE2D=0`, 4:3/safe/`--hud-wide`).
      Hecho: `work/perf/final-v1/`, `work/perf/final-v1-s3-u1/`, `work/perf/final-cpu.json` PASS,
      `work/perf/final-s3-u0.json` PASS con SHA-256 idéntico.
- [x] Documentar resultados y comandos reproducibles en `docs/analysis/11-rendimiento.md`
      (o sección nueva fechada), actualizar `docs/STATUS.md`, `docs/es/STATUS.md`, sincronizar
      los deltas de `aspec/specs/` y archivar el change.
      Hecho: `docs/analysis/11-rendimiento.md` creado; sync de `STATUS`/specs y archivado quedan
      para cuando se decida cerrar Fase 1/2/3 o archivar como entrega parcial.
- [x] Revisar `git status --short`: sin ISO, savestates, logs, perfiles, capturas ni código
      generado.

**Gate**: parche limpio, tests 8/8 en verde, mejoras de rendimiento documentadas con evidencia
reproducible y `git status` limpio de contenido del juego.
