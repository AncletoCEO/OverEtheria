# Tasks: combat-gpu-stutters-and-cache

## Phase 1 — Instrumentación y diagnóstico de stutters de combate real

- [x] 1.1 Añadir contadores `SubmitReason` en `tools/ps2-native-recomp/runtime/src/gs/gpu/gpu.cpp` y resumen final `[perf-summary]` en `game.log` (p50/p95, hitches >33 ms, submits mid-frame, `ee-live`, `vu-live`).
- [x] 1.2 Medir escenas reales de combate intenso (magia/partículas/glow/Overdrive) en Linux RX 6600 (`3×`/`6×`) y Windows iGPU (`1×`/`3×`) con `PS2_GPU_BENCH`, `PS2_BATCH_LOG=1` y `PS2_HITCH_LOG=20` para cuantificar: (a) causa exacta de los submits mid-frame, (b) decodes repetidos entre batches del mismo frame, (c) coste de `snapshot` y pases glow `3F00`/`3E00`, y (d) `DXC` vs `FXC` en Windows D3D12.
      **Gates de regresión derivados de `docs/analysis/17-full-game-perf-explore.md`**: escenas Rojo/pesadas `ch17` (`p95=34,5 ms`, `h33=16`, `cwrap=1145`), `ch19b` (`p95=34,0 ms`, `h33=15`, `cwrap=780`), `ch19c` (`4:3 p95=34,0 ms`, `h33=19`, `cwrap=786`), `prologue` (`max=58,5 ms`, `h33=10`, 50 submits/frame), `ch07` (`h33=10`, 63 submits/frame, `dec=18742`), `ch06` (`h33=8`, `dec=18933`, audio `x1.36`), `ch01` (`cwrap=1861`), `extra-soldados` (`cwrap=1832`) y `titlecard` (`cwrap=1272`, `dec=18520`). (Nota: medición Windows iGPU D3D12 DXC vs FXC diferida a disponibilidad del equipo Windows).

## Phase 2 — Optimización de `g_cache_ring` y deduplicación de `decode` cross-batch

- [x] 2.1 Evaluar A/B en `gpu.cpp`: eliminar el `submit(nullptr)` mid-frame en wrap de `g_cache_ring` (fallback a `g_arena`) y/o ajustar `kCacheWords`, eligiendo la variante con mejores `p95`/`p99` y menor cantidad de hitches sin aumentar presión de memoria innecesaria.
- [x] 2.2 Implementar caché de decodificación cross-batch dentro de un mismo submit en `plan_decodes()` (invalidada al escribir páginas de la textura o al cambiar CLUT), midiendo reducción de dispatches `kDecode` y tiempo GPU en combate 3D.
- [x] 2.3 Aplicar las optimizaciones adicionales sobre `snapshot`/glow/pases 3D que hayan resultado dominantes en la medición de Fase 1 (con kill-switch de diagnóstico y paridad de píxel verificada). (Medido en `17-full-game-perf-explore.md` §4: `snapshot` <= 0,11 ms y glow <= 0,04 ms a 3×/6× en RX 6600; no se introducen atajos innecesarios; además se corrigió el bug de solapamiento inferior de `g_cache_ring` en `cache_insert()`).

## Phase 3 — Validación, parche y documentación

- [x] 3.1 Verificar paridad visual bit a bit (`PS2_PRESENT_DUMP` SHA-256 / `cmp -s`) en combate 3D, diálogos, FMV y tarjetas de capítulo, más `9/9` tests de runtime C++ y `PS2_GS=cpu`. (6/6 escenas bit-exactas, 10/10 tests C++ del runtime y `PS2_GS=cpu` en verde).
- [x] 3.2 Regenerar `patches/ps2-native-recomp-sword.patch` y validar `git apply --check` limpio sobre `2635083`.
- [x] 3.3 Registrar mediciones ANTES vs DESPUÉS en `docs/analysis/18-combat-gpu-stutters.md`, sincronizar `docs/STATUS.md` / `docs/es/STATUS.md` y correr `node scripts/check-docs.mjs`.
