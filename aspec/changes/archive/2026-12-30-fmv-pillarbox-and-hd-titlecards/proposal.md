# Proposal: Pillarbox 4:3 garantizado en FMVs y tarjetas de capítulo + reemplazo opt-in de texturas 2D HD

## Problem

1. **FMVs en Widescreen (`16:9`) y límite real de upscaling de vídeo**:
   - Tras pruebas comparativas sobre `TITLE.PSS` (`512×448`), `EPI00.PSS` y `M02_E1.PSS` (`512×320`) con `Real-ESRGAN`, 6 presets `ffmpeg`/`libplacebo`, shaders CNN/CRT de `mpv` y modelos `SPAN` (`AniSD`), la compresión MPEG-2 SD original fija un techo duro: ningún upscaler convierte estos `.PSS` en vídeo HD nativo sin artefactos o pérdida de texto chico. `ffmpeg` queda como único motor limpio y estable para el Pack HD.
   - Sin embargo, en Widescreen (`16:9`) existe un **bug real de relación de aspecto** en `tools/ps2-native-recomp/runtime/src/gs/gpu/blit.wgsl` (`hd_scene`):
     - `hd_scene(in.uv)` muestrea el `.mp4` con `in.uv.x ∈ [0, 1]` sobre todo el viewport `16:9` sin remapear `[0.125, 0.875] → [0, 1]`.
     - Consecuencia: en `16:9`, el modo `hd` estira el vídeo `+33 %` horizontalmente y, cuando `hud_pillarbox()` (`blit.options` bit `8`) está activo, encima **recorta 12,5 % a cada costado** en lugar de encajar el cuadro completo dentro del 4:3.
     - En los modos `none` y `realtime`, si el usuario activa `--hud-wide` o reproduce un FMV `512×320` en letterbox (que puede cubrir menos del umbral de `140` celdas en `gs.cpp`), el vídeo también puede estirarse a `16:9`.
   - Quemar barras negras en los `.mp4` con `ffmpeg` no es la solución adecuada: rompería el modo `4:3`, desperdiciaría ~33 % de píxeles en disco/decode/transferencia GPU y dejaría sin corregir los modos `none` y `realtime`.

2. **Tarjetas de capítulo (*titlecards*) en 4:3 y en alta resolución (hasta 1080p)**:
   - Al iniciar cada capítulo el juego muestra una tarjeta estática con ilustraciones de tinta estilo manga sobre fondos limpios y **cero compresión MPEG-2**, con texto del capítulo animado dibujado por separado encima en la GS (`Capítulo 6 / El nuevo OZ`, `Capítulo 7 / Theologia`, etc.).
   - En pruebas medidas sobre capturas reales (`work/chapter6/frame_12100.png` y `work/chapter7/frame_12200.png`), escalar estas ilustraciones a 4× (`2048×1792`) con doble pase de `2x_AniSD_G6i1_SPAN_215K` y bajar a `1440×1080` (4:3 exacto en 1080p) produce un salto visual enorme — trazos nítidos casi vectoriales sin deformar facciones ni ensuciar el fondo (`work/fmv-v2-test/out/ch6_anisd_4x_1080p.png`, `ch7_anisd_4x_1080p.png`).
   - Hoy, con `--hud-wide` activo (o si alguna tarjeta no supera las `140` celdas de cobertura 2D), las tarjetas pueden estirarse a `16:9`. Además, el runtime todavía no ofrece un hook opt-in de **reemplazo de texturas 2D HD** (`hd-textures`) que permita renderizar el fondo ilustrado a resolución 1080p mientras las letras animadas del título siguen moviéndose intactas en su capa superior.

## Proposed change

Abordar ambos frentes en un plan estructurado en dos bloques complementarios:

### Bloque 1 — Pillarbox 4:3 garantizado para FMVs en Widescreen (todos los modos) + Pack HD `ffmpeg` limpio
- Mantener los `.mp4` generados por `scripts/upscale-fmv.py` limpios a su relación nativa (motor `ffmpeg` únicamente, sin barras quemadas, compatibles tanto con `4:3` como con `16:9`).
- En el runtime (`gpu.cpp` + `blit.wgsl`), garantizar que cuando `g_options.widescreen` está activo y se reproduce un FMV (`disc::active_movie()` / `hd_active`):
  - **Modo `hd`**: pintar barras negras limpias fuera de `uv.x ∈ [0.125, 0.875]` y remapear `hd_u = (uv.x - 0.125) / 0.75` para mostrar el 100 % del vídeo en 4:3 exacto sin estiramiento ni recorte lateral; ajustar también el encuadre vertical de los `.PSS` de `512×320` (p. ej. `M02_E1.PSS`) para evitar estiramiento vertical.
  - **Modos `none` y `realtime`**: garantizar 4:3 con barras negras laterales durante FMVs incluso con `--hud-wide` activo o en vídeos `512×320` en letterbox (sin aplicar doble compresión cuando `hud_safe_area()` ya encogió la capa 2D).
  - **Modo `4:3`**: comportamiento idéntico al actual, sin barras adicionales.

