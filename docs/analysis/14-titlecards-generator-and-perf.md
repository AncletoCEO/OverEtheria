# 14 — Generador de tarjetas HD desde `INTER.BIN` y optimización de rendimiento en tarjetas de capítulo

> Medición fechada: 2026-12-31. Hardware medido:
> - **Windows (línea base iGPU)**: Intel Core i5-8350U / Intel UHD Graphics 620 (D3D12).
> - **Linux (GPU dedicada Vulkan)**: EndeavourOS (kernel `7.3.9-arch1-1`), Intel Core i5-11400F (12 hilos), AMD Radeon RX 6600 (`RADV NAVI23`, Mesa `26.3.2-arch1.2` sobre Vulkan).
>
> Todos los comandos asumen el disco PAL (`SLES_537.68`) extraído y los savestates locales (`state-ch6-card.state` y `state-ch7-card.state`) fuera del repositorio.

---

## 1. Diagnóstico de rendimiento en tarjetas de capítulo (Windows iGPU + Linux RX 6600)

### 1.1 Causa raíz medida (`PS2_TRACE_DRAWS=12061,1`, `PS2_GPU_BENCH=10,5`, `PS2_HITCH_LOG=20`)

En ambos equipos (Windows UHD 620 a `3×` y Linux RX 6600 a `6×`), cada cuadro de la tarjeta de capítulo activa (`state-ch6-card.state` en `12050..12110`, `state-ch7-card.state` en `12150..12210`) ejecuta **todo el pipeline 3D de la misión detrás de la tarjeta opaca**:

1. **42 pasadas ocultas (`0.0 .. 0.255`)**: limpieza de color/Z (`48` sprites), dos pasadas 3D completas (`4.433` + `5.100` triángulos), ~35 pasadas de glow/blur sobre los buffers auxiliares `0x3F00` y `0x3E00` (`128×128`), `10` `snapshot` de VRAM y `~200` `decode` de texturas.
2. **Pasada final (`0.259`)**:
   - `24` triángulos de composición de glow (`tbp 0x3F00`, `zwrite=0`)
   - `16` sprites de limpieza de Z (`zwrite=1`)
   - `2.178` triángulos (malla teselada `32×32`) de la ilustración `*title_bg` (`512×512 PSMT8`, `rgba=0x80808080`, `ALPHA=(Cs-Cd)*As+Cd`, CLUT con alfa `0x80` en el 100 % de los píxeles visibles) cubriendo toda el área visible (`0..511 × 0..447` en 4:3 / `--hud-wide` o `64..447 × 0..447` en `16:9 safe` con pillarbox negro).
   - `578` triángulos de `*title_parts` (`256×128 PSMT4`, texto animado del título).
3. **Lectura innecesaria de VRAM destino en `gs.wgsl`**: con `F_ABE` activo (`a0 b1 c0 d1`, `COLCLAMP=1`) y `a == 128` (`0x80`), la fórmula del GS `((cs - cd) * 128) >> 7 + cd` es matemáticamente idéntica a `cs`, pero `plot()` ejecutaba `read_frame()` (`atomicLoad(&vram[...])`) en cada subpíxel (`~8,26 M` de lecturas a `6×`).

En Windows (Intel UHD 620, `PS2_SCALE=3`), las 42 pasadas ocultas consumían `~97 ms` de los `114,2 ms` totales (`5,08–6,24 fps`), haciendo la tarjeta `2,4×` más lenta que el combate 3D posterior. En Linux (AMD RX 6600, `PS2_SCALE=6`), el mismo trabajo llevaba la GPU a **`27,86 ms/f` (`28,23 ms/f` en Cap. 7)** con **`12,92 MB/f`** subidos y `62` hitches de hilo de ventana/hand-over en 60 cuadros, cayendo a **`27,8–32,8 fps`** por debajo del objetivo PAL (50 fps) y NTSC (60 fps).

### 1.2 Optimizaciones implementadas (`gs.wgsl` + `gpu.cpp`)

