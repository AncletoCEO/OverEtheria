# Design: Exploración sistemática de rendimiento del juego completo con el save al 100 %

## Context & prerequisites

- **Regla de oro del repo**: jamás versionar `.iso`, `.psu`, `.ps2`, `.state`, PNGs ni logs crudos; sólo código del harness, manifiestos declarativos (sin rutas absolutas) y métricas/análisis escritos en `docs/analysis/`.
- **Save de entrada**: `BESLES-53768OZSAV.psu` (SHA-256 `a076005cf99270172c360f0385bf9878189a83286f1c3076acd6ca45d54accc1`) → importado localmente a `work/memcard-100.ps2` mediante:
  ```bash
  python3 scripts/mc-import-psu.py work/save/BESLES-53768OZSAV.psu work/memcard-100.ps2 --force
  python3 tools/ps2-native-recomp/scripts/mcformat.py check work/memcard-100.ps2
  ```
- **Condición crítica de `perf-bench.py`**: medir siempre con `--window` y **nunca** con `--frames-dir` (porque `host/window.cpp` desactiva el modo multihilo cuando `frames_dir` está activo). Las capturas de verificación visual (si se necesitan para confirmar que un savestate aterrizó en combate y no en una pantalla de carga) se hacen en una pasada separada previa de generación de savestates, nunca durante el benchmark de rendimiento.

## Architecture

### 1. Catálogo declarativo de etapas (`scripts/perf-scenes-full.json`)

En lugar de hardcodear 30 diccionarios en Python, se agrega un catálogo JSON versionado (`scripts/perf-scenes-full.json`) con dos secciones por escena:

1. **Receta de generación del savestate** (para regenerar `work/states/<id>.state` desde `work/state-stages.state` o `work/state-modes.state` de forma determinista con `scripts/run-scenario.py`):
   - `parent_state`: `work/state-menu.state` | `work/state-modes.state` | `work/state-stages.state`
   - `nav_presses`: pulsos deterministas para elegir la entrada exacta del menú (`down` × N + `cross`, saltar diálogo inicial si aplica) y aterrizar en gameplay activo.
   - `save_frame`: frame de guardado estable (≥45 frames después del último pulso).
   - `verify_frame`: frame de captura opcional para inspección visual en `work/perf-states-shots/<id>/` (ignorado por git).
2. **Receta de benchmark** (consumida por `scripts/perf-bench.py --suite full`):
   - `id`: identificador corto (`ch01`..`ch19a`/`ch19b`/`ch19c`, `ch20`, `extra-soldados`, `extra-cain`, `prologue`, `aventura-secuaces`, `aventura-dorothy`, `gallery`, `menu`, `movie`, `titlecard`).
   - `name`: nombre legible del capítulo/modo.
   - `category`: `story` | `chapter` | `boss` | `extra` | `bonus-mode` | `menu` | `fmv` | `titlecard`.
   - `state`: `work/states/<id>.state`.
   - `start_frame` y `frames` (p. ej. `450` frames = 9 s a 50 Hz de acción real).
   - `presses` y `axes`: secuencia determinista de movimiento, giro de cámara y combos/ataques (`square`/`triangle`/`cross`/`circle` + stick) para ejercitar combate, partículas, cámara y audio.

### 2. Generador/validador de savestates (`scripts/build-perf-states.py`)

Un script auxiliar pequeño (reutilizando `scripts/run-scenario.py`):
- Verifica que existe `work/memcard-100.ps2` y genera primero la cadena base (`state-menu.state` → `state-modes.state` → `state-stages.state`) si falta.
- Recorre el catálogo `scripts/perf-scenes-full.json` (con `--only <id,...>` y `--skip-existing`), genera cada `work/states/<id>.state` con `--window` (para no perder inicialización GPU si aplica) y guarda una captura de control en `work/perf-states-shots/` para confirmar visualmente que el estado está en acción y no atascado en menú o transición.
- Detecta y reporta en el acto si alguna entrada dispara `missing code`, `[ee-live]`, `[vu-live]` o `halted`.

### 3. Extensión de `scripts/perf-bench.py` para suite completa y diagnóstico profundo

Se amplía `scripts/perf-bench.py` manteniendo compatibilidad 100 % con los comandos actuales (`--scenes menu,play`, etc.):

