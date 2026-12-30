# 13 — FMV 4:3, tarjetas de capítulo y texturas HD 2D

Fecha: 2026-12-30
Estado: medido (runtime `ps2-native-recomp`, PAL `SLES_537.68` y arranque `boot`).

Este documento fija las mediciones que justifican tres cambios:

1. El pillarbox 4:3 de FMV en 16:9 se decide por `ps2::disc::active_movie()` y por la
   ventana de gracia de frames, no por la cobertura 2D de la capa HUD.
2. Las tarjetas de capítulo (6, 7 y 5) son una capa 2D de miles de primitivas sobre una
   escena 3D: la regla «solo 2D sin 3D» no las detectaba y se añadió una regla propia.
3. Las texturas HD 2D se indexan por hash canónico de contenido y se alojan en la región
   extendida de `decoded`; el fondo de la tarjeta se sustituye y el texto animado queda
   intacto.

Todas las capturas y trazas se generaron con el runtime de `tools/ps2-native-recomp`
(`build/native-sword/ps2run.exe`) y el runner `scripts/run-scenario.py`.

## 1. Reproducción

### 1.1 Matriz 16:9 de FMV (`state-movie`, frame 8860)

```powershell
# 16:9 con HUD 4:3 (safe) y con --hud-wide, en los tres modos de FMV
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --load-state work/state-movie.state --frames 8861 --frame-at 8860 --window `
  --widescreen --env PS2_SCALE=1 --env PS2_FMV_MODE=none `
  --env PS2_PRESENT_DUMP=work/fmv-pillar/win169safe-none `
  --log work/fmv-pillar/win169safe-none.log --out work/fmv-pillar/win169safe-none.json
# repetir con --hud-wide y con PS2_FMV_MODE=realtime|hd
```

`PS2_PRESENT_DUMP` escribe el frame realmente presentado por `blit.wgsl` en la ruta de
ventana (`frame_NNNNN.ppm`, 1280×720 en 16:9, 960×720 en 4:3). La traza `PS2_TRACE_BLIT=1`
imprime las opciones efectivas (`[blit] f8860 opts ...`).

### 1.2 Ventana de actividad de `active_movie()` (`TITLE.PSS`, `EPI00.PSS`)

```powershell
# TITLE.PSS: arranque con los botones de work/audio-spu2/boot.json
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --frames 4500 --widescreen --env PS2_SCALE=1 `
  --env PS2_TRACE_MOVIE=1 --env PS2_TRACE_2D=1 `
  --log work/fmv-pillar/title-start.log --out work/fmv-pillar/title-start.json
# y sin los crosses 3000/3200/3400 para observar el bucle completo de TITLE.PSS
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --frames 9600 --widescreen --env PS2_SCALE=1 `
  --env PS2_TRACE_MOVIE=1 --env PS2_TRACE_2D=1 `
  --log work/fmv-pillar/title-full.log --out work/fmv-pillar/title-full.json

# EPI00.PSS: desde state-movie (guardado en el frame 8800, en mitad de EPI00)
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --load-state work/state-movie.state --frames 16000 --widescreen `
  --env PS2_SCALE=1 --env PS2_TRACE_MOVIE=1 --env PS2_TRACE_2D=1 `
  --log work/fmv-pillar/movie-trace.log --out work/fmv-pillar/movie-trace.json
```

Resultados (`[movie] fN open/read` y `[gs-2d] fN cover/3d/bars/full`):

| Hecho medido | Valor |
|---|---|
| `TITLE.PSS` apertura | frame **1831** (`scr 0.0`) |
| `TITLE.PSS` bucle | `scr` llega a 121.6 s hacia el frame **~7880** y vuelve a `0.0` sin cerrar el archivo (`open_seq` no cambia) |
| Cobertura 2D al inicio de `TITLE.PSS` | `full 1` desde el frame **1828** (3 frames antes de la primera lectura) |
| `EPI00.PSS` última lectura | frame **12225** (`scr 72.338` = fin del archivo) |
| `EPI00.PSS` último draw de la malla del vídeo | frame **12230** (5 frames después de la última lectura) |
| `EPI00.PSS` cobertura 2D posterior | `full 1` continúa (tarjeta/fondo 2D de cierre) |

Conclusión: la ventana de gracia de 90 frames usada por `is_movie_live()` cubre con
holgura los 5 frames de cola medidos al final de `EPI00.PSS` y los 3 frames de arranque
de `TITLE.PSS` (que además ya tienen `full 2D` para el pillarbox).

### 1.3 Caja vertical de un FMV 512×320 (`M02_E1.PSS`)

Para medir el layout real se reprodujo `M02_E1.PSS` por el reproductor de `TITLE.PSS`
(que busca `MOVIE/03/TITLE.PSS`) con el alias de diagnóstico `PS2_MOVIE_ALIAS`, y se
volcó la VRAM con `PS2_GS=cpu` + `PS2_DUMP_TEXAT=32` (la textura del vídeo se dibuja con
112 triángulos de 64×64 sobre una textura CT32 512×512):

```powershell
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --frames 1901 --frames-dir work/fmv-pillar/m02-box `
  --env PS2_SCALE=1 --env PS2_GS=cpu `
  --env PS2_MOVIE_ALIAS=MOVIE/03/TITLE.PSS=MOVIE/00/M02_E1.PSS `
  --env PS2_TRACE_DRAWS=1900 --env PS2_TRACE_VERTS=0,1000 `
  --env PS2_DUMP_TEXAT=32,work/fmv-pillar/m02-box/tex `
  --log work/fmv-pillar/m02-box.log --out work/fmv-pillar/m02-box.json
```