1. **Omisión de lectura destino en mezcla opaca (`gs.wgsl`, `plot()`)**: cuando `F_ABE` usa `(Cs - Cd) * As + Cd` (`ba=0, bb=1, bc=0, bd=1`), `COLCLAMP=1` y `a == 128` (`0x80`), se omite `read_frame()` y la mezcla. Identidad exacta bit a bit para todo `cs, cd ∈ [0..255]`. Por sí sola ahorra `1,63 ms/f` (`-6 %`) en RX 6600 a `6×`.
2. **Detección exacta de cobertura opaca y poda de pasadas ocluidas (`gpu.cpp`)**:
   - Seguimiento liviano de opacidad de CLUT (`g_clut_opaque[2048]` + máscara de 256 bits por slot + caché de texturas `PSMT8` y HD PNGs cargados) con reflejo en `gs::memory()` solo de CLUTs (`≤256` px), `PSMT8` y subidas `256×256` swizzleadas (sin tocar FMV `512×320` ni fotogramas de combate 3D) más copia de capa 0 en `write_state()`.
   - En `flush_batch()`: verificación exacta sobre una grilla de muestreo `64×56` (cada `8×8` px de juego) de que la suma de triángulos/sprites con `fbmsk=0`, `!DATE`, `scanmsk < 2`, `ztst=ALWAYS`, `vtx_alpha >= 0x80` y textura probadamente opaca (`ta >= 0x80`) cubre el 100 % de `[0..511, 0..447]` (o `[64..447, 0..447]` cuando `hud_pillarbox()` está activo). Recorta localmente primitivas iniciales sin `zwrite` (`24` triángulos de glow en `0.259`) antes del binning y `plan_decodes`.
   - En `submit()` (`cull_occluded_frame_work()`): cuando la última pasada `kRaster` antes de `kDisplay` tiene cobertura opaca completa sobre su buffer destino (`target_fbp`, soportando doble buffer `0`/`0xE00`), elimina las pasadas `kRaster` anteriores en el mismo submit dirigidas a `target_fbp` o a scratch targets locales (`fbw <= 4`, escritos antes de leerse y no leídos por la pasada final) junto a sus `kDecode` y `kSnapshot` asociados. Nunca elimina `kUpload`, `kLoadClut`, `kCopyRead`, `kCopyWrite` ni `kResolve`.
   - Desactivable en cualquier momento con `PS2_NO_OPAQUE_CULL=1` y trazable con `PS2_TRACE_CULL=1`.
   - En cuanto el alfa de vértice baja de `0x80` (fade-in o fade-out), la cobertura opaca pasa a `0` automáticamente y no se poda ninguna pasada.

### 1.3 Mediciones ANTES vs DESPUÉS en AMD RX 6600 (Vulkan / Mesa 26.3.2)

#### Capítulo 6 (`state-ch6-card.state`, frames `12050..12110` y `12050..12230`)

| Caso (`--pal --window`) | ANTES (FPS / `ms/f`) | DESPUÉS (FPS / `ms/f`) | Cambio |
|---|---:|---:|---|
| `43_s3_u0` (60 f, `3×`) | `10,89 fps` (`91,83 ms/f`*) | `42,25 fps` (`23,67 ms/f`) | Full 50 Hz PAL (*1ª corrida compiló `ee-live`) |
| `169safe_s3_u0` (60 f, `3×`) | `39,22 fps` (`25,50 ms/f`) | `42,25 fps` (`23,67 ms/f`) | Full 50 Hz PAL (`0` hitches de ventana) |
| `43_s6_u0` (60 f, `6×`) | `27,78 fps` (`36,00 ms/f`, 365 hitches) | `39,22 fps` (`25,50 ms/f`, 48 hitches PAL) | **`+41,2 %` FPS** (tiempo real 50 Hz) |
| `169safe_s6_u0` (60 f, `6×`) | `32,26 fps` (`31,00 ms/f`, 62 hitches ventana) | `38,96 fps` (`25,67 ms/f`, **0 hitches ventana**) | **`+20,8 %` FPS**, espera hilo ventana `24–41 ms → 0,0 ms` |
| `169wide_s6_u0` (60 f, `6×`) | `31,09 fps` (`32,17 ms/f`) | `37,97 fps` (`26,33 ms/f`) | **`+22,1 %` FPS** |
| `169safe_s6_u1` (60 f, `6×`, `UPSCALE2D=1`) | `30,93 fps` (`32,33 ms/f`) | `40,54 fps` (`24,67 ms/f`) | **`+31,1 %` FPS** |
| `169safe_s6_u1_rt` (60 f, `6×`, `FMV=realtime`) | `32,79 fps` (`30,50 ms/f`) | `41,38 fps` (`24,17 ms/f`) | **`+26,2 %` FPS** |
| `169safe_s6_hdtex` (60 f, `6×`, PNGs `1234×1234`) | `33,33 fps` (`30,00 ms/f`, 0 PNGs) | `37,27 fps` (`26,83 ms/f`, PNG `1234×1234` real) | Carga y muestra tarjeta HD a 50 Hz sin caída |
| `full_43_s6` (180 f, tarjeta + transición) | `41,38 fps` (`4,35 s`) | `46,63 fps` (`3,86 s`) | 100 % tiempo real PAL (`3,60 s` + arranque) |
| `full_169safe_s6` (180 f, tarjeta + transición) | `42,45 fps` (`4,24 s`) | `46,27 fps` (`3,89 s`) | 100 % tiempo real PAL |

