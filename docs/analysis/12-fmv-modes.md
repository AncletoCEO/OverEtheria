# 12 — Modos seleccionables de calidad de FMV (`none` / `realtime` / `hd`)

> Fecha: 2026-12-28
> Entorno: Intel Core i5-8350U (4C/8T), Intel UHD Graphics 620, 15,8 GiB RAM, Windows 11, D3D12 (DXC).
> Artefactos locales (no versionados): `work/perf/fmv-base-*`, `work/perf/fmv-rt-*`, `work/perf/fmv-none-s3-u0`, `work/fmv-verify/deblock-vs-none-s3.json`.

## 1. Diagnóstico del cuello de botella y mapa de FMV

- **Inventario del disco (`work/game/disc/MOVIE/00..03`)**: **61 archivos `.PSS`**, **`3.010,0 MiB`** en total.
  - Ejemplos medidos desde cabeceras MPEG-2 (`00 00 01 B3`): `TITLE.PSS` `512×448 @ 29,97 fps`, `M02_E1.PSS` `512×320 @ 29,97 fps`, `STAFF03.PSS` `512×448 @ 29,97 fps`.
- **Por qué no es viable reemplazar `.PSS` por `.PSS` en HD dentro del juego**: `ipu.cpp`, los 32 MiB de RAM del EE y los 4 MiB de VRAM base del GS están cableados a resolución PS2.
- **Hallazgo clave en `runtime/src/ipu/ipu.cpp`**: el juego decodifica los cuadros P/B mediante `kBdec` (cmd `2`) hacia RAM del EE y envía macrobloques `raw[384]` ya reconstruidos (`16×16 Y + 8×8 Cb + 8×8 Cr`) a **`kCsc` (cmd `4`)**. En `kCsc` no se dispone de `quantizer_scale` por macrobloque (solo el `g_qsc` de slice), por lo que el *deblocking* debe ser conservador (umbral de luma + vecindad plana).
  - Conteo IPU medido en `state-movie` (`work/perf/fmv-base-s3-u1/movie-r1.log`): `0:240 2:74482 3:346988 4:64443 7:120`.
- **Por qué `6×` + `PS2_UPSCALE2D=1` hunde diálogos, titlecards y FMV**: a `6×`, la VRAM del GS escala 36× (`4 → 144 MiB`), y `PS2_UPSCALE2D=1` ejecuta un filtro Catmull-Rom 4×4 (16 lecturas) dentro de `raster()` por cada píxel de la capa 2D.

## 2. Precedencia de modos (`PS2_FMV_MODE` / `fmv_mode`)

| Modo | Comportamiento |
|---|---|
| `none` (default) | Idéntico a `v1.0.1` (`blit.options` bit 4 = 0, `PS2_IPU_DEBLOCK` apagado, `PS2_UPSCALE2D` sin desacoplar). |
| `realtime` (Opción B) | *Deblocking* ligero en `ipu.cpp` (borde interno 8×8 de Y en `kCsc`, apagable con `PS2_IPU_DEBLOCK=0`) + shader `fmv_realtime_scene` en `blit.wgsl` (12 lecturas EASU anisotrópico + RCAS acotado + *deblock* selectivo en rejilla 8×8 lógica vía `(blit.options >> 8) & 0xF`), ejecutado **una sola vez por cuadro** a resolución de ventana. **Desacopla `PS2_UPSCALE2D`** de `raster()` cuando `PS2_SCALE >= 4`. |
| `hd` (Opción A, opt-in) | Usa el pipeline independiente `scripts/upscale-fmv.py` (nunca ejecutado por `prepare-game.{ps1,sh}`). En el runtime, `disc.cpp` detecta aperturas de `MOVIE/xx/*.PSS` y busca el vídeo HD en `PS2_HD_MOVIES_DIR` (o `<LOCALAPPDATA>/OverEtheria/hd-movies`). Si falta el archivo o el puente decodificador externo aún no está habilitado, cae automáticamente a `realtime` sin bloquear ni fallar. |

## 3. Resultados medidos — Opción B (`realtime`)

### 3.1 Rendimiento (`scripts/perf-bench.py`, `PS2_EE_LIVE=0`, `--no-limit`, 1 rep)

