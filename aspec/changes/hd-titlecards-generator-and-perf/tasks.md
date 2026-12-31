# Tasks: hd-titlecards-generator-and-perf

## Phase 1 — Diagnóstico de performance en tarjetas de capítulo (Windows + Linux RX 6600)

- [ ] 1.1 Recolectar mediciones en la PC Linux (EndeavourOS + AMD RX 6600) con el kit de savestates (`state-ch6-card.state` y `state-ch7-card.state`): matriz `4:3` / `16:9 safe` / `16:9 --hud-wide` a `PS2_SCALE=3` y `6`, con `PS2_UPSCALE2D=0/1`, `PS2_FMV_MODE=none/realtime`, `PS2_HD_TEXTURES=0/1`, más `PS2_GPU_BENCH=10,5`, `PS2_BATCH_LOG=1` y `PS2_HITCH_LOG=20`.
- [ ] 1.2 Analizar el cuello exacto reportado en RX 6600 frente a la línea base de Windows (`114,2 ms` GPU a `3×`: `~60+ ms` 3D/glow oculto detrás de la tarjeta + `17,2 ms` malla `0.259` de `2.532` triángulos + eventual coste CPU/upload en carga de texto) y fijar las optimizaciones a aplicar.

## Phase 2 — Extractor directo `INTER.BIN` y resolución 1080p útil en `scripts/upscale-textures.py`

- [ ] 2.1 Implementar el parser puro Python de `SIMB` + RenderWare PS2 TXD (`0x0016`/`0x0015`) para `INTER.BIN` con deswizzle PS2/CLUT idéntico a `gpu.cpp` y cálculo de `hd_tex::content_hash()`.
- [ ] 2.2 Verificar paridad exacta de hash contra las capturas reales del runtime (`06title_bg` == `cf21b416cb699b86`, `07title_bg` == `427e4aa5a98b1a04`) e inventariar todas las tarjetas `*title_bg` (y opcionalmente `*title_parts` / `menu_bg*`) extraídas del disco PAL.
- [ ] 2.3 Añadir `--disc <disc>` y escalado útil a 1080p (contabilizando las 448 filas visibles de las texturas `512×512` → `1234×1234` o configurable) en `scripts/upscale-textures.py`, más tests unitarios con fixtures sintéticos en `tests/python/test_upscale_textures.py`.

## Phase 3 — Botón en un clic en el launcher (EN/ES)

- [ ] 3.1 Añadir proceso en segundo plano `hd_tex_pack_start/running/progress` en `launcher/src/platform.cpp` y `app.hpp` (espejo de `hd_pack_*`), escribiendo `<data_dir>/hd-textures.log` y detectando `span-ncnn-vulkan` / `ffmpeg`.
- [ ] 3.2 Añadir el botón **Generate HD titlecards** / **Generar tarjetas HD** + progreso + abrir log en `launcher/src/main.cpp` y sus claves EN/ES en `launcher/src/i18n.hpp` / `i18n.cpp`, actualizando `config_test` e `i18n_test`.

## Phase 4 — Optimización de performance de tarjetas de capítulo en el runtime

- [ ] 4.1 Implementar las optimizaciones definidas en la Fase 1 en `tools/ps2-native-recomp/runtime/src/gs/` (`gpu.cpp`, `gs.cpp`, `gs.wgsl`).
- [ ] 4.2 Validar en `state-ch6-card.state`, `state-ch7-card.state`, combate (`state-play.state`) y diálogos (`state-modes.state`): medir ganancia de FPS/`ms/f` antes vs después en `3×` y `6×` y comprobar visualmente que los fades de entrada/salida y las letras animadas del título no regresan.
- [ ] 4.3 Regenerar `patches/ps2-native-recomp-sword.patch` y validar `git apply --check` limpio sobre el commit base `2635083`.

## Phase 5 — Verificación, documentación y cierre

- [ ] 5.1 Correr toda la batería de pruebas: runtime C++ (`9/9`), `tests/python/`, launcher C++ (`config_test`, `i18n_test`, `update_test`) y `node scripts/check-docs.mjs`.
- [ ] 5.2 Registrar mediciones de ambas PCs en `docs/analysis/14-titlecards-generator-and-perf.md` y sincronizar `README.md`, `README.es.md`, `launcher/README.md`, `docs/STATUS.md` y `docs/es/STATUS.md`.
- [ ] 5.3 Verificar `git status` limpio (sin savestates, PNGs ni modelos trackeados) antes de commitear y archivar.
