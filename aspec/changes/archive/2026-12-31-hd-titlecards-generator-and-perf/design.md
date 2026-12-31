# Design: Generador de tarjetas HD desde `INTER.BIN` + diagnóstico y optimización de performance en tarjetas de capítulo

## 1. Bloque 1 — Protocolo de medición de performance (Windows iGPU + Linux RX 6600)

### 1.1 Línea base ya medida en Windows (`state-ch6-card.state`, `PS2_SCALE=3`, i5-8350U / UHD 620)
- `12050..12110` (60 frames con tarjeta visible):
  - `4:3` (`u0`): `5,08 fps` (`196,83 ms/f`)
  - `16:9 safe` (`u0`): `6,24 fps` (`160,17 ms/f`)
  - `16:9 safe` (`u1`): `6,10 fps` (`163,83 ms/f`)
  - `16:9 wide` (`u0`): `5,92 fps` (`169,00 ms/f`)
  - `16:9 safe` (`PS2_HD_TEXTURES=1`): `5,96 fps` (`167,67 ms/f`)
- `12050..12230` (180 frames incluyendo cierre de tarjeta → combate 3D):
  - Los 120 frames posteriores a la tarjeta (`12110..12230`) rinden `~14,48 fps` (`69,1 ms/f`), confirmando que la tarjeta es **`~2,4×` más lenta** que el combate 3D que sigue.
- `PS2_GPU_BENCH=10,5` (frame `12061`, `16:9 safe`, `PS2_SCALE=3`):
  - `everything = 114,202 ms`, `raster only = 105,503 ms`, `decode only = 9,833 ms`, `snapshot only = 5,897 ms`.
  - 43 pasadas `raster`, 10 `snapshot`, 202 `decode`:
    - `0.0` clear: `10,39 ms` (`32.256` tiles)
    - `0.149` 3D pase 1: `10,63 ms` (`4.369` triángulos, `145` setups)
    - `0.223` 3D pase 2: `15,91 ms` (`5.096` triángulos, `132.464` entradas)
    - ~25 pasadas pequeñas de glow/blur (`0.151..0.166`, `0.224..0.255`): `~20+ ms`
    - `0.259` tarjeta + texto animado: `17,19 ms` (`2.532` primitivas, `32.256` tiles, `122.616` entradas, `area 601.464` = `2,62×` pantalla).

### 1.2 Matriz a ejecutar en la PC Linux (EndeavourOS + AMD RX 6600)
Usando los mismos savestates locales (`state-ch6-card.state` y `state-ch7-card.state`, copiados fuera del repo al kit del usuario) y `ps2run` nativo:
- Escalas: `PS2_SCALE=3` y `PS2_SCALE=6`.
- Modos: `4:3`, `16:9 safe`, `16:9 --hud-wide`.
- Toggles: `PS2_UPSCALE2D=0` vs `1`, `PS2_FMV_MODE=none` vs `realtime`, `PS2_HD_TEXTURES=0` vs `1`.
- Diagnóstico profundo en el caso más lento: `PS2_GPU_BENCH=10,5`, `PS2_BATCH_LOG=1`, `PS2_HITCH_LOG=20`.

### 1.3 Hipótesis y palancas de optimización (a elegir tras las mediciones en RX 6600)
1. **Desacoplar `PS2_UPSCALE2D` en tarjetas/mallas grandes o cuando `PS2_SCALE >= 4`**: hoy `PS2_FMV_MODE=none` + `PS2_UPSCALE2D=1` ejecuta Catmull-Rom 16-tap dentro de `raster()` en cada píxel de los `2.532` triángulos (`~21,6 M` píxeles/frame a `6×`).
2. **Acelerar `mirror_upload` / `bump_page_range` cuando `PS2_HD_TEXTURES=1`**: limitar el hash de páginas de 8 KiB solo a páginas efectivamente referenciadas por texturas 2D candidatas (o desactivar el mirror en páginas `rendered[]` de targets 3D/glow).
3. **Reducir coste del pase de la tarjeta (`0.259`) y de la escena 3D/glow oculta detrás**:
   - Medir con `PS2_TRACE_DRAWS` durante la secuencia completa (`12050..12230`) en qué frames el fondo `512×512` tiene opacidad plena (sin fade) y cuánto cuesta cada etapa en RX 6600.
   - Si en RX 6600 el cuello principal está en la carga de CPU (p. ej. `2.532` draws / `kick()` / `squeeze_2d` / `mark_2d_coverage` en widescreen) vs GPU (3D/glow oculto o binning de 129k tiles a `6×`), optimizar exactamente la etapa dominante y validar visualmente que ningún fade ni frame de transición regrese.