| Escena | Escala | `PS2_UPSCALE2D` | `none` FPS (`p50`/`p95` ms) | `realtime` FPS (`p50`/`p95` ms) | Delta FPS | Delta `p95` |
|---|---:|---:|---:|---:|---:|---:|
| `movie` | `6×` | `1` | `5.63` (`177.53` / `191.81`) | **`8.48`** (`115.46` / `134.11`) | **`+50.6%`** | **`-30.1%`** |
| `menu` | `6×` | `1` | `10.45` (`94.98` / `100.56`) | **`12.74`** (`77.63` / `86.17`) | **`+21.9%`** | **`-14.3%`** |
| `chapter1` | `3×` | `1` | `11.71` (`45.47` / `168.08`) | **`12.02`** (`51.74` / `157.92`) | `+2.6%` | `-6.0%` |
| `movie` | `3×` | `1` | `18.85` (`52.64` / `58.14`) | `18.77` (`52.62` / `59.14`) | `-0.4%` | `+1.7%` |
| `movie` | `3×` | `0` | `26.02` (`39.19` / `49.83`) | **`26.49`** (`39.54` / `45.48`) | **`+1.8%`** | **`-8.7%`** |

- A `6×` con `PS2_UPSCALE2D=1` activo, el desacople de `raster()` + `blit.wgsl` acelera los FMV **`+50,6%`** y los menús **`+21,9%`**.
- A `3×` sin `PS2_UPSCALE2D` (`u0`), `realtime` es **+1,8% más rápido** que `none` (`p95 -8,7%`) y **+40,5% más rápido** que `3× u1` (`18,85 → 26,49 fps`). El desacople se mantiene en `PS2_SCALE >= 4` según el contrato del proposal; a `2×/3×`, desactivar `Upscale FMV & HUD` y usar `realtime` maximiza FPS en GPU integrada.

### 3.2 Calidad y reducción de *blocking* (`scripts/upscale-metrics.py`)

Captura determinista `state-movie` `frame_08820.ppm` (`1536×1341`, `PS2_SCALE=3`, `PS2_UPSCALE2D=1`):

| Modo | SHA-256 (12) | `edge_energy` | `laplacian_energy` | `blockiness` (8×8) | SSIM vs `none` | RMSE |
|---|---|---:|---:|---:|---:|---:|
| `none` | `f5279ca96c38` | `1.129` | `1.095` | `1.358` | `1.00000` | `0.000` |
| `realtime` (`ipu.cpp` deblock) | `ae7c1e342a86` | `1.106` | `1.087` | **`0.978`** | `0.99999` | `0.295` |

- El *blocking* en frontera 8×8 baja **`-28,0%`** (`1.358 → 0.978`, prácticamente el valor neutro `1.0`), conservando `SSIM = 0.99999` y variando la energía laplaciana solo `-0,7%`.
- Compilación de shaders DXC limpia (9 shaders, sin errores WGSL ni de validación en `work/perf/fmv-rt-s*/`).

## 4. Opción A (`hd`) — Piloto real con `ffmpeg`, puente en vivo y resultados

### 4.1 Pipeline `scripts/upscale-fmv.py` (con `ffmpeg` 2026-09-24 full build)

```text
[upscale-fmv] Found 61 .PSS file(s), 3010.0 MiB total (scale 2x, est. output ~3010.0 MiB, est. time ~16.7 min via ffmpeg).
```

- **`MOVIE/03/TITLE.PSS` → `TITLE.mp4`** (`--scale 2 --encoder ffmpeg --preset veryfast --crf 18 --ffmpeg-dir <bin>`):
  - Origen: `512×448 @ 30000/1001 fps`, `121.588133 s`, `57.737.220 B` (`55,1 MiB`).
  - Salida: `1024×896 @ 30000/1001 fps`, **`121.588133 s`** (`3.644` cuadros exactos), `74.285.598 B` (`70,8 MiB`, `4,88 Mbps`, H.264 `yuv420p`).
  - Tiempo de codificación en i5-8350U (CPU): **`44,93 s`** (~`2,7×` tiempo real).
- **`MOVIE/03/EPI00.PSS` → `EPI00.mp4`** (el vídeo real de `state-movie.state`):
  - Origen: `34,8 MiB` → codificado en **`25 s`** (`1024×896 @ 30 fps`).
- **Comparativa de calidad en `TITLE.PSS` (`t=24 s`, `1024×896`, `scripts/upscale-metrics.py`)**:

| Fuente | `edge_energy` | `laplacian_energy` | `blockiness` (8×8) |
|---|---:|---:|---:|
| `TITLE.PSS` 2× nearest | `1.625` | `3.131` (escalones) | `1.618` |
| `TITLE.PSS` 2× bilinear | `1.518` | `1.543` | `1.383` |
| **`TITLE.mp4` (`hd_2x`, deblock + Lanczos + unsharp)** | **`1.654`** (`+9.0%` vs bil.) | **`1.880`** (`+21.8%` vs bil.) | **`1.020`** (`-37.0%` vs nn, `-26.2%` vs bil.) |

### 4.2 Puente en el host (`disc.cpp` + `hd_fmv.hpp` + `blit.wgsl`)

