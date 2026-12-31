# Proposal: Generador de tarjetas HD en un clic desde `INTER.BIN` e investigación/optimización de performance en tarjetas de capítulo

## Problem

Tras probar la release `v1.0.5` en hardware real (EndeavourOS + AMD RX 6600), aparecieron dos problemas concretos:

1. **Las tarjetas de capítulo (*titlecards*) siguen sin verse upscaladas en el uso real**:
   - En `v1.0.5`, el launcher solo expone el checkbox `hd_textures` y el botón para abrir la carpeta `hd-textures`, que arranca **vacía (`0 PNGs`)**. Para poblarla hoy el usuario tendría que jugar manualmente todos los capítulos con `PS2_DUMP_TEXTURES_DIR`, descargar `span-ncnn-vulkan` por su cuenta y ejecutar `scripts/upscale-textures.py` desde terminal.
   - Además, `scripts/upscale-textures.py` calcula el tope de `1440×1080` sobre la textura completa de `512×512` (`→ 1080×1080`), pero en las tarjetas de capítulo las últimas 64 filas (`448..511`) no se muestran: el área visible real (`448` líneas) queda en `945 px` en lugar de aprovechar los `1080 px` completos.
   - Medición directa sobre `work/game/disc/INTER.BIN`: el archivo es un contenedor `SIMB` con **657/657 entradas RenderWare PS2 TXD sin comprimir** que ya contiene nombradas **todas las ~27 ilustraciones de capítulo** (`01title_bg` … `19_4title_bg`, `100title_bg`, `101title_bg`), sus capas de texto (`*title_parts`) y fondos de menú/galería (`menu_bg*`, `gallery_bg`, `clear_bg*`).

2. **Lentitud marcada al cargar la tarjeta de capítulo con el texto animado en Widescreen**:
   - Medición base en `work/fmv-pillar/state-ch6-card.state` (`PS2_SCALE=3`, Intel UHD 620):
     - Frames `12050..12110` (tarjeta activa con texto animado): **`5,08–6,24 fps` (`160–197 ms/f`)**.
     - Frames `12110..12230` (combate 3D tras cerrarse la tarjeta): **`14,48 fps` (`69,1 ms/f`)** — la tarjeta estática resulta **`2,4×` más lenta que el combate 3D**.
   - Desglose con `PS2_GPU_BENCH=10,5` (frame `12061`, `114,2 ms` GPU):
     - El juego sigue renderizando **toda la escena 3D de la misión + ~25 pasadas de glow/blur detrás de la tarjeta** (`~10.000` primitivas, `~60+ ms`), y encima dibuja la malla 2D de la tarjeta + texto (`0.259`: `2.532` primitivas, `32.256` tiles, `122.616` entradas de tile, `area 601.464` = `2,62×` overdraw de pantalla completa, **`17,2 ms` solos a `3×`**).
     - En `6×` (`129.024` tiles) y en Widescreen sobre Vulkan/RADV (RX 6600) —especialmente combinado con `PS2_UPSCALE2D=1`, `PS2_FMV_MODE` o `PS2_HD_TEXTURES=1`— falta además el perfil exacto en esa PC Linux para distinguir cuánto viene de: (a) el 3D/glow oculto detrás de la tarjeta, (b) el overdraw/binning de la malla de `2.532` triángulos 2D, (c) `PS2_UPSCALE2D=1` cuando `PS2_FMV_MODE=none`, o (d) `mirror_upload`/`bump_page_range` en CPU durante el frame de carga del texto.

## Proposed change

### Bloque 1 — Investigación reproducible de performance en tarjetas de capítulo (Windows iGPU + Linux RX 6600) y optimización medida
- Proveer un protocolo y kit reproducible de medición (fuera de git para los savestates `state-ch6-card.state` y `state-ch7-card.state`, más guión reproducible en el repo sin contenido del juego) que corra la matriz completa en la PC Linux (RX 6600 / Vulkan RADV) y en Windows:
  - `4:3`, `16:9 safe` y `16:9 --hud-wide`
  - `PS2_SCALE=3` y `PS2_SCALE=6`
  - `PS2_UPSCALE2D=0/1`, `PS2_FMV_MODE=none/realtime/hd`, `PS2_HD_TEXTURES=0/1`
  - Con `PS2_GPU_BENCH=10,5`, `PS2_BATCH_LOG=1` y `PS2_HITCH_LOG=20`.
