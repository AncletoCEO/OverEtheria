# Tasks: Modos seleccionables de calidad de FMV (`none` / `realtime` / `hd`)

> Proposal: `aspec/changes/fmv-quality-modes/proposal.md`
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2 + launcher ImGui/SDL2).
> La verificación se hace con `scripts/perf-bench.py`, capturas comparativas (`upscale-metrics.py`),
> tests de unidad del launcher y tests de runtime de CI.

## Fase 0 — Contrato, precedencia y línea base (`6×`, diálogos, titlecard y FMV)

- [x] Capturar línea base reproducible en `state-movie`, `chapter1` y `menu` a `PS2_SCALE=3`
      y `6` con `PS2_UPSCALE2D=1` (`work/perf/fmv-base-*`), registrando FPS, `p50`/`p95` y CPU.
- [x] Confirmar en `runtime/src/ipu/ipu.cpp` que `kCsc` recibe macrobloques `raw[384]` sin
      `quantizer_scale` por macrobloque y mapear la apertura de `MOVIE/xx/*.PSS` en `disc.cpp`.
- [x] Fijar la precedencia exacta entre `PS2_FMV_MODE=none|realtime|hd`, `PS2_LOOK` y
      `PS2_UPSCALE2D` (garantizando `none` = sin cambios frente a `v1.0.1`).

**Gate**: línea base y mapa de capas documentados en `docs/analysis/12-fmv-modes.md`.

## Fase 1 — Opción B: deblock MPEG-2 en `ipu.cpp` + escalador en `blit.wgsl` + desacoplar `6×`

- [x] Implementar *deblocking* ligero en los bordes internos 8×8 de Y en `kCsc`
      (`PS2_FMV_MODE=realtime` / `PS2_IPU_DEBLOCK=1`, apagado en `none`) en
      `runtime/src/ipu/ipu.cpp`.
- [x] Añadir preset `fmv_realtime_scene` (12 lecturas EASU anisotrópico + RCAS acotado + *deblock*
      8×8 selectivo) en `runtime/src/gs/gpu/blit.wgsl`, conectado a bit 4 (`16u`) de `blit.options`
      en `PS2_FMV_MODE=realtime` / fallback `hd`.
- [x] Desacoplar `PS2_UPSCALE2D` en `runtime/src/gs/gpu/gpu.cpp` cuando `PS2_SCALE >= 4`
      y `PS2_FMV_MODE != none`, evitando Catmull-Rom 4×4 en `raster()` sobre `144 MiB` de VRAM.
- [x] Verificar mejora visual en `state-movie` (`frame_08820.ppm`: `blockiness 1.358 → 0.978`,
      `SSIM=0.99999`) y comparativa FPS a `3×` y `6×` (`movie` 6× `5.63 → 8.48 fps`, `+50.6%`;
      `menu` 6× `10.45 → 12.74 fps`, `+21.9%`; `movie` 3× `u0` `26.02 → 26.49 fps`).

**Gate**: cumplido y verificado con 8/8 tests de runtime CI en verde.

## Fase 2 — Opción A (opt-in): pipeline de pack HD y reemplazo en el host

- [x] Diseñar e implementar `scripts/upscale-fmv.py` (separado de `prepare-game.{ps1,sh}`):
      detección de `ffmpeg`/`ffprobe`/`realesrgan-ncnn-vulkan`, inventario puro Python de los
      61 `.PSS` (`3.010,0 MiB`), `--only`, `--dry-run`, `--resume` con manifiesto JSON y guarda
      contra escribir dentro del repo. Probado con 8 tests sintéticos en `tests/python/test_upscale_fmv.py`.
- [x] Añadir hook de detección en `disc.cpp` (`open_folder`) para `MOVIE/xx/*.PSS` con
      fallback automático y limpio a `realtime` cuando falta el vídeo HD o el decodificador externo.
- [x] Puente decodificador de vídeo HD (`runtime/src/gs/gpu/hd_fmv.hpp`) vía pipe binario de
      `ffmpeg` (`PS2_FFMPEG` o `PATH`), sincronizado a `ps2::frame_count()` y timestamp SCR MPEG-2 PS
      leído desde `disc.cpp` (`active_movie()`), con `PROC_THREAD_ATTRIBUTE_HANDLE_LIST` + Job Object
      `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` (0 procesos `ffmpeg` huérfanos).
- [x] Composición en `blit.wgsl` (binding `2` `hd_pixels`, franjas negras y subtítulos de alto
      contraste en `y > 0.72`).
- [x] Pilotos reales con `TITLE.PSS` (`121.588133 s`, `1024×896`, `44.93 s` encode,
      `blockiness 1.618/1.383 → 1.020`) y `EPI00.PSS` (auto-detectado en `state-movie`:
      `3× u1` `19.84 fps`, `6× u1` `8.21 fps`, `3× u0` `25.49 fps`, todos `exit=0`).

**Gate**: cumplido con `ffmpeg` real, fallback limpio verificado cuando falta el vídeo,
8/8 tests de runtime CI PASS y 41/41 tests Python PASS.

## Fase 3 — Selector de 3 modos en el launcher (EN/ES) y documentación

- [x] Añadir `fmv_mode = none|realtime|hd` en `launcher/src/app.hpp`, `config.cpp`,
      `platform.cpp` (`PS2_FMV_MODE` + `PS2_HD_MOVIES_DIR` + `count_hd_movies()`),
      `main.cpp` (selector de 3 modos en pestaña Video + estado del pack HD) e `i18n` (EN/ES).
- [x] Actualizar `launcher/tests/config_test.cpp` (default `none`, roundtrip, alias `a`,
      `apply_environment`) y verificar `i18n_test` (133 keys), `config_test` y `update_test`.
- [x] Regenerar `patches/ps2-native-recomp-sword.patch`, verificar `git apply --check` en
      worktree limpio sobre `2635083` (`exit=0`) y correr 8/8 tests CI + 41/41 `tests/python`.
- [x] Documentar mediciones y comandos de reproducción en `docs/analysis/12-fmv-modes.md`.
- [ ] Sincronizar specs y archivar el change cuando se complete el piloto real de Opción A.
