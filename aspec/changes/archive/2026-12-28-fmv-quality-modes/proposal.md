# Proposal: Modos seleccionables de calidad de FMV y capa 2D (`none` / `B` en tiempo real / `A` pack HD opcional)

## Problem

Al usar `PS2_SCALE=6` junto con `PS2_UPSCALE2D=1` («Upscale FMV y HUD»), **los diálogos,
titlecards y FMVs se vuelven notablemente más lentos**, y aun así la calidad visual de los
FMVs sigue siendo limitada:

1. **Coste desproporcionado en `raster()` a `4×–6×`**:
   - A `6×`, la VRAM del GS escala **`36×`** (`4 MiB → 144 MiB`, `3072×2682 = 8,24 MP/frame`).
     En la Intel UHD 620 de referencia, ya `6×` **sin** `PS2_UPSCALE2D` rendía **`3,06 fps`**
     (`docs/analysis/07-runtime-nativo.md:519`).
   - `PS2_UPSCALE2D=1` ejecuta Catmull-Rom 4×4 (16 lecturas/píxel) **dentro de `raster()`**
     para cada primitiva 2D — incluso en diálogos estáticos, titlecards y FMVs.
2. **Limitación estructural de los FMVs originales (`work/game/disc/MOVIE/`)**:
   - Hay **61 archivos `.PSS`** (**`3,01 GB`** en total, de `4,14 MB` a `140,08 MB`, en
     `MOVIE/00`–`03`).
   - Headers MPEG-2 medidos: `TITLE.PSS` **`512×448` @ 29,97 fps**, `M02_E1.PSS`
     **`512×320` @ 29,97 fps**, `STAFF03.PSS` **`512×448` @ 29,97 fps**.
   - Catmull-Rom 4×4 sólo interpola píxeles vecinos de un MPEG-2 muy comprimido: **no
     elimina el *blocking*, ringing ni banding**, ni recupera detalle perdido.
3. **Imposibilidad de reemplazar `.PSS` por `.PSS` HD**:
   - La IPU emulada (`runtime/src/ipu/ipu.cpp`), los `32 MB` de RAM EE y los `4 MB` de VRAM
     base del GS están cableados a resolución PS2. No cabe un frame 1080p/4K dentro del
     pipeline nativo del juego.

## Proposed change

Dar al usuario una **elección explícita de 3 modos** en el launcher (y por CLI/variables de
entorno), sin imponer coste de tiempo ni espacio a quien no lo quiera:

| Modo | Valor (`fmv_mode` / `PS2_FMV_MODE`) | Qué hace | Coste en `prepare` / disco | Coste en runtime |
|---|---|---|---|---|
| **Original (default)** | `none` | Comportamiento actual exacto (sin deblock ni reemplazo HD; `PS2_UPSCALE2D` sigue siendo opt-in). | **0 s / 0 GB** | Línea base |
| **Mejorado en tiempo real (B)** | `realtime` | *Deblock* MPEG-2 ligero en `runtime/src/ipu/ipu.cpp` usando `quantizer_scale` por macrobloque + escalador moderno en el *present pass* `runtime/src/gs/gpu/blit.wgsl` (**FSR1 EASU+RCAS** o preset **Anime4K-Fast**), **1 vez por frame a resolución de ventana**. Desacopla `PS2_UPSCALE2D` en `raster()` a `PS2_SCALE >= 4` para evitar el desplome en diálogos/titlecards. | **0 s / 0 GB** | ~0,5 ms CPU (`ipu`) + ~0,5–1,5 ms GPU (`blit.wgsl` a 1080p) |
| **Pack HD externo (A, opt-in)** | `hd` | Script/acción separada (fuera del `prepare` obligatorio) que genera vídeos HD (MP4/WebM/MKV) a partir de los `.PSS` del usuario usando `ffmpeg` + escalador opcional (Real-ESRGAN / Anime4K). En ejecución, el host detecta `MOVIE/xx/*.PSS` en `disc.cpp`, decodifica el vídeo HD (HW si hay) y lo compone directo en el *present pass* **debajo de los subtítulos/HUD del GS**. Fallback automático a `realtime` (o `none`) si falta un archivo HD. | Opcional: **1–5 GB**; horas en GPU dedicada (días en iGPU) | Mínimo (decodificador HW; **0 coste en `raster()`**) |

### Principios de diseño
- **Cero contenido del juego en el repo**: el pack HD vive siempre en la carpeta de datos del usuario (`work/hd-movies/` o `XDG_DATA_HOME/OverEtheria/hd-movies/`).
- **Default conservador**: `fmv_mode = none` mantiene salida byte-idéntica a `v1.0.1`.
- **Nunca bloquear `prepare`**: generar el pack HD (opción A) es una acción explícita e independiente con aviso claro de tiempo estimado, espacio requerido y GPU detectada.
- **Compatibilidad de subtítulos y controles**: en modo `hd`, los subtítulos/overlays 2D que *Sword of Etheria* dibuja sobre el FMV se siguen componiendo encima del frame HD, y pausa/skip/volumen siguen obedeciendo al estado del juego.
- **Desacoplar `6×`**: cuando el usuario elige `PS2_SCALE >= 4` con modo `realtime`, los diálogos, titlecards y FMVs no ejecutan el costoso `sample_upscale` 4×4 dentro de `raster()` (lo resuelve `blit.wgsl` a resolución de pantalla).

## Out of scope
- Empaquetar o distribuir vídeos HD pre-generados en releases o en git.
- Re-encodear `.PSS` a alta resolución para la IPU emulada (no soportado por la arquitectura PS2).
- Activar Real-ESRGAN/IA de forma automática durante `prepare-game.{ps1,sh}`.

## Risks & open questions
1. **Sincronización y subtítulos en modo A (`hd`)**: *Sword of Etheria* puede dibujar subtítulos, fades o transiciones sobre la malla de FMV. Hay que medir si conviene separar la capa de subtítulos en el GS o aplicar una máscara de transparencia/key sobre el frame del GS cuando el vídeo HD está activo.
2. **Disponibilidad de decodificador de vídeo en runtime**: usar `ffmpeg`/libav opcional en tiempo de ejecución vs helper/pipe externo (manteniendo el build base y los binarios ligeros si el usuario no usa modo `hd`).
3. **Interacción `PS2_FMV_MODE=realtime` vs `PS2_LOOK` / `PS2_UPSCALE2D`**: definir precedencia clara y sin ambigüedad (p. ej. `PS2_FMV_MODE=realtime` aplica deblock en `ipu` y fuerza el preset de `blit.wgsl` sólo al presentar frames de FMV o cuando el usuario activa el filtro, preservando `none` = byte-idéntico).
