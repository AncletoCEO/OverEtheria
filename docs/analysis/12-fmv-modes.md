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

## 4. Estado de la Opción A (`hd`) — Inventario y límites actuales

Ejecución de `python scripts/upscale-fmv.py --disc work/game/disc --dry-run`:

```text
[upscale-fmv] Found 61 .PSS file(s), 3010.0 MiB total (scale 2x, est. output ~3010.0 MiB, est. time ~16.7 min via ffmpeg).
[upscale-fmv] Output: C:\Users\tendo\AppData\Local\OverEtheria\hd-movies
[upscale-fmv] Tools: ffmpeg=MISSING, ffprobe=missing, realesrgan-ncnn-vulkan=missing
[upscale-fmv] Jobs: 61 pending, 0 skipped (resume=False)
```

- **Implementado y probado con fixtures sintéticos**: `scripts/upscale-fmv.py` (escaneo, cabeceras MPEG-2, estimación, `--only`, `--resume`, manifiesto JSON, bloqueo de salida dentro del repo, fallback `realesrgan → ffmpeg`), hook de detección y fallback limpio en `disc.cpp`, y selector de 3 modos en el launcher (`none` / `realtime` / `hd`).
- **Pendiente para piloto real de vídeo HD** (no disponible en este host): este equipo no tiene instalados `ffmpeg`, `ffprobe` ni `realesrgan-ncnn-vulkan` (y solo cuenta con Intel UHD 620). Quedan pendientes el puente decodificador externo en el host y el piloto end-to-end con `TITLE.PSS` (sync A/V, subtítulos GS y pausa/skip).

## 5. Comandos de reproducción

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