Mediciones:

- La textura volcada es 512×512; las filas **0–63** son negras y el contenido ocupa las
  filas **64–447** (384 filas). Las filas 448–511 contienen un resto/eco del buffer y
  **no se muestrean** (el mesh usa `t ∈ [0, 0.875]`, 448 filas).
- El contenido de 320 líneas del `.PSS` aparece escalado a **384 líneas** (512×384 = 4:3)
  y colocado en la caja `y ∈ [64, 448)` del frame lógico de 448 líneas: barra superior
  de 64 líneas, sin barra inferior.
- Correlación con un frame de referencia de `M02_E1.PSS` (FFmpeg): la mejor coincidencia
  es la altura 384 (RMSE 42,0) frente a 320 (RMSE 53,0) o 448 (RMSE 50,3).

Por tanto, `hd_reserved` codifica para un vídeo más corto que 448 líneas la banda
`y0 = 64/448 = 0.142857`, `y1 = 1.0` (no el 64/64 centrado que asumía el diseño inicial).
El `.mp4` HD 1024×640 se estira a esa misma caja, igual que el juego estira el 512×320.

### 1.4 Tarjetas de capítulo (6, 7 y 5)

```powershell
# Capítulo 6 (cap 6 / El nuevo OZ) en 16:9 safe y wide; el frame 12100 es la tarjeta
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --load-state work/state-stages.state --frames 12250 --window --widescreen `
  --press 7500:down:8 --press 7600:down:8 --press 7700:down:8 --press 7800:down:8 `
  --press 7900:down:8 --press 8100:cross:8 --press 8400:cross:8 --press 9200:cross:8 `
  --press 10000:cross:8 --press 10800:cross:8 --press 11100:cross:8 `
  --env PS2_SCALE=1 --env PS2_TRACE_2D=1 --env PS2_TRACE_DRAWS=12100,1 `
  --env PS2_PRESENT_DUMP=work/fmv-pillar/ch6-safe `
  --log work/fmv-pillar/ch6-safe.log --out work/fmv-pillar/ch6-safe.json
```

Repetido con `--hud-wide` y para los capítulos 7 (frame 12200) y 5 (frame 12000).
La traza `PS2_TRACE_DRAWS` de los frames de tarjeta muestra:

| Capítulo | `g_2d_cover_cells` | `g_3d_in_frame` | `g_2d_layer_prims` | Fondo 512×512 | Texto 256×128 |
|---|---:|---:|---:|---|---|
| 6 (`12100`) | 206 | 1 | 3158 | `tbp 3420`, `psm 13` (PSMT8), 2178 triángulos, `cbp 397C` | `tbp 3980`, `psm 14` (PSMT4), 578 triángulos |
| 7 (`12200`) | 198–206 | 1 | 2530–3788 | `tbp 37C0`, `psm 13` (PSMT8), 2178 triángulos | `tbp 3D20`, `psm 14` (PSMT4), 1088 triángulos |
| 5 (`12000`) | 196 / 224 (`--hud-wide`) | 1 | 3220–3262 | `tbp 2DC0`, `psm 13` (PSMT8), 2178 triángulos | `tbp 3320`, `psm 14` (PSMT4), 650 triángulos |

El fondo de la tarjeta es **una textura PSMT8 512×512 con malla de 2178 triángulos 2D**
(`q=2`), y las letras animadas del título son **otra textura 256×128 PSMT4** dibujada
encima. La escena 3D de la misión (miles de primitivas con `q` variable) sigue
renderizándose detrás, por eso `g_3d_in_frame=1` y la regla antigua
`cover >= 140 && !3d` no activaba el pillarbox.