- `disc.cpp`: indexa rangos de sectores `MOVIE/xx/*.PSS` tanto en ISO (`g_index`) como en carpeta (`open_folder`), lee el timestamp exacto **SCR** de las cabeceras MPEG-2 PS (`00 00 01 BA`) en cada lectura y expone `ps2::disc::active_movie()`.
- `hd_fmv.hpp`: lanza `ffmpeg` por pipe binario (`PS2_FFMPEG` o `PATH`) con `-ss <scr>` en un hilo lector con doble buffer sincronizado a `ps2::frame_count()`.
  - Fix Win32 crítico encontrado en el piloto: restringir los handles heredados con **`PROC_THREAD_ATTRIBUTE_HANDLE_LIST`** (solo `write_pipe` + `NUL` stderr) y adjuntar un Job Object `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` evita que `ffmpeg` retenga el pipe del logger en `on_exit()` o quede huérfano tras `std::_Exit()`. Verificado `orphan ffmpeg count=0`.
- `blit.wgsl`: binding `2` (`hd_pixels`) y uniforme ampliado a 48 bytes (`hd_width`, `hd_height`, `hd_active`). Preserva franjas negras (`luma < 0.012`) y subtítulos/overlays de alto contraste en la banda inferior (`y > 0.72`).

### 4.3 Rendimiento real en `state-movie` (`EPI00.PSS` → `EPI00.mp4` automático desde ISO)

| Modo (`PS2_FMV_MODE`) | Escala | `PS2_UPSCALE2D` | FPS | `p50` ms | `p95` ms | CPU ms/f | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| `none` | `3×` | `1` | `18.85` | `52.64` | `58.14` | `17.72` | `0` |
| `realtime` | `3×` | `1` | `18.77` | `52.62` | `59.14` | `19.44` | `0` |
| **`hd` (`EPI00.mp4` en vivo)** | **`3×`** | **`1`** | **`19.84`** (`+5.3%`) | **`49.66`** | **`55.42`** | `20.18` | `0` |
| `none` | `6×` | `1` | `5.63` | `177.53` | `191.81` | `27.29` | `0` |
| **`realtime`** | **`6×`** | **`1`** | **`8.48`** (`+50.6%`) | **`115.46`** | **`134.11`** | `47.77` | `0` |
| **`hd` (`EPI00.mp4` en vivo)** | **`6×`** | **`1`** | **`8.21`** (`+45.8%`) | **`117.54`** | **`147.50`** | `53.75` | `0` |
| `none` | `3×` | `0` | `26.02` | `39.19` | `49.83` | `33.94` | `0` |
| **`realtime`** | **`3×`** | **`0`** | **`26.49`** (`+1.8%`) | **`39.54`** | **`45.48`** | `17.64` | `0` |
| **`hd` (`EPI00.mp4` en vivo)** | **`3×`** | **`0`** | **`25.49`** (`-2.0%`) | **`37.73`** | **`63.41`** | `38.05` | `0` |

- Fallback verificado cuando el directorio HD está vacío (`TEST 2`): salida limpia `exit=0` en `4,6 s` usando `realtime`.
- Límite pendiente opcional: probar escenas con subtítulos quemados en GS / fades reales y opcionalmente añadir soporte `realesrgan-ncnn-vulkan` en una máquina con GPU dedicada.

## 5. Experimentos adicionales: `h264_qsv`, filtro `anime` y desacople en `2×–3×`

### 5.1 Encoders y filtros en `EPI00.PSS` (`34,8 MiB`, `1024×896`)

| Preset | Tiempo | Salida | `blockiness` (8×8) | `laplacian_energy` | SSIM vs `x264` | RMSE |
|---|---:|---:|---:|---:|---:|---:|
| `orig_bilin` (PS2 2×) | — | `34.8 MiB` (PSS) | `1.213` | `1.444` | — | — |
| `libx264 veryfast crf=18` (`fast`) | `30.16 s` | `35.6 MiB` | `0.711` | `1.873` | `1.00000` | `0.000` |
| **`h264_qsv global_quality=20`** (`--hw auto`) | **`18.43 s` (`1.64×`)** | **`14.4 MiB` (`2.48×` menor)** | `0.774` | `1.744` (`+20.8%` vs bil.) | **`0.99987`** | `1.122` |
| `libx264` `deblock=strong+hqdn3d+cas` (`anime`) | `37.76 s` | `35.6 MiB` | **`0.691`** | **`1.875`** | `0.99991` | `0.958` |

- `scripts/upscale-fmv.py` añade `--hw auto|qsv|cpu` (default `auto`, sondea `h264_qsv` antes de elegirlo) y `--filter fast|anime`. Probado extremo a extremo en `MOVIE/00/M04_E1.PSS` (`hw=qsv, filter=anime`, `exit=0`).
- Pack estimado de 61 vídeos con `h264_qsv`: **`~1,2 GiB`** y **`~24 min`** en lugar de `~3,0 GiB` / `~40 min` en CPU.

