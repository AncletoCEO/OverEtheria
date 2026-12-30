# Design: Pillarbox 4:3 en Widescreen (FMVs y titlecards) + Texturas 2D HD opt-in

## 1. Bloque 1 — Pillarbox 4:3 de FMVs en Widescreen

### 1.1 Estado actual y raíz del problema
- `gpu.cpp` configura el viewport de presentación con `aspect = g_options.widescreen ? 16.0f / 9.0f : 4.0f / 3.0f` (`lines 1179, 2829`).
- `gs.cpp` solo aplica `squeeze_2d` (×0,75 centrado en `x = 256`, rango UV `[0.125, 0.875]`) cuando `ps2::hud_safe_area()` es verdadero (`g_options.widescreen && !g_options.hud_wide`), y activa `hud_pillarbox()` (`blit.options` bit `8u`) solo cuando `g_2d_cover_cells >= 140 && !g_3d_in_frame`.
- `blit.wgsl`:
  - Línea 371: si `(blit.options & 8u) != 0u`, pinta negro fuera de `in.uv.x ∈ [0.125, 0.875]`.
  - Línea 376: `hd_scene(in.uv)` muestrea `hd_pixels` usando `in.uv` sin remapear `[0.125, 0.875] → [0.0, 1.0]`.
  - Consecuencia: en `16:9` con `hd_active == 1`, el vídeo HD se estira a `16:9` y si bit `8u` está encendido se recortan 12,5 % a izquierda y derecha.

### 1.2 Tabla de comportamiento deseado en `blit.wgsl` + `gpu.cpp`

Sea `fmv_active = (hd_active != 0u) || is_movie_live()`, donde `is_movie_live()` consulta `ps2::disc::active_movie()` con una ventana de gracia pequeña de frames desde `read_frame` (p. ej. `<= 90` frames, calibrada midiendo inicio/fin de `TITLE.PSS` y `EPI00.PSS`, y apagada si `g_3d_in_frame` está activo).

Nuevos bits en `blit.options` (sin cambiar el tamaño de 48 bytes de `struct Blit`):
- Bit `3u` (`8u`, existente): máscara negra de barras laterales (`in.uv.x < 0.125 || in.uv.x > 0.875`).
- Bit `5u` (`32u`, nuevo `kOptHdPillarbox`): en `hd_scene`, remapear `hd_uv.x = (uv.x - 0.125) / 0.75`.
- Bit `6u` (`64u`, nuevo `kOptGsPillarbox`): cuando `gs.cpp` **no** encogió el framebuffer 2D (`g_options.widescreen && g_options.hud_wide`), remapear también el `uv.x` usado para `scene()` / `fmv_realtime_scene()` / `sharp_scene()` como `(in.uv.x - 0.125) / 0.75`.

| Escenario | `gs.cpp` encogió 2D? | Bit `8u` (barras) | Bit `32u` (remap HD) | Bit `64u` (remap GS) | Resultado en pantalla |
|---|---|---|---|---|---|
| `4:3` (`!widescreen`) | No | `0` | `0` | `0` | 4:3 completo, byte-idéntico al actual |
| `16:9` + HUD 4:3 + FMV `none`/`realtime` | Sí (`[0.125, 0.875]`) | `1` (forzado si `fmv_active`) | `0` | `0` | FMV 4:3 exacto con barras negras, incluso en `512×320` |
| `16:9` + HUD 4:3 + FMV `hd` | Sí (`[0.125, 0.875]`) | `1` | `1` | `0` | HD remapeado a `[0.125, 0.875]`, `gs` leído en `uv` (subtítulos/franjas alineados) |
| `16:9` + `--hud-wide` + FMV `none`/`realtime` | No (`[0, 1]`) | `1` | `0` | `1` | FMV remapeado a 4:3 con barras negras (sin tocar gameplay 3D) |
| `16:9` + `--hud-wide` + FMV `hd` | No (`[0, 1]`) | `1` | `1` | `1` | Tanto HD como overlay GS remapeados a 4:3 exacto con barras negras |