Mediciones comparativas de `g_2d_layer_prims`:

| Pantalla | `g_3d_in_frame` | `g_2d_layer_prims` |
|---|---:|---:|
| Menús / selección puramente 2D | 0 | 3911–4817 |
| Tarjetas de capítulo (6/7/5) | 1 | 2530–3788 |
| HUD de combate (`state-play`, frame 19901) | 1 | 790–834 |
| Diálogo (`state-modes`, frame 10001) | 1 | 843–1040 |

Se añadió `frame_titlecard = cover >= 140 && 3d && prims2d >= 1200`. En 16:9 safe fuerza
barras (`bit 8`) y en `--hud-wide` añade el remapeo GS (`bit 64`) + barras; combate y
diálogo quedan por debajo del umbral y no cambian. Verificado con capturas presentadas:

- `ch7-safe/frame_12200.ppm` y `ch7-wide/frame_12200.ppm`: `content x=[160,1119]`,
  `left_bar=160`, `right_bar=160` en ambos modos (4:3 centrado, 960×720).
- `ch6-safe-12100` / `ch6-wide-12100`: ídem.

## 2. Matriz de presentación 16:9 (frame 8860, `PS2_SCALE=1`, ventana 1280×720)

| Modo FMV | HUD | `blit.options` | Barras laterales | Caja de contenido |
|---|---|---:|---|---|
| `none` | 4:3 safe | `0x00D` | 160 px | 960×720 |
| `none` | `--hud-wide` | `0x04D` | 160 px | 960×720 |
| `realtime` | 4:3 safe | `0x11D` | 160 px | 960×720 |
| `realtime` | `--hud-wide` | `0x15D` | 160 px | 960×720 |
| `hd` | 4:3 safe | `0x13D` | 160 px | 960×720 |
| `hd` | `--hud-wide` | `0x17D` | 160 px | 960×720 |

Bits nuevos: `bit 5 = 32` (`kOptHdPillarbox`), `bit 6 = 64` (`kOptGsPillarbox`); `bit 3 = 8`
es la máscara de barras y `bit 8..11` la escala.

Comprobaciones de métricas:

- Recorte 960×720 de `win169wide-none` frente a la captura 4:3 `win43`: 6530 de 691200
  píxeles difieren, máximo 8/255 (rejilla de muestreo del look CAS); sin estirar ni
  recortar el contenido.
- `win169safe-hd` frente a `win169wide-hd` (recortes 960×720): 36 píxeles difieren,
  máximo 115/255 (solo bordes de reescalado); misma caja y misma composición.
- En 4:3 (`--widescreen` off) las capturas headless de `state-movie` frame 8860 son
  **byte-idénticas** antes y después del cambio (`cmp` sin diferencias, SHA-256 igual).
- `win169safe-hd`/`win169wide-hd`: el vídeo HD ocupa la caja 4:3 completa sin recorte
  lateral ni estiramiento.

## 3. Texturas HD 2D (`PS2_HD_TEXTURES=1`)

### 3.1 Volcado e índice

```powershell
# Volcar las texturas 2D candidatas (asset 2D >= 64×64, sin leer framebuffer)
python scripts/run-scenario.py --game sword --memcard work/memcard-100.ps2 `
  --load-state work/state-stages.state --frames 12100 --window --widescreen `
  --press 7500:down:8 --press 7600:down:8 --press 7700:down:8 --press 7800:down:8 `
  --press 7900:down:8 --press 8100:cross:8 --press 8400:cross:8 --press 9200:cross:8 `
  --press 10000:cross:8 --press 10800:cross:8 --press 11100:cross:8 `
  --env PS2_SCALE=1 --env PS2_DUMP_TEXTURES_DIR=work/fmv-pillar/dumps2 `
  --log work/fmv-pillar/dumps2.log --out work/fmv-pillar/dumps2.json
```

El volcado produce `<hash16>_<w>x<h>.png` con el RGBA canónico (PNG sin pérdida, filtro 0,
bloques deflate almacenados). El índice del runtime indexa `PS2_HD_TEXTURES_DIR` por los
primeros 16 caracteres hex del nombre.

Fondo real de la tarjeta 6: `cf21b416cb699b86_512x512.png` (PSMT8 512×512, paleta CLUT
397C; la textura contiene la ilustración limpia sin el texto animado). El texto animado
es `bf096f9fdca930c3_256x128.png` y no se sustituye.