- Con los números reales de ambas GPUs, implementar las optimizaciones seguras de mayor impacto en `gpu.cpp`/`gs.cpp`/`gs.wgsl` sin romper los fades de entrada/salida (donde la escena 3D sí es parcialmente visible):
  - Evaluar y medir: (1) evitar `sample_upscale` 16-tap innecesario sobre la malla 2D de la tarjeta o desacoplar mejor `PS2_UPSCALE2D` en escalas altas, (2) reducir el coste del pase `0.259` (2.532 primitivas / `122.616` entradas) y/o evitar `mirror_upload`/`bump_page_range` sobre páginas no candidatas, y (3) solo si el alfa de la tarjeta es 100 % opaco (alpha=0x80 sin blend transparente), evaluar omisión/recorte seguro del trabajo oculto detrás.

### Bloque 2 — Extracción directa desde `INTER.BIN` y botón de generación en un clic en el launcher
- Añadir a `scripts/upscale-textures.py` el modo `--disc <disc>` (puro Python) que:
  - Lee `INTER.BIN` (`SIMB` + RenderWare PS2 TXD `0x0016`/`0x0015`), extrae todas las ilustraciones `*title_bg` (y opcionalmente fondos de menú `--include-menus`), decodifica su `PSMT8` + CLUT exactamente igual que `gpu.cpp` y calcula el **mismo hash canónico de 64 bits** (`hd_tex::content_hash()`), verificado contra `cf21b416cb699b86` (`06title_bg`) y `427e4aa5a98b1a04` (`07title_bg`).
  - Ajusta el tamaño objetivo para que las `448` filas visibles de las texturas `512×512` alcancen `1080 px` útiles (`1234×1234` o tope configurable), usando `span-ncnn-vulkan` (`2x_AniSD_G6i1_SPAN_215K`) si está disponible o fallback `ffmpeg` (`-pix_fmt rgba`), siempre en `<user_data>/OverEtheria/hd-textures/`.
- Exponer en la pestaña Video del launcher el botón **"Generate HD titlecards" / "Generar tarjetas HD"** (opt-in, nunca llamado por `prepare`, con progreso en vivo, detección de `span-ncnn-vulkan`/`ffmpeg`, log propio y actualización inmediata del contador de PNGs), eliminando la necesidad de volcar capítulo por capítulo con `PS2_DUMP_TEXTURES_DIR`.

## Out of scope

- Versionar savestates (`*.state`), `INTER.BIN`, texturas extraídas o upscaladas, binarios de `span-ncnn-vulkan` o pesos IA en git o en las releases.
- Ejecutar generación de tarjetas HD durante el `prepare` obligatorio.
- Alterar la fidelidad visual durante los fades translúcidos entre la tarjeta de capítulo y la escena 3D.

## Risks & open questions

1. **¿El cuello en la RX 6600 (Linux/Vulkan) es distinto al de Intel UHD 620 (Windows)?** La Fase 1 mide primero en la RX 6600 con `state-ch6-card.state` y `state-ch7-card.state` antes de tocar `gpu.cpp`/`gs.cpp`.
2. **Paridad exacta de hash entre `INTER.BIN` (RenderWare PS2 TXD) y VRAM en runtime**: los CLUTs de PS2 aplican *swizzle* CSM1 (intercambio de bloques 8–15 y 16–23 cada 32 entradas) y alfa PS2 (`0x80` = opaco vs `0xFF`). El extractor debe reproducir exactamente la decodificación de `gpu.cpp` para garantizar `100 %` de acierto de hash en todas las tarjetas.
3. **Capas `*title_parts` (letras animadas del título)**: verificar si conviene escalar también las texturas `*title_parts` (`256×128 PSMT4`, localizadas por idioma) o si solo conviene escalar `*title_bg` manteniendo el texto animado con muestreo limpio.
4. **Calidad sin `span-ncnn-vulkan`**: en máquinas donde el usuario solo tenga `ffmpeg`, evaluar si el botón del launcher debe usar un filtro limpio de line-art (`zscale`/`lanczos` + `cas` suave o `libplacebo`) para que incluso sin `span-ncnn-vulkan` la mejora sea apreciable, e informar claramente qué motor usó.
