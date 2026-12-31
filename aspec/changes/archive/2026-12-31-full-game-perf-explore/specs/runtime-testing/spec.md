# Spec Delta: runtime-testing (full-game-perf-explore)

## ADDED Requirements

### Requirement: Barrido reproducible de rendimiento sobre el juego completo

El sistema SHALL proveer un catálogo declarativo (`scripts/perf-scenes-full.json`), un
generador de savestates desde la memory card al 100 % (`scripts/build-perf-states.py`) y
una suite `full` en `scripts/perf-bench.py` capaces de medir de forma determinista todas
las etapas principales del juego (Prólogo, las 24 entradas de `Selecc. etapa`, modos
extra, menús, FMV y titlecards) en ejecución real multihilo con ventana.

#### Scenario: Generación determinista de savestates desde el save al 100 %

- **WHEN** se ejecuta `scripts/build-perf-states.py` con `work/memcard-100.ps2` presente
- **THEN** se generan bajo `work/states/` los savestates de cada etapa del catálogo
  guardados al menos 45 frames después del último pulso de botón, y se reporta cualquier
  `missing code`, `[ee-live]`, `[vu-live]` o `halted` inesperado

#### Scenario: Barrido completo con métricas de stutter y clasificación semáforo

- **WHEN** se ejecuta `scripts/perf-bench.py --suite full` sin `--frames-dir`
- **THEN** cada etapa registra `fps`, `p50`/`p95`/`p99`/`max` ms/frame, hitches `>20 ms`
  y `>33,4 ms`, eventos `[ee-live]`/`[vu-live]`, `submits` vs `displays` (`extra_submits`),
  `audio ran dry`/`slowest tempo` y una clasificación automática `green`, `yellow` o `red`

#### Scenario: Reanudación y perfilado profundo del Top-N

- **WHEN** un barrido se ejecuta con `--resume` o `--deep-top 5`
- **THEN** las escenas ya completadas en el JSON se reutilizan sin re-ejecutarse y las
  peores `N` escenas (más toda escena `red`) corren automáticamente una pasada profunda
  con `PS2_GPU_BENCH=1`, `PS2_VU_TIME=1` y `PS2_IOP_LOAD=1`

#### Scenario: Validación en CI sin contenido del juego ni save

- **WHEN** corre la suite de tests Python en CI sin ISO, `.psu`, `.ps2` ni `.state`
- **THEN** `tests/python/test_perf_full_catalog.py` verifica el esquema del catálogo
  (rutas relativas bajo `work/`, IDs únicos, sin rutas absolutas) y la lógica de parseo y
  clasificación con logs sintéticos, sin requerir contenido del juego

#### Scenario: Higiene de repositorio tras el barrido completo

- **WHEN** finaliza la generación de savestates y el barrido completo
- **THEN** `git status --short` no muestra ningún `.psu`, `.ps2`, `.state`, `.png`, `.iso`,
  `.bin` ni carpeta `work/`, quedando en git únicamente scripts, tests y el informe
  métrico en `docs/analysis/17-full-game-perf-explore.md`