### 3.2 Generación HD con `scripts/upscale-textures.py`

```powershell
python scripts/upscale-textures.py --input work/fmv-pillar/dumps2 `
  --only cf21b416cb699b86 --factor 4 `
  --span-dir work/fmv-v2-test/span/span-ncnn-vulkan-20240831-055257-windows `
  --ffmpeg-dir "C:\Users\tendo\OneDrive\Agent Minami ESP\tools\ffmpeg-2026-09-24-git-5253641e62-full_build\bin" `
  --out "$env:LOCALAPPDATA\OverEtheria\hd-textures"
```

- Motor primario: `span-ncnn-vulkan` con el modelo `2x_AniSD_G6i1_SPAN_215K`
  (1 pase 2× o 2 pases 4×); después `ffmpeg` reduce a 1440×1080 como máximo
  (`flags=lanczos+accurate_rnd`). Fallback: `ffmpeg` directo con el mismo escalado.
- Reanudable por `hd-textures-manifest.json`; rechaza salidas dentro del repositorio;
  `--dry-run` no ejecuta herramientas.
- Pruebas: `tests/python/test_upscale_textures.py` (11 tests).

### 3.3 Integración en el runtime

- `gs.wgsl`: `Setup` crece a 43 palabras (`hd_off`, `hd_w`, `hd_h`), flag
  `F_HD_TEX = 1u << 18`, muestreo bilineal normalizado `sample_hd()` con el mismo
  `wrap_coord` (repeat/clamp/región) que la textura PS2.
- `gpu.cpp`: región HD de 64 MiB al final de `decoded` (solo si hay PNGs), mirror CPU de
  VRAM para decodificar la textura canónica y paletas CLUT, `g_page_gen[512]` con
  invalidación por hash de página (una subida idéntica no re-hashea), LRU con evicción
  y escritura `wgpuQueueWriteBuffer`.
- `gs.cpp`: los draws candidatos son capas 2D con textura, sin leer framebuffer ni
  targets de render (`reads_framebuffer`/`samples_frame_target`); `hd_tex` activa
  `note_frame_target()` también sin `PS2_UPSCALE2D`.

Verificación con `state-ch6-card.state` (guardado en el frame 12050) y
`cf21b416cb699b86` en 1080×1080, frame 12060, ventana 1280×720:

| Escala interna | HD off vs HD on SSIM | RMSE | Píxeles distintos | Δ máx | Filas afectadas |
|---|---:|---:|---:|---:|---|
| 1× | 0.99987 | 2.25 | 256 323 / 921 600 | 116 | 720 / 720 |
| 2× | 0.99982 | 1.51 | 249 829 / 921 600 | 116 | 720 / 720 |
| 3× | 0.99982 | 1.43 | 248 223 / 921 600 | 116 | 720 / 720 |

Capítulo 7 (`state-ch7-card.state` en el frame 12150, fondo `427e4aa5a98b1a04`, frame
12180):

| Escala interna | HD off vs HD on SSIM | RMSE | Δ máx |
|---|---:|---:|---:|
| 1× | 0.99971 | 1.52 | — |
| 2× | 0.99986 | 1.08 | — |
| 3× | 0.99986 | 1.08 | — |

El fondo de la tarjeta sale de la textura HD 1080p en las tres escalas; las letras
animadas (textura `bf096f…` en capítulo 6, `cfa8d5…` en capítulo 7, no incluidas en el
pack) siguen dibujándose desde la capa PS2 sin cambios (`[hd-tex] loaded` solo registra
los descriptores de fondo `cf21…`/`427e…`).

Paridad con el feature apagado: una captura 16:9 de `state-movie` frame 8860 con
`PS2_HD_TEXTURES=0` tiene el mismo SHA-256 que la captura previa a la integración HD
(`82494A26…6B0A`); en 4:3 las capturas headless son byte-idénticas. Con
`PS2_HD_TEXTURES=0` no se ejecuta mirror, hashing ni candidato 2D (coste cero).

## 4. Pruebas ejecutadas

- `ps2hdtextest` (C++): hash canónico, PNG ida/vuelta, PNG comprimido con Huffman
  dinámico, CRC corrupto, índice de carpeta y política LRU — todas PASS.
- `tests/python/test_upscale_textures.py`: 11 PASS.
- `launcher`: `config_test` 53 PASS, `i18n_test` 148 claves, `ctest` 3/3.
- `scripts/check-docs.mjs`: enlaces y paridad de encabezados EN/ES.