### 1.3 Encuadre vertical para FMVs `512×320` en `hd_scene`
- En `MOVIE/00..02`, muchos `.PSS` (p. ej. `M02_E1.PSS`) son `512×320` en lugar de `512×448`.
- En el framebuffer GS de `512×448`, el juego dibuja el vídeo `512×320` centrado verticalmente con bandas negras arriba y abajo (`64` líneas arriba y `64` abajo, es decir `uv.y ∈ [64/448, 384/448] = [0.142857, 0.857143]`).
- Durante la fase 1 mediremos la caja vertical real en una captura de `M02_E1.PSS`. Cuando `hd_h * src.width < hd_w * src.height` (p. ej. `1024×640` sobre `512×448`), `blit.hd_reserved` (palabra 11 libre en `struct Blit`, 2 × `u16` normalizados `[y0, y1]` o margen `pad_y`) permitirá mapear `hd_uv.y` exactamente a la banda vertical activa sin estirar `320 → 448`.

---

## 2. Bloque 2 — Tarjetas de capítulo en 4:3 y texturas 2D HD (`hd-textures`)

### 2.1 Tarjetas de capítulo en 4:3
- En `gs.cpp`:
  - Confirmar con capturas reales en `16:9` (`state-chapter1` / transición a Cap. 6 / Cap. 7) cuántas celdas (`g_2d_cover_cells`) cubren las tarjetas de capítulo y si `g_3d_in_frame` permanece `false`.
  - Si alguna tarjeta con fondo limpiado por `CLEAR` queda por debajo de `140` celdas, ajustar la detección (o contar primitivas 2D grandes a pantalla completa) para que `hud_pillarbox()` se active de forma consistente.
  - Cuando `--hud-wide` está activo: si la pantalla completa es puramente 2D sin 3D (menú de fondo estático / tarjeta de capítulo / FMV), evaluar vía `kOptGsPillarbox` (bit `64u`) que las tarjetas de capítulo mantengan 4:3 centrado sin deformar los rostros manga, preservando el HUD extendido únicamente durante gameplay 3D (`g_3d_in_frame == true`).

### 2.2 Arquitectura del reemplazo opt-in de texturas 2D HD (`hd_tex.hpp` + `gpu.cpp` + `gs.wgsl`)

```text
  Juego (EE) ──HWREG upload──► VRAM 4 MiB (gs.cpp/gpu.cpp)
                                   │
                       (solo cuando cambia VRAM de textura 2D asset)
                                   ▼
                      Hash FNV-1a 64-bit (texels + CLUT)
                         ├── PS2_DUMP_TEXTURES_DIR ─► <hash16>_<w>x<h>.png
                         └── PS2_HD_TEXTURES_DIR   ─► lookup O(1) en índice en memoria
                                                           │ (hit)
                                                           ▼
                                             Caché LRU GPU (g_hd_tex, <= 128 MiB)
                                             Setup.flags |= F_HD_TEX (bit 18)
                                             Setup words: hd_offset, hd_w, hd_h
                                                           │
                                                           ▼
                                             gs.wgsl: muestrea g_hd_tex con UV normalizado
                                             (texto animado del capítulo se dibuja en otro draw encima)
```

#### Decisiones clave de diseño
1. **Cero impacto cuando está apagado (`PS2_HD_TEXTURES=0`, default)**:
   - Sin escaneo de carpeta, sin hashing, sin buffer GPU extra (solo un buffer dummy de 16 bytes para el binding si es necesario o reutilización del layout), salida byte-idéntica a la línea base.
2. **Hashing perezoso por versión de página VRAM (cero hashing por cuadro)**:
   - `gpu.cpp` ya mantiene rangos de páginas VRAM en `upload()` y `load_clut()`. Incrementar un contador de generación por página de VRAM (`std::uint64_t g_page_gen[512]`, 4 KiB en RAM) cuesta nanosegundos.
   - En `draw()` / `plan_decodes()`, solo para texturas 2D de asset (`layer_2d && textured && !reads_framebuffer && !samples_frame_target`) con tamaño mínimo configurable (p. ej. `>= 64×64` o `>= 128×128`), consultamos un mapa `(tbp, tbw, psm, tw, th, cbp, page_gen_hash) → TexHashEntry`. Si la generación de páginas no cambió, el lookup es O(1) y no lee VRAM ni re-hashea.
   - Para el hash de contenido canónico (estable entre ejecuciones y entre `PS2_SCALE=1..6`): se decodifica a RGBA en CPU **una sola vez por textura única nueva** (desde `gs::memory()` + CLUT), se calcula FNV-1a 64-bit sobre `(w, h, rgba_bytes)` y se guarda en caché. Así el hash no depende del layout interno de `vram[]` ni de `PS2_SCALE`.