### 5.2 Desacople de `PS2_UPSCALE2D` extendido a `PS2_SCALE >= 2` (en `realtime`/`hd`)

Con `PS2_UPSCALE2D=1` + `PS2_FMV_MODE=realtime` a `PS2_SCALE=3` (`work/perf/fmv-decoupled-s3-u1`):

| Escena | `3×` acoplado (`u1`) | `3×` desacoplado (`realtime`) | Delta FPS | Delta `p95` | Hitches |
|---|---:|---:|---:|---:|---:|
| `movie` | `18.77 fps` (`p50 52.62` / `p95 59.14`) | **`25.21 fps`** (`p50 41.20` / `p95 52.01`) | **`+34.3%`** | **`-12.1%`** | `209 → 158` |
| `menu` | `32.74 fps` (`p50 29.98` / `p95 40.37`) | **`40.46 fps`** (`p50 24.54` / `p95 27.54`) | **`+23.6%`** | **`-31.8%`** | **`22 → 0`** |

- `PS2_FMV_MODE=none` mantiene `PS2_UPSCALE2D` intacto.

### 5.3 Actualizaciones de `v1.0.3` y `v1.0.4`

- **Nitidez en `hd_scene()` (`blit.wgsl`)**: añadido RCAS 4-tap con clamp local (`0.42`, sin halos) para evitar suavizado al escalar `1024×896` a `1080p`/`1440p`. En `state-movie` (`3× u1`, `EPI00.mp4`, `work/perf/fmv-hd-rcas-s3`): 9 shaders DXC sin errores, **`26.18 fps`** (`p50 37.30 ms`, `p95 55.74 ms`, `hitches 129`, `exit=0`).
- **Valores por defecto de `scripts/upscale-fmv.py`**: `--filter anime` (`cas=0.50`), `--crf 16` (`h264_qsv` usa `global_quality=max(16, crf)`), `--model realesr-animevideov3` (soporte nativo `2×`/`3×`/`4×`; si se pasa `--model realesrgan-x4plus-anime`, corre a `4×` y reescala con Lanczos), temporales en disco real junto al archivo de salida (evita llenar `/tmp` `tmpfs` en Arch/EndeavourOS) y framerate exacto `30000/1001` / `24000/1001`.
- **Launcher (`c5bbd85`, `91db737`)**: botón **Generar pack HD** / **Cancelar** (siempre usa **`--scale 2`**, independiente de la resolución interna 3D `1×–6×`), detección en vivo de `ffmpeg` y `realesrgan-ncnn-vulkan`, toggle persistido **`fmv_hd_ai`** (apagado por defecto: siempre `ffmpeg` salvo que el usuario active IA), creación de `hd-movies` antes de abrirla, wrap de todos los hints y scroll vertical en la pestaña Video.

## 6. Comandos de reproducción

```powershell
# Benchmarks comparativos (6x y 3x)
python scripts/perf-bench.py --scene movie --scene chapter1 --scale 3 --upscale2d --no-limit --env PS2_EE_LIVE=0 --env PS2_FMV_MODE=realtime --out work/perf/fmv-rt-s3-u1
python scripts/perf-bench.py --scene movie --scale 6 --upscale2d --no-limit --env PS2_EE_LIVE=0 --env PS2_FMV_MODE=realtime --out work/perf/fmv-rt-s6-u1
python scripts/perf-bench.py --scene menu --scale 6 --upscale2d --no-limit --env PS2_EE_LIVE=0 --env PS2_FMV_MODE=realtime --out work/perf/fmv-rt-menu-s6-u1
python scripts/perf-bench.py --scene movie --scale 3 --no-upscale2d --no-limit --env PS2_EE_LIVE=0 --env PS2_FMV_MODE=realtime --out work/perf/fmv-rt-s3-u0
python scripts/perf-bench.py --scene movie --scale 3 --no-upscale2d --no-limit --env PS2_EE_LIVE=0 --env PS2_FMV_MODE=none --out work/perf/fmv-none-s3-u0

# Métricas de deblocking y nitidez en frame_08820.ppm
python scripts/upscale-metrics.py work/fmv-verify/none/frame_08820.ppm work/fmv-verify/deblock/frame_08820.ppm --compare work/fmv-verify/none/frame_08820.ppm --scale 3 --block-size 8 --json work/fmv-verify/deblock-vs-none-s3.json

# Inventario HD opt-in (sin ffmpeg)
python scripts/upscale-fmv.py --disc work/game/disc --dry-run

# Verificación de tests y parche
python -m unittest discover -s tests/python -v
git -C tools/ps2-native-recomp diff 2635083 > patches/ps2-native-recomp-sword.patch
```