#### Capítulo 7 (`state-ch7-card.state`, frames `12150..12210` y `12150..12330`)

| Caso (`--pal --window`) | ANTES (FPS / `ms/f`) | DESPUÉS (FPS / `ms/f`) | Cambio |
|---|---:|---:|---|
| `43_s6_u0` (60 f, `6×`) | `30,00 fps` (`33,33 ms/f`, 336 hitches) | `40,27 fps` (`24,83 ms/f`, 50 hitches PAL) | **`+34,2 %` FPS** |
| `169safe_s6_u0` (60 f, `6×`) | `32,09 fps` (`31,17 ms/f`, 122 hitches) | `40,82 fps` (`24,50 ms/f`, 48 hitches PAL) | **`+27,2 %` FPS** |
| `169wide_s6_u0` (60 f, `6×`) | `30,30 fps` (`33,00 ms/f`, 349 hitches) | `40,54 fps` (`24,67 ms/f`, 45 hitches PAL) | **`+33,8 %` FPS** |
| `169safe_s6_u1` (60 f, `6×`) | `31,58 fps` (`31,67 ms/f`) | `40,27 fps` (`24,83 ms/f`) | **`+27,5 %` FPS** |
| `169safe_s6_hdtex` (60 f, `6×`, PNG `1234×1234`) | `31,58 fps` (`31,67 ms/f`, 0 PNGs) | `37,50 fps` (`26,67 ms/f`, PNG `1234×1234` real) | Full 50 Hz con tarjeta HD activa |
| `full_169safe_s6` (180 f) | `41,67 fps` (`4,32 s`) | `46,04 fps` (`3,91 s`) | 100 % tiempo real PAL |

#### Desglose GPU aislado (`PS2_GPU_BENCH=10,5`, `PS2_SCALE=6`, `16:9 safe`, RX 6600)

| Métrica | Cap. 6 ANTES | Cap. 6 DESPUÉS | Cap. 6 HD (`1234×1234`) | Cap. 7 ANTES | Cap. 7 DESPUÉS | Cap. 7 HD (`1234×1234`) |
|---|---:|---:|---:|---:|---:|---:|
| Comandos / frame | `261` (`43` raster, `10` snap, `202` dec) | **`9`** (`1` raster, `0` snap, `2` dec) | **`9`** | `246` (`43` raster, `10` snap, `186` dec) | **`10`** (`1` raster, `0` snap, `2` dec) | **`10`** |
| `everything` | `27,857 ms` | **`4,968 ms`** (`-82,2 %`) | **`4,942 ms`** | `28,227 ms` | **`4,948 ms`** (`-82,5 %`) | **`4,939 ms`** |
| `everything - restore` (trabajo GPU real) | `26,263 ms` | **`3,397 ms`** (**`7,7×` más rápido**) | **`3,363 ms`** | `26,618 ms` | **`3,367 ms`** (**`7,9×` más rápido**) | **`3,356 ms`** |
| Pasada tarjeta (`0.259` → `0.7`/`0.8`) | `4,178 ms` (`436k` entries) | **`2,798 ms`** (`333k` entries, `-33,0 %`) | **`2,800 ms`** | `4,18 ms` | **`2,768 ms`** (`330k` entries) | **`2,744 ms`** |

### 1.4 Verificación de fidelidad visual (paridad bit a bit)

Comparación `cmp -s` de volcados `PS2_PRESENT_DUMP` (`PS2_SCALE=3`) con poda activa vs `PS2_NO_OPAQUE_CULL=1`:

- `ch6_43` (frame `12061`): **100 % idéntico bit a bit** (`0` bytes de diferencia).
- `ch6_169safe` (frame `12061`): **100 % idéntico bit a bit**.
- `ch6_169wide` (frame `12061`): **100 % idéntico bit a bit**.
- `ch7_169safe` (frame `12161`): **100 % idéntico bit a bit**.
- `ch6_hdtex` (`cf21b416cb699b86_1234x1234.png`, frame `12061`): **100 % idéntico bit a bit**.
- `ch7_hdtex` (`427e4aa5a98b1a04_1234x1234.png`, frame `12161`): **100 % idéntico bit a bit**.
- **Fade-out** (`ch6`, frame `12125` con alfa `< 0x80`): poda desactivada automáticamente (`0` pasadas podadas) y **100 % idéntico bit a bit**.

