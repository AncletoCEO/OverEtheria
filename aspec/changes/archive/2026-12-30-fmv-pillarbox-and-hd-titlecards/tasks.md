# Tasks: fmv-pillarbox-and-hd-titlecards

## Phase 1 â€” Bloque 1: Pillarbox 4:3 de FMVs en Widescreen (todos los modos)

- [x] 1.1 Medir en capturas reales la ventana de actividad de `ps2::disc::active_movie()` (`read_frame`) al inicio y fin de `TITLE.PSS` (`512Ã—448`) y `EPI00.PSS`, y la caja vertical exacta en VRAM/framebuffer de un FMV `512Ã—320` (`M02_E1.PSS`).
- [x] 1.2 Actualizar `tools/ps2-native-recomp/runtime/src/gs/gpu/gpu.cpp` y `blit.wgsl`:
  - AÃ±adir flags de pillarbox FMV en `blit.options` (`kOptHdPillarbox = 32u`, `kOptGsPillarbox = 64u`) y encuadre vertical en `blit.hd_reserved` para FMVs `512Ã—320`.
  - Corregir `hd_scene()` para remapear `hd_u = (uv.x - 0.125) / 0.75` en `16:9` (cero estiramiento y cero recorte lateral) y alinear el muestreo `gs` tanto con HUD 4:3 como con `--hud-wide`.
  - Forzar pillarbox 4:3 durante FMVs activos en `16:9` tambiÃ©n en `none` y `realtime` (incluido `--hud-wide` y FMVs `512Ã—320`), dejando `4:3` byte-idÃ©ntico.
- [x] 1.3 Compilar runtime y verificar visualmente + con mÃ©tricas (`TITLE.PSS`, `EPI00.PSS` y `M02_E1.PSS`) en las 4 combinaciones: `4:3`, `16:9 + HUD 4:3`, `16:9 + --hud-wide`, modos `none`/`realtime`/`hd`.

## Phase 2 â€” Bloque 2A: DiagnÃ³stico de tarjetas de capÃ­tulo (4:3 y formato GS)

- [x] 2.1 Capturar tarjetas de capÃ­tulo (`CapÃ­tulo 6`, `CapÃ­tulo 7` y al menos otra) en `16:9` con HUD 4:3 y con `--hud-wide` usando `PS2_TRACE_DRAWS` para medir:
  - `g_2d_cover_cells` y `g_3d_in_frame` durante la tarjeta de capÃ­tulo.
  - Formato `TEX0` (`psm`, `tw`, `th`, `tbp`, `cbp`), cantidad de primitivas/tiles del fondo ilustrado y separaciÃ³n exacta respecto a las letras animadas del tÃ­tulo.
- [x] 2.2 Ajustar `gs.cpp` / `gpu.cpp` si alguna tarjeta de capÃ­tulo no activa el pillarbox 4:3 en `16:9` (incluyendo el caso `--hud-wide` para pantallas puramente 2D sin 3D), y verificar que no haya regresiones en HUD de combate ni diÃ¡logos.

## Phase 3 â€” Bloque 2B: Reemplazo opt-in de texturas 2D HD por hash en el runtime

- [x] 3.1 Implementar `tools/ps2-native-recomp/runtime/src/gs/gpu/hd_tex.hpp`:
  - Ãndice de carpeta `PS2_HD_TEXTURES_DIR` (`<hash16>*.png`), decodificador PNG liviano (sin dependencias externas pesadas), cachÃ© LRU acotada en RAM/GPU y volcado opt-in (`PS2_DUMP_TEXTURES_DIR`).
  - Pruebas unitarias en C++ del hash canÃ³nico, Ã­ndice de carpeta y polÃ­tica LRU.
- [x] 3.2 Integrar `hd_tex.hpp` en `gpu.cpp` y `gs.wgsl`:
  - Seguimiento de generaciÃ³n por pÃ¡gina VRAM (`g_page_gen[512]`) y cachÃ© de hash O(1) para texturas 2D de assets (cero hashing por cuadro; cero coste cuando `PS2_HD_TEXTURES=0`).
  - Alojar las texturas HD en la regiÃ³n extendida de `decoded` (`binding(7)`, preservando el lÃ­mite de 8 storage buffers en `gs.wgsl`), aÃ±adir flag `F_HD_TEX = 1u << 18` y muestreo HD normalizado en `gs.wgsl`.
- [x] 3.3 Validar extremo a extremo sobre las tarjetas de `CapÃ­tulo 6` y `CapÃ­tulo 7` a `PS2_SCALE=1`, `2` y `3`:
  - Volcar texturas con `PS2_DUMP_TEXTURES_DIR`, generar versiÃ³n HD 4Ã— â†’ 1080p, cargar con `PS2_HD_TEXTURES=1` y comprobar en capturas que el fondo sale en HD 1080p y las letras animadas se mueven intactas encima.
  - Verificar paridad byte-a-byte con `PS2_HD_TEXTURES=0` y ausencia de fugas/regresiones de FPS.

## Phase 4 â€” Bloque 2C: Script offline `scripts/upscale-textures.py` y Launcher

- [x] 4.1 Crear `scripts/upscale-textures.py` (opt-in, reanudable, `hd-textures-manifest.json`, rechaza salidas dentro del repo, soporta `span-ncnn-vulkan` con `2x_AniSD_G6i1_SPAN_215K` en 1 pase 2Ã— o 2 pases 4Ã— â†’ 1080p + fallback `ffmpeg`) y su suite de tests en `tests/python/test_upscale_textures.py`.
- [x] 4.2 AÃ±adir `hd_textures` en el launcher (`launcher/src/config.rs`, `ui.rs`, `runner.rs`, `i18n.rs`), con conteo de `.png` detectados, botÃ³n para abrir/crear `hd-textures`, exportaciÃ³n `PS2_HD_TEXTURES=1` + `PS2_HD_TEXTURES_DIR`, y actualizar tests unitarios del launcher + catÃ¡logo i18n (EN y ES).

## Phase 5 â€” VerificaciÃ³n, documentaciÃ³n y cierre

- [x] 5.1 Correr toda la baterÃ­a de verificaciÃ³n: tests C++ del runtime, `pytest`/Python tests, `cargo test` del launcher y `node scripts/check-docs.mjs`.
- [x] 5.2 Documentar las mediciones y capturas en `docs/analysis/` y sincronizar `README.md`, `README.es.md`, `launcher/README.md`, `docs/STATUS.md` y `docs/es/STATUS.md`.
- [x] 5.3 Revisar `git status` (confirmando que ninguna textura, PNG volcado, modelo o `.mp4` estÃ© trackeado) antes de commitear y archivar el change.