### Bloque 2 — Tarjetas de capítulo en 4:3 garantizado + reemplazo opt-in de texturas 2D HD (`hd-textures`)
- **4:3 garantizado en tarjetas de capítulo**: verificar con capturas reales (`Capítulo 6`, `Capítulo 7` y al menos un capítulo adicional) que las tarjetas puramente 2D se presenten en 4:3 centrado en Widescreen tanto con HUD 4:3 como (según regla de pantalla completa 2D sin 3D) con `--hud-wide`.
- **Reemplazo opt-in de texturas 2D HD por hash en el runtime (`hd_tex.hpp` + `gpu.cpp` + `gs.wgsl`)**:
  - Calcular un hash de contenido de 64 bits cacheado por carga en VRAM (solo cuando se actualiza una textura 2D de asset, nunca por cuadro).
  - Modo de volcado opt-in (`PS2_DUMP_TEXTURES_DIR`) para exportar texturas 2D limpias (sin texto/HUD superpuesto) como `<hash16>_<w>x<h>.png` fuera del repo.
  - Modo de reemplazo opt-in (`PS2_HD_TEXTURES=1` / `PS2_HD_TEXTURES_DIR`, por defecto `<user_data>/OverEtheria/hd-textures/`): si existe un PNG HD para el hash, el runtime lo carga con caché LRU acotada y `gs.wgsl` lo muestrea a resolución HD en lugar de la textura PS2 de `512×448`, dejando que las letras animadas del título del capítulo sigan renderizándose arriba sin tocarse.
- **Script offline opt-in (`scripts/upscale-textures.py`) y soporte en el launcher**:
  - Script reanudable e independiente del `prepare` obligatorio que genera texturas 2D HD (hasta 4× / `1440×1080` con `span-ncnn-vulkan` + `2x_AniSD_G6i1_SPAN_215K` si está disponible, o fallback `ffmpeg`) en la carpeta de datos local del usuario (nunca dentro del repositorio).
  - Toggle opt-in en la pestaña Video del launcher (`HD 2D textures` / `Texturas 2D HD`, persistido en `launcher.ini`, con conteo detectado y botón para abrir la carpeta `hd-textures`, en inglés y español).

## Out of scope

- Versionar o distribuir en releases archivos `.mp4`, texturas/titlecards extraídas o upscaladas, binarios de `span-ncnn-vulkan` o pesos de modelos IA (prohibido por las guardrails de `AGENTS.md`).
- Quemar barras negras en los `.mp4` generados por `scripts/upscale-fmv.py`.
- Reemplazar texturas 3D de geometría/personajes o ampliar los 4 MiB lógicos de VRAM de la PS2.
- Modificar el `prepare-game.{ps1,sh}` obligatorio para ejecutar descargas o escalado de texturas automáticamente.

## Risks & open questions

1. **Trazado real de las tarjetas de capítulo en la GS**: antes de codificar el Bloque 2 conviene inspeccionar con `PS2_TRACE_DRAWS` si cada tarjeta es una única textura (`512×448` / `512×512`) o varios tiles/tiras en VRAM (en especial tarjetas divididas en paneles como Capítulo 6), y confirmar si se pueden extraer directo de `INTER.BIN`/`EE*.BIN` o si el flujo inicial más general es dump por hash (`PS2_DUMP_TEXTURES_DIR`).
2. **Interacción de `PS2_SCALE` con texturas HD**: `gs.wgsl` rasteriza sobre el framebuffer escalado (`512·scale × 448·scale`), por lo que una textura 1080p alcanza su nitidez plena a partir de `PS2_SCALE >= 3` (`1536×1344`), mientras que en `2×` (`1024×896`) da supersampling limpio y en `1×` (`512×448`) reduce *aliasing* sin degradar rendimiento.
3. **Presupuesto de memoria GPU para `hd-textures`**: hay que acotar el buffer de GPU/caché LRU (p. ej. 64–128 MiB) y liberar entradas antiguas para no disparar VRAM en equipos con iGPU (como Intel UHD 620).
4. **Duración de detección `disc::active_movie()`**: confirmar el margen de frames (`read_frame` grace window) entre la última lectura de sector `.PSS` y el último cuadro decodificado/mostrado para que el pillarbox 4:3 de FMV no parpadee al inicio ni al final de una cinemática.