3. **Muestreo HD en `gs.wgsl` (`F_HD_TEX = 1u << 18`)**:
   - Añadir `@group(0) @binding(8) var<storage, read> hd_tex: array<u32>;` (verificando límites `maxStorageBuffersPerShaderStage` en Vulkan/D3D12 — actualmente `gs.wgsl` usa 8 bindings `0..7` y el límite estándar WebGPU es `>= 8`! **OJO**: si `maxStorageBuffersPerShaderStage == 8` en algún driver/backend, **reutilizamos `decoded` (`binding(7)`) ampliado o reservando una región HD**, evitando sumar un noveno storage buffer y garantizando 100 % de compatibilidad en D3D12/Vulkan/Intel UHD 620!).
   - **Decisión preferida**: alojar las texturas HD dentro de un espacio particionado de `decoded` (`binding(7)`, p. ej. elevando `kDecodedWords` dinámicamente solo cuando `PS2_HD_TEXTURES=1` o reservando una región alta de `decoded[]`), manteniendo **exactamente 8 storage buffers (`0..7`)** en `gs.wgsl`.
   - En `Setup` (actualmente `kSetupWords = 40`): revisar palabras libres o ampliar de forma alineada para pasar `hd_offset`, `hd_w`, `hd_h`. En `sample_tex()`, si `has(s, F_HD_TEX)`:
     - Normalizar `(u / f32(1u << s.tw), v / f32(1u << s.th))` respetando `clamp`/`region` (`minu..maxu`, `minv..maxv`).
     - Muestrear bilineal (o Catmull-Rom ligero) sobre `decoded[hd_offset + y * hd_w + x]` a resolución `hd_w × hd_h`.
4. **Resolución efectiva vs `PS2_SCALE`**:
   - Como `gs.wgsl` escribe al framebuffer escalado (`512·scale × 448·scale`):
     - `PS2_SCALE=3` (`1536×1344`) ya supera `1440×1080` → muestra toda la nitidez 1080p de las titlecards HD.
     - `PS2_SCALE=2` (`1024×896`) da 2× súper limpio.
     - `PS2_SCALE=1` (`512×448`) sigue funcionando con supersampling sin artefactos.
5. **Seguridad de licencias y flujo offline (`scripts/upscale-textures.py`)**:
   - Mismo contrato que `scripts/upscale-fmv.py`: estrictamente opt-in, nunca invocado por `prepare-game.{ps1,sh}`, rechaza escribir dentro del repositorio, escribe `hd-textures-manifest.json` para reanudación.
   - Entrada: carpeta de texturas volcadas (`PS2_DUMP_TEXTURES_DIR`) y/o extractor directo desde el disco si la fase de diagnóstico confirma formato simple en `INTER.BIN`/`EE*.BIN`.
   - Motor: `span-ncnn-vulkan` + `2x_AniSD_G6i1_SPAN_215K` (1 pase = 2×, 2 pases + `ffmpeg` lanczos = 4× / `1440×1080`) si está instalado, con fallback `ffmpeg` (`zscale`/`libplacebo`) si no hay `span-ncnn-vulkan`.
6. **Integración en el launcher (`launcher/src/`)**:
   - Nuevo campo `hd_textures: bool` (default `false`) en `VideoConfig` / `launcher.ini` (`hd_textures = 0|1`).
   - Cuando está activo, exporta `PS2_HD_TEXTURES=1` y `PS2_HD_TEXTURES_DIR=<data_dir>/hd-textures`.
   - Muestra cantidad de archivos `.png` detectados en `hd-textures` y botón **Open folder** / **Abrir carpeta** (creando la carpeta si no existe, igual que `hd-movies`).
   - Catálogo bilingüe EN + ES sincronizado (`i18n.rs`, `README.md`, `README.es.md`, `launcher/README.md`, `docs/STATUS.md`, `docs/es/STATUS.md`).