- `--catalog scripts/perf-scenes-full.json` (o `--suite full` vs `--suite core`, default `core` para no romper flujos existentes).
- `--filter <glob/csv>` y `--resume <work/perf/run.json>` para reanudar barridos largos sin repetir escenas completadas.
- `--scales 1,3,6` y `--aspect 4:3,16:9` para barrer combinaciones de resolución y widescreen en un solo informe.
- **Nuevas métricas parseadas del log de `ps2run` por escena**:
  - Frame times (`PS2_FRAME_LOG`): `fps`, `mean_ms`, `p50_ms`, `p95_ms`, `p99_ms`, `max_ms`, `cpu_p95_ms`, `wait_win_p95_ms`, `wait_snd_p95_ms`.
  - Hitches (`PS2_HITCH_LOG=20`): `hitches_20ms`, `hitches_33ms`, `worst_hitch_ms`.
  - Compilaciones en vivo: `ee_live_count`, `ee_live_ms_total`, `vu_live_count`, `vu_live_ms_total` (parseando los tags `[ee-live]` / `[vu-live]`).
  - Salud de submits GS: `gs_submits`, `gs_displays`, `gs_extra_submits` (`submits - displays`), `gs_uploads`, `gs_snapshots`, `gs_decodes`, `gs_rasters`.
  - Audio: `audio_ran_dry_count`, `audio_slowest_tempo`, `audio_stretched_sec`.
  - Clasificación automática `status`:
    - `green`: `p95_ms <= 20.0` AND `hitches_33ms == 0` AND `ee_live_count == 0` AND `vu_live_count == 0`.
    - `red`: `p95_ms > 33.4` OR `max_ms > 100.0` OR `ee_live_count > 0` OR `vu_live_count > 0` OR `audio_slowest_tempo >= 1.5`.
    - `yellow`: resto de casos (p. ej. `20.0 < p95_ms <= 33.4` o hitches ocasionales `< 100 ms`).
- **Modo `--deep-top <N>`**: al terminar el barrido rápido, selecciona automáticamente las `N` escenas con peor `p95_ms` / `worst_hitch_ms` y las re-ejecuta con `PS2_GPU_BENCH=1`, `PS2_VU_TIME=1`, `PS2_IOP_LOAD=1` y `PS2_QUEUE_STATS=1`, guardando el desglose exacto (qué pase GPU, qué microprograma VU1 o qué función EE domina el tiempo) en el JSON del reporte.
- **Exportador Markdown (`--markdown-out`)**: genera la tabla resumen ordenada por severidad (`red` → `yellow` → `green`) y el resumen del Top-N profundo para volcar directamente a `docs/analysis/17-full-game-perf-explore.md`.

### 4. Relación con los otros dos changes

```
full-game-perf-explore (este change: mapa completo del juego)
   │
   ├── Detecta nuevos [ee-live] / [vu-live] / overlays faltantes
   │      └──► alimenta runtime-upgrade-and-vu1-aot
   │
   ├── Detecta capítulos/jefes con submits extra, glow/snapshot o bandwidth GPU
   │      └──► alimenta combat-gpu-stutters-and-cache
   │
   └── Si descubre cuellos inéditos (EE/CPU, SPU2, disco, shader de jefe)
          └──► abre tickets/changes específicos respaldados por medición
```

## Validation plan

1. **Tests unitarios Python (`tests/python/test_perf_full_catalog.py`)**:
   - Valida el esquema de `scripts/perf-scenes-full.json` (sin rutas absolutas, todos los `state` bajo `work/`, IDs únicos, `frames > 0`, categorías válidas).
   - Valida con logs sintéticos el parser de nuevas métricas (`ee_live`, `vu_live`, `gs_extra_submits`, `audio_slowest_tempo`, clasificación `green`/`yellow`/`red`) y el selector `--deep-top`.
   - Corre en CI sin necesidad de ISO ni save.
2. **Corrida real local (Linux RX 6600 Vulkan)**:
   - Importar `BESLES-53768OZSAV.psu` → `work/memcard-100.ps2` y validar con `mcformat.py check`.
   - Generar todos los savestates con `scripts/build-perf-states.py` y verificar visualmente que cada uno corresponde a su etapa.
   - Ejecutar barrido completo a `3×` (4:3 y 16:9 `safe`) y `--deep-top 5` a `1×`, `3×`, `6×`.
   - Documentar resultados completos, comandos de reproducción y clasificación en `docs/analysis/17-full-game-perf-explore.md`.
3. **Corrida opcional en Windows (iGPU D3D12)**:
   - El mismo comando corre en Windows con `tools\python\python.exe scripts\perf-bench.py --suite full ...` para comparar directamente D3D12/iGPU frente a Vulkan/RX 6600 y confirmar que las escenas en Rojo reproducen los bajones reportados en `v0.1.10`.
4. **Verificación de higiene git**:
   - `git status --short` confirma 0 archivos `.psu`, `.ps2`, `.state`, `.png`, `.iso`, `.bin` ni carpetas `work/` rastreadas.