---

## 2. Bloque 2 — Extracción directa de tarjetas desde `INTER.BIN` y botón en el launcher

### 2.1 Formato medido de `INTER.BIN`
- Contenedor **`SIMB`**:
  - Cabecera de 16 bytes: `magic = "SIMB"`, `count` (`657`), `hdr_sectors` (`6`, `data_base = 6 * 2048 = 0x3000`), `total_sectors`.
  - Tabla de `count` entradas de 16 bytes a partir de offset `32`: `(sector, nsec, size, index_or_id)`.
- Cada entrada (`657/657`) envuelve un diccionario **RenderWare 3.7 PS2 TXD** (`version = 0x1C02002D`) empezando en offset `8`:
  - `0x0016` (`rwID_TEXDICTIONARY`) → contiene `N` bloques `0x0015` (`rwID_TEXTURENATIVE`) → cada uno contiene plataforma `"PS2\0"` (`0x00325350`), `0x0002` (`rwID_STRING`: nombre de textura, p. ej. `06title_bg`, `06title_parts`), y el struct nativo PS2 con cabecera GS (`TEX0`/dimensiones/`psm`), píxeles swizzleados o lineales y CLUT.
- Inventario observado en `INTER.BIN`: ~27 tarjetas de capítulo (`01title_bg` … `19_4title_bg`, `100title_bg`, `101title_bg`), sus `*title_parts` y fondos de menú/galería (`bg_clear00`, `clear_bg_doro`, `menu_bg*`, `gallery_bg`, `ranking_bg`, `zako_bg`).

### 2.2 Paridad exacta de hash (`hd_tex::content_hash`)
- El extractor en Python (`scripts/upscale-textures.py --disc <disc>`) debe decodificar cada textura PS2 a RGBA canónico (`R` en byte bajo, alfa escalado igual que `gpu.cpp`: `min(255, a * 2)` o la conversión exacta de `hd_decode_hash` en `gpu.cpp`) y calcular FNV-1a 64-bit sobre `(le32(w), le32(h), rgba)`.
- Gate obligatorio de verificación:
  - `06title_bg` extraída de `INTER.BIN` **DEBE** producir exactamente `cf21b416cb699b86`.
  - `07title_bg` extraída de `INTER.BIN` **DEBE** producir exactamente `427e4aa5a98b1a04`.
- Escalado útil a 1080p:
  - Para texturas `512×512` cuya región visible en pantalla es `512×448` (`*title_bg` y fondos de pantalla completa), `target_size` calcula la altura útil sobre las `448` filas visibles (`ceil(1080 * 512 / 448) = 1234`, es decir `1234×1234` o `2048×2048` en 4× si entra en el presupuesto de 64 MiB — una textura `1234×1234` pesa solo `~5,8 MiB` en `decoded[]`, caben >10 simultáneas en la LRU de 64 MiB!).

### 2.3 Integración en el launcher (`launcher/src/`)
- Reutilizar el patrón ya probado del generador de Pack HD de FMV (`hd_pack_start` / `hd_pack_running` / `hd_pack_progress` / `hd-pack.log`) para añadir un generador dedicado **`hd_tex_pack_*`**:
  - Botón **"Generate HD titlecards" / "Generar tarjetas HD"** en la pestaña Video junto al checkbox `hd_textures`.
  - Invoca `scripts/upscale-textures.py --disc <assets_dir> --out <data_dir>/hd-textures --resume` (detectando `span-ncnn-vulkan` si está instalado o usando `ffmpeg` como fallback), con barra/texto de progreso en vivo, log en `<data_dir>/hd-textures.log` y botón **Abrir log**.
  - Al terminar con éxito, actualiza el contador de PNGs (`count_hd_textures()`) y ofrece/activa `hd_textures = true`.
  - Estrictamente opt-in y nunca ejecutado durante `prepare-game.{ps1,sh}`.