---

## 2. Extracción directa desde `INTER.BIN` y botón en el launcher

### 2.1 Formato medido de `INTER.BIN` y paridad de hash

- Contenedor `SIMB` (`175.560.704` bytes, `657` entradas, `hdr_sectors = 6`, tabla de `657 × 16` bytes desde offset `32`).
- Cada entrada envuelve a partir de offset `8` un diccionario RenderWare 3.7 PS2 TXD (`0x0016` → `0x0015` `rwID_TEXTURENATIVE`, plataforma `"PS2\0"`).
- Las ilustraciones de capítulo (`*title_bg*`, incluyendo las variantes occidentales localizadas `06title_bg_ufgis` y `09title_bg_ufgis`) son **29 texturas únicas** `512×512` `PSMT8` swizzleadas como `256×256` `PSMCT32` + paleta `16×16` `PSMCT32` en orden CSM1 (todas con alfa `0x80` en el 100 % de los píxeles visibles), más **12 fondos de menú/galería/clear** disponibles con `--include-menus`.
- Verificación exacta contra `hd_tex::content_hash()` del runtime:
  - `06title_bg_ufgis` → **`cf21b416cb699b86`** (coincidencia exacta de 64 bits; cargado en vivo en `decoded[4194304]` al abrir `state-ch6-card.state`).
  - `07title_bg` → **`427e4aa5a98b1a04`** (coincidencia exacta de 64 bits; cargado en vivo en `decoded[4194304]` al abrir `state-ch7-card.state`).

### 2.2 Escalado útil 1080p y preservación de alfa `0x80`

- En las tarjetas `512×512`, las filas visibles son `0..447` (`448` líneas; filas `448..511` fuera de pantalla). Con `--visible-height 448` (por defecto), `target_size(512, 512, 4, 1440, 1080, visible_height=448)` calcula `1234×1234` (`1234 × 448 / 512 = 1080 px` útiles, `~5,8 MiB` en `decoded[]`).
- En el fallback de `ffmpeg` (`lanczos+accurate_rnd` + `cas=strength=0.25`), `swscale` redondeaba el alfa constante `0x80` (`128`) a `0x81` (`129`), lo que producía un exceso de `1/128` en la mezcla del GS y evitaba el atajo `a == 128` de `gs.wgsl`. El filtro añade `,lutrgb=a='if(eq(val,129),128,val)'`, verificado con lectura raw `rgba` (`alphas: ['0x80']`).

### 2.3 Integración en el launcher (`launcher/src/`)

- Nuevo proceso en segundo plano `start_hd_tex_pack` / `hd_tex_pack_running` / `hd_tex_pack_wait` / `stop_hd_tex_pack` y detector `hd_span_available` en `launcher/src/platform.cpp` y `app.hpp`.
- Botón **Generate HD titlecards** / **Generar tarjetas HD** (+ **Cancelar**, progreso en vivo leyendo `<data_dir>/hd-textures.log`, botón **Abrir log de texturas HD** y activación automática de `hd_textures = true` al completar con éxito) en la pestaña Video de `launcher/src/main.cpp` con catálogo bilingüe EN/ES en `i18n.hpp`/`i18n.cpp`.
- Opt-in estricto: `prepare-game.{ps1,sh}` no cambia ni requiere `ffmpeg` ni `span-ncnn-vulkan`.

---

## 3. Comandos de reproducción

```bash
# 1. Inventario y verificación de hashes directamente desde INTER.BIN (sin modificar archivos)
python3 scripts/upscale-textures.py --disc ~/.local/share/OverEtheria/game/disc --dry-run

# 2. Generar tarjetas HD en el directorio local del usuario (1234x1234, reanudable)
python3 scripts/upscale-textures.py --disc ~/.local/share/OverEtheria/game/disc --resume

# 3. Medir GPU_BENCH 6x 16:9 safe con y sin poda de pasadas ocluidas
PS2_SCALE=6 PS2_TRACE_CULL=1 PS2_GPU_BENCH=10,5 ./tools/ps2-native-recomp/build/native-sword/ps2run \
  ~/.local/share/OverEtheria/game/disc/SLES_537.68 --disc ~/.local/share/OverEtheria/game/disc \
  --memcard ~/.local/share/OverEtheria/memcard.ps2 --load-state <state-ch6-card.state> \
  --frames 12070 --window --pal --widescreen

# 4. Batería de pruebas completa
python3 -m unittest discover -s tests/python -v
ctest --test-dir work/launcher-build --output-on-failure
node scripts/check-docs.mjs
```
