# Proposal: Exploración sistemática de rendimiento del juego completo con el save al 100 %

## Problem

Hasta hoy, los benchmarks reproducibles del proyecto (`scripts/perf-bench.py`, `docs/analysis/11-rendimiento.md` y `docs/analysis/14-titlecards-generator-and-perf.md`) cubren únicamente **6 escenas** (`menu`, `movie`, `modes`, `chapter1`, `chapter2`, `play` — Prólogo) más las pantallas de título. Sin embargo, el juego completo abarca:

- **24 entradas de `Selecc. etapa`** en `Modo Bonific.` (Capítulos 1 a 20 —con los tres encuentros de Cap. 19: *Canción de destrucción*, *El último deseo* y *Dorothy*— más los dos escenarios extra *Soldados de OZ* y *Cain*),
- **Prólogo / `Modo Historia`** (cutscene inicial + tutorial de combate),
- **`Aventura de secuaces`** (overlay `mission12`), **`Aventura de Dorothy`** (código en vivo `0x15B090`) y **`Galerías`**,
- **FMVs `.PSS`**, **transiciones de capítulo / titlecards** y **menús**.

La reseña de usuario en Windows (`v0.1.10`: *"dropping frames pretty drastically out of nowhere"*) y los registros reales en RX 6600 (`ps2run_2026-12-30_11-14-35.log`, con 22 % de la sesión estirando audio hasta `x5.00`) confirman que existen bajones graves fuera de las 6 escenas cortas de `perf-bench.py`. Sin un barrido sistemático de todo el juego con el save al 100 %, corremos el riesgo de optimizar a ciegas sólo el Prólogo y Capítulo 1 mientras quedan capítulos tardíos, jefes, efectos de cámara/partículas, overlays o microprogramas VU1 que rompen los 50/60 Hz.

Además, ya contamos con la base validada en `docs/analysis/10-validacion.md`:
- Save al 100 % del usuario (fuente local, nunca en git): `BESLES-53768OZSAV.psu` (SHA-256 `a076005cf99270172c360f0385bf9878189a83286f1c3076acd6ca45d54accc1`), importable a `work/memcard-100.ps2` con `scripts/mc-import-psu.py` y verificable con `mcformat.py check`.
- Secuencia de navegación ya validada hasta `state-stages.state` (`Modo Bonific. → Selecc. etapa`) y las 24 entradas probadas funcionalmente.

## Proposed change

Crear y ejecutar una campaña reproducible de exploración de rendimiento sobre **el juego completo** usando el save al 100 % (`work/memcard-100.ps2`, siempre fuera de git):

1. **Preparar el banco determinista de savestates en `work/`** (reproducible por script desde `work/memcard-100.ps2`, sin versionar `.psu`, `.ps2`, `.state` ni PNGs):
   - Cubrir las **24 entradas de `Selecc. etapa`** (Capítulos 1–20 + *Soldados de OZ* + *Cain*), más **Prólogo**, **`Aventura de secuaces`**, **`Aventura de Dorothy`**, **menús**, **FMV `.PSS`** y **titlecards**.
   - Cada savestate se guarda lejos de un pulso de botón (regla de estabilidad de `10-validacion.md`: ≥40–50 frames tras el último pulso) ya en gameplay activo (combate / movimiento / efectos), y su generación queda codificada en manifiestos reproducibles en `scripts/scenarios/`.
2. **Extender `scripts/perf-bench.py` para barridos multi-etapa (suite `full-game`)**:
   - Ejecutar todas las etapas en modo real con ventana multihilo (**sin `--frames-dir`**), recolectando por etapa: FPS promedio, `p50`/`p95`/`p99` ms/frame, cantidad y peor duración de hitches (`> 33,4 ms` / `> 20 ms`), eventos `[ee-live]` y `[vu-live]`, `submits` vs `displays` (submits mid-frame), `audio ran dry` / peor tempo, y contadores GS (`upload`, `snapshot`, `decode`, `raster`).
   - Permitir perfilar en barrido rápido (`--scale 3`, 4:3 y 16:9 `safe`) y en barrido de estrés (`--scale 1,3,6` + `PS2_GPU_BENCH=1` + `PS2_VU_TIME=1` + `PS2_IOP_LOAD=1`) sobre el **Top-5 de etapas más lentas**.
   - Clasificar automáticamente cada etapa en semáforo:
     - **Verde**: `p95 <= 20 ms` (≥50 Hz sostenidos), 0 hitches `> 33,4 ms`, 0 `[ee-live]`/`[vu-live]`.
     - **Amarillo**: promedio ≥50 Hz pero con picos puntuales (`p95 > 20 ms` o 1–3 hitches leves).
     - **Rojo**: caídas drásticas (`p95 > 33,4 ms`, audio estirado o hitches graves / compilaciones en vivo).
3. **Producir el mapa completo de rendimiento (`docs/analysis/17-full-game-perf-explore.md`)**:
   - Tabla completa de las ~30 escenas medidas (Linux AMD RX 6600 Vulkan como base local, y preparada para correr el mismo comando en Windows iGPU D3D12).
   - Desglose profundo (`PS2_GPU_BENCH`, `PS2_VU_TIME`, `PS2_IOP_LOAD`, `submits/displays`) de cada etapa en **Rojo** y las peores en **Amarillo**.
   - Backlog priorizado por impacto real que alimente directamente `aspec/changes/runtime-upgrade-and-vu1-aot/` y `aspec/changes/combat-gpu-stutters-and-cache/` (o nuevos changes si aparecen cuellos inéditos: CPU/EE, VU1, SPU2/IOP, disco/streaming o shaders específicos de jefes).

## Out of scope

- Implementar optimizaciones de C++/WGSL dentro de este change (este change es de **instrumentación de barrido, medición exhaustiva y diagnóstico**; las correcciones viven en `runtime-upgrade-and-vu1-aot`, `combat-gpu-stutters-and-cache` y eventuales changes derivados).
- Versionar en git el save `.psu`, la memory card `.ps2`, los savestates `.state`, capturas PNG o volcados de log bajo `work/`.
- Correr el barrido completo en GitHub Actions CI (requiere ISO y save del usuario; en CI sólo corren tests sintéticos de los parsers/manifiestos).

## Risks & open questions

1. **Disponibilidad local del save al 100 % en Linux**: el archivo `BESLES-53768OZSAV.psu` está documentado en `C:\Users\tendo\OneDrive\barkley\sword_of_etheria_pal.zip` y actualmente no se encuentra en `/home/tendoucurien/Cloud/OneDrive/barkley/` en este equipo Linux; el usuario deberá copiar el `.psu` (o `work/memcard-100.ps2`) localmente a `work/` antes de ejecutar la Fase 2.
2. **Variación entre gameplay pasivo y combate intenso**: un savestate con el personaje quieto puede subestimar el costo real de combate (partículas, magia, Overdrive, múltiples enemigos). Cada etapa de combate debe incluir entradas deterministas (`--press`/`--axis`) de cámara + ataques/combo para provocar el trabajo real de CPU/VU1/GS.
3. **Tiempo de ejecución del barrido completo**: 30 escenas × ~10–15 s cada una toma ~5–8 minutos por escala; el runner debe soportar `--filter`, reanudación (`--resume`) y guardar resultados incrementales en JSON bajo `work/perf/` para no perder progreso si una etapa falla o se interrumpe.
