# Tasks: Exploración sistemática de rendimiento del juego completo con el save al 100 %

## Fase 1 — Harness de barrido completo y catálogo (sin contenido del juego)

- [x] 1.1 Crear `scripts/perf-scenes-full.json` con el catálogo completo de ~30 escenas (Prólogo, las 24 entradas de `Selecc. etapa` —Capítulos 1–20 incluidos 19a/19b/19c + *Soldados de OZ* + *Cain*—, `Aventura de secuaces`, `Aventura de Dorothy`, `Galerías`, `menu`, `movie`, `titlecard`), usando rutas relativas bajo `work/states/` y entradas de combate/cámara deterministas.
- [x] 1.2 Crear `scripts/build-perf-states.py` para generar y verificar los savestates desde `work/memcard-100.ps2` (cadena `state-menu` → `state-modes` → `state-stages` → cada etapa) respetando la regla de estabilidad (guardar ≥45 frames tras el último pulso) y soportando `--only` y `--skip-existing`.
- [x] 1.3 Extender `scripts/perf-bench.py` con `--suite core|full`, `--catalog`, `--filter`, `--resume`, `--scales`, `--aspect`, parseo de `[ee-live]`, `[vu-live]`, `submits`/`displays`/`extra_submits`, `audio ran dry`/`slowest tempo`, semáforo `green`/`yellow`/`red`, `--deep-top <N>` (`PS2_GPU_BENCH=1`, `PS2_VU_TIME=1`, `PS2_IOP_LOAD=1`) y exportación a tabla Markdown (`--markdown-out`).
- [x] 1.4 Agregar `tests/python/test_perf_full_catalog.py` probando validación del catálogo JSON (sin rutas absolutas, rutas bajo `work/`), parseo de métricas sintéticas, semáforo `green`/`yellow`/`red` y selección `--deep-top`. Confirmar que toda la suite Python pasa en verde.

## Fase 2 — Importación del save al 100 % y generación de savestates locales

- [x] 2.1 Obtener localmente `BESLES-53768OZSAV.psu` (o `work/memcard-100.ps2`) del usuario en `work/save/` (fuera de git), importarlo con `scripts/mc-import-psu.py` y verificar integridad con `mcformat.py check` (`RESULT: fine`, SHA-256 documentado).
- [x] 2.2 Ejecutar `scripts/build-perf-states.py` para construir los ~30 savestates en `work/states/` y verificar con las capturas de control en `work/perf-states-shots/` que cada savestate aterriza en gameplay/escena activa (ajustando `nav_presses`/`save_frame` si alguna etapa cae en diálogo o transición).
- [x] 2.3 Registrar en el reporte cualquier overlay, función `[ee-live]` o microprograma `[vu-live]` que aparezca durante la generación de los 30 estados (especialmente `Aventura de Dorothy`, `Aventura de secuaces` y capítulos tardíos 15–20 + extras).

## Fase 3 — Barrido de rendimiento del juego completo (Linux AMD RX 6600 Vulkan)

- [x] 3.1 Ejecutar el barrido completo (`scripts/perf-bench.py --suite full --scales 3 --aspect 4:3,16:9`) con ventana real multihilo (sin `--frames-dir`) y guardar el JSON completo en `work/perf/full-game-linux-rx6600.json`.
- [x] 3.2 Ejecutar `--deep-top 5` (y todas las etapas clasificadas en **Rojo**) a escalas `1×`, `3×` y `6×` con `PS2_GPU_BENCH=1`, `PS2_VU_TIME=1`, `PS2_IOP_LOAD=1` y `PS2_QUEUE_STATS=1`, identificando para cada una si el cuello es GPU (overdraw glow/snapshot/submits extra), CPU/EE (intérprete/live-compile), VU1 o IOP/SPU2.
- [x] 3.3 Verificar visualmente en las etapas **Rojo** qué está ocurriendo en pantalla en el frame del peor hitch (magia, jefe, efecto de cámara, streaming de disco, transición de overlay) para correlacionar el número con el evento de gameplay.

## Fase 4 — Informe final y retroalimentación al backlog

- [x] 4.1 Escribir `docs/analysis/17-full-game-perf-explore.md` con la tabla completa de todas las etapas (semáforo Verde/Amarillo/Rojo, métricas, comandos de reproducción), el perfilado profundo del Top-5 y el ranking priorizado de cuellos de botella por impacto real.
- [x] 4.2 Actualizar `aspec/changes/runtime-upgrade-and-vu1-aot/` y `aspec/changes/combat-gpu-stutters-and-cache/` con las escenas **Rojo** descubiertas como gates de regresión concretos (y documentar si surge algún cuello inédito que amerite un change adicional).
- [x] 4.3 Ejecutar `git status --short`, suite de tests Python (`pytest` / `unittest`) y `node scripts/check-docs.mjs` confirmando 0 archivos de contenido del juego/save/savestates en el árbol git.
- [x] 4.4 (Opcional cuando esté disponible el equipo Windows) Correr el mismo comando `--suite full --scales 1,3` en Windows iGPU D3D12 y anexar la comparativa Vulkan vs D3D12 en `docs/analysis/17-full-game-perf-explore.md`. (Diferido a disponibilidad de equipo Windows; documentado explícitamente en `docs/analysis/17-full-game-perf-explore.md` §5).
