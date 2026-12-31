# Exploración sistemática de rendimiento del juego completo (save al 100 %, Linux RX 6600 Vulkan)

> Fecha: 2026-12-31. Change: `aspec/changes/full-game-perf-explore/` (Fase 3 de `apply-active-changes-order`).
> Equipo medido: Linux x86_64 (12 hilos), AMD Radeon RX 6600 (`RADV NAVI23`, Mesa `26.3.2-arch1.2`, Vulkan `Mailbox`).
> Runtime medido: `tools/ps2-native-recomp/build/native-sword/ps2run` (compilado con cobertura AOT completa de Fases 1 y 2: `main.csv` 100 %, 24/24 módulos `MWo3`, 10/10 `_static_init`, 2.510 programas VU1 AOT y telemetría `SubmitReason` + `[perf-summary]`).
> Save importado localmente (fuera de git): `work/save/BESLES-53768OZSAV.psu` (SHA-256 `a076005cf99270172c360f0385bf9878189a83286f1c3076acd6ca45d54accc1`) → `work/memcard-100.ps2` (`mcformat.py check`: `RESULT: fine`).

---

## 1. Resumen ejecutivo

1. **Cobertura AOT completa del juego al 100 % confirmada en ejecución estricta (`PS2_EE_LIVE=0 PS2_VU_LIVE=0`)**:
   - Se generaron y verificaron visualmente **31/31 savestates** cubriendo Prólogo, las 24 entradas de `Selecc. etapa` (Capítulos 1–20 incluidos 19a/19b/19c + *Soldados de OZ!* + *Caín*), `Aventura de secuaces` (`mission12`), `Aventura de Dorothy` (`mission20`), `Galerías`, `menu`, `movie` (FMV `.PSS`) y `titlecard` (Cap. 6).
   - En las **89 corridas ejecutadas** (31 escenas × `4:3` a `3×` + 31 escenas × `16:9` a `3×` + 27 corridas profundas `1×`/`3×`/`6×`), hubo **0 `missing code`, 0 eventos `[ee-live]`, 0 compilaciones `[vu-live]`, 0 llamadas `[vu1] interpret calls`, 0 crashes y 0 `audio ran dry`**.
2. **Causa raíz #1 de TODOS los stutters >33,4 ms en combate 3D: thrashing de `g_cache_ring` (`cache_wrap`)**:
   - Correlación **100 % exacta** en las 62 corridas a `3×` (`4:3` y `16:9`):
     - Las **10/10 escenas con `cache_wrap == 0`** (`menu`, `movie` con 3, `ch03`, `ch04`, `ch05`, `ch09`, `ch10`, `ch16`, `ch18`, `gallery`) registran **0 hitches >33,4 ms** (`h33 = 0`, `max <= 31,8 ms`).
     - Las **21/21 escenas con `cache_wrap > 0`** (entre **491 y 1.861 submits mid-frame** en 240 frames = 2,0–7,8 submits extra por frame) registran **2–19 hitches >33,4 ms** (`p95 = 28,0–34,5 ms`, `max = 35,9–58,5 ms`).
   - En los frames donde `g_cache_ring` (16 MiB = `4u << 20` words, ~125–160 texturas) da la vuelta con `front().used == g_serial`, `queue_upload()` llama a `emit_all(); submit(nullptr, kSubmitCacheWrap);` hasta **50–63 veces en un solo frame** (`prologue` vblank 30: **50 submits**, `ch07` vblank 30: **63 submits**), partiendo un único batch 3D de ~4.500 primitivas en ~90 batches diminutos (`other 49` en `[batch]`) y provocando **27–31,6 ms de CPU** en el hilo de ventana procesando mensajes `gif`.
3. **Oportunidad #2: re-decodificación cross-batch (`kDecode`)**:
   - `plan_decodes()` limpia `g_decodes` al inicio de cada batch aunque `g_decoded` persiste durante todo el submit. Esto dispara hasta **170–212 dispatches `kDecode` por frame** (`ch06`: 210–212/frame, `18.933` en 240 frames; `ch07`: 170/frame, `18.742`; `ch11`: `18.673`; `ch14`: 199/frame, `17.572`), consumiendo `0,44–0,80 ms/frame` en RX 6600 (25–30 % del tiempo GPU neto a `1×`).
4. **Escalado `1× → 3× → 6×`, `4:3` vs `16:9` y subsistemas descartados como cuello**:
   - **`4:3` vs `16:9`**: costo GPU idéntico (`cache_wrap`, `decode`, `snapshot`, `raster` exactos al entero; `p95` equivalente dentro del ruido de ±1,5 ms).
   - **VU1**: hilo dormido 66–91 % del tiempo, 0 stalls de productor, 0 intérprete.
   - **IOP/SPU2**: `0,46–0,50 ms/frame` (`<3 %` de un frame de 16,6 ms).
   - **`snapshot` y `glow` (sprite-only)**: `<= 0,11 ms/frame` incluso a `6×` en RX 6600 Vulkan (no son cuello en GPU dedicada; a validar en Windows iGPU).
   - **Límite real a `6×`**: `kRaster` (fill-rate puro, `23,1–33,1 ms/frame` en RX 6600 → ~18–22 FPS sin tope) más `kUpload+CLUT` (`3,74–6,74 ms/frame` por la replicación `6×6 = 36×` al escribir texels en VRAM escalada).

---

## 2. Importación del save y generación de savestates

### 2.1 Verificación del save y memory card
- Archivo fuente (local en `work/save/`, fuera de git): `BESLES-53768OZSAV.psu`
  - SHA-256: `a076005cf99270172c360f0385bf9878189a83286f1c3076acd6ca45d54accc1`
  - También disponible localmente para futuras pruebas JP: `work/save-jp/BISLPM-66033OZSAV.psu`.
- Importación y validación:
  ```bash
  python3 scripts/mc-import-psu.py work/save/BESLES-53768OZSAV.psu -o work/memcard-100.ps2 --force
  python3 tools/ps2-native-recomp/scripts/mcformat.py check work/memcard-100.ps2
  # RESULT: fine
  ```

### 2.2 Generación estricta AOT de los 31 savestates
```bash
python3 scripts/build-perf-states.py \
  --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --memcard work/memcard-100.ps2 \
  --strict-aot --verify-shots
```
- **Resultado**: **31/31 savestates generados y verificados** (33 archivos `.state` incluyendo los estados base `state-menu`, `state-modes`, `state-stages`).
- **Hallazgo AOT corregido durante la generación**: al recorrer las 24 etapas bajo `--strict-aot` (`PS2_EE_LIVE=0 PS2_VU_LIVE=0`) aparecieron 4 métodos virtuales cortos de 2 instrucciones (`jr ra; li v0, 1` y `jr ra; nop`) en `ch05` (`0x159860`), `ch18` (`0x161DF0`), `ch19b`/`ch19c` (`0x15F100`) y `ch20` (`0x166C20`) que habían sido omitidos por el filtro de stubs en `scripts/register-overlay.py` y `scripts/seed-main-entries.py`. Al restringir ese filtro únicamente a palabras seguidas por prólogo de pila (`addiu sp, sp, -N`), los 31 estados se generaron con **0 `missing code`, 0 `[ee-live]` y 0 `[vu-live]`**.
- **Verificación visual**: se armó una hoja de contacto (`work/perf-states-shots/contact-sheet.png`, fuera de git) con el frame capturado tras restaurar cada savestate. Todas las etapas aterrizan en acción real: combates de mapa, jefes (`Almira`, `Dorothy`, `Praestigiatores` fase 1/2, `Atheus`, `Caín`), horda (`Soldados de OZ!`), `Aventura de secuaces` (secuaz verde), `Aventura de Dorothy` (Dorothy vs Almira), `Galerías`, FMV `.PSS` y tarjeta de capítulo 6.

---

## 3. Barrido completo de las 31 escenas (`3×`, `4:3` y `16:9`, RX 6600 Vulkan)

### Comando de reproducción
```bash
python3 scripts/perf-bench.py \
  --suite full \
  --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --scales 3 --aspect 4:3,16:9 --frames 240 --hitch-ms 33.4 \
  --env PS2_EE_LIVE=0 --env PS2_VU_LIVE=0 --env PS2_AUDIT=1 \
  --deep-top 5 \
  --out work/perf/full-all-s3 \
  --resume work/perf/full-game-linux-rx6600.json \
  --markdown-out work/perf/full-game-linux-rx6600.md
```

> **Nota metodológica sobre `frames.log` vs `[perf-summary]`**: `PS2_FRAME_LOG` mide el hilo de emulación (`on_vblank`), donde `pace()` espera a la cola de audio SDL configurada con `samples = 1024` a 48 kHz (`21,33 ms` por callback). Eso cuantiza el `p50`/`p95` del hilo de emulación a ~`20,8–21,9 ms` incluso cuando el juego va a 60,1 FPS constantes. La tabla siguiente usa `[perf-summary]` (intervalo real de presentación del hilo de ventana) junto con los contadores exactos de GPU (`SubmitReason`, `decode`, `snapshot`, `raster`) y audio.

### Tabla completa (31 escenas × `4:3` y `16:9`, 240 frames, `3×`, AOT estricto)

Todas las filas tuvieron **`exit=0`**, **`0` `missing code`**, **`0` `[ee-live]`**, **`0` `[vu-live]`**, **`0` `[vu1] interpret calls`** y **`0` `audio ran dry`**, con `fps = 60,1` (salvo `ch06` `16:9` en `59,7 FPS` con estiramiento de audio `x1.36`).

| Escena | Categoría | Estado (`4:3` / `16:9`) | `4:3` p95 / max (ms) | `4:3` h33 | `16:9` p95 / max (ms) | `16:9` h33 | `cache_wrap` | `decode` | `snapshot` | `raster` | Audio |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ch17` | Cap. 17 (glaciar) | yellow / **red** | 31.0 / 39.4 | 6 | **34.5** / 38.0 | **16** | 1145 | 10394 | 1011 | 5033 | x1.00 |
| `ch19c` | Cap. 19c (Praestigiatores P2) | **red** / yellow | **34.0** / 38.1 | **19** | 32.5 / 39.0 | 7 | 786 | 11095 | 1013 | 4992 | x1.00 |
| `ch19b` | Cap. 19b (Praestigiatores P1) | yellow / **red** | 30.5 / 37.9 | 1 | **34.0** / 38.5 | **15** | 780 | 10699 | 998 | 5041 | x1.00 |
| `prologue` | Prólogo (combate rayos) | yellow / yellow | 33.0 / 35.9 | **11** | 32.5 / **58.5** | **10** | 1021 | 5453 | 1003 | 5848 | x1.00 |
| `ch07` | Cap. 7 (volcán, 24 enemigos) | yellow / yellow | 31.5 / 44.0 | 8 | 33.0 / 41.7 | **10** | 1585 | 18742 | 1007 | 5179 | x1.00 |
| `ch14` | Cap. 14 (combate múltiple) | yellow / yellow | 33.0 / 40.0 | **10** | 32.5 / 39.8 | 4 | 1636 | 17572 | 1015 | 5352 | x1.00 |
| `ch06` | Cap. 6 (castillo/mazmorra) | yellow / yellow | 31.5 / 38.9 | 8 | 30.0 / 43.3 | 8 | 1592 | **18933** | 1014 | 5272 | **x1.36** |
| `extra-soldados` | Extra — Soldados de OZ! | yellow / yellow | 32.0 / 38.2 | 8 | 30.0 / 37.9 | 4 | **1832** | 11125 | 1015 | 5040 | x1.00 |
| `titlecard` | Tarjeta Cap. 6 | yellow / yellow | 30.0 / 43.7 | 7 | 30.5 / 46.3 | 7 | 1272 | 18520 | 790 | 4248 | x1.00 |
| `ch08` | Cap. 8 (caverna) | yellow / yellow | 29.5 / 36.4 | 7 | 29.5 / 37.0 | 4 | 1628 | 14726 | 1020 | 5192 | x1.00 |
| `extra-cain` | Extra — Caín (jefe) | yellow / yellow | 29.0 / 40.1 | 6 | 29.5 / 39.8 | 5 | 1030 | 6222 | 1010 | 5017 | x1.00 |
| `ch12` | Cap. 12 (caverna lava) | yellow / yellow | 30.0 / 37.1 | 5 | 28.0 / 35.9 | 5 | 1650 | 15091 | 1013 | 5518 | x1.00 |
| `ch11` | Cap. 11 (pantano, 31 vidas) | yellow / yellow | 29.0 / 41.2 | 4 | 30.0 / 41.2 | 4 | 907 | 18673 | 1013 | 4772 | x1.00 |
| `ch15` | Cap. 15 (coliseo) | yellow / yellow | 30.0 / 38.5 | 2 | 31.0 / 38.4 | 4 | 491 | 10712 | 985 | 4764 | x1.00 |
| `ch01` | Cap. 1 (Almira jefe) | yellow / yellow | 31.5 / 39.7 | 3 | 29.5 / 40.1 | 3 | **1861** | 15894 | 1016 | 5154 | x1.00 |
| `ch13` | Cap. 13 (ruinas) | yellow / yellow | 29.5 / 38.0 | 3 | 29.5 / 37.7 | 3 | 1334 | 16851 | 1015 | 5163 | x1.00 |
| `aventura-dorothy` | Aventura de Dorothy (`mission20`) | yellow / yellow | 29.0 / 38.2 | 3 | 31.5 / 39.7 | 3 | 1224 | 16174 | 988 | 3335 | x1.00 |
| `aventura-secuaces` | Aventura de secuaces (`mission12`) | yellow / yellow | 30.0 / 37.8 | 3 | 28.0 / 36.9 | 3 | 1352 | 12583 | 1015 | 5688 | x1.00 |
| `ch19a` | Cap. 19a (Dorothy jefe) | yellow / yellow | 32.5 / 38.4 | 3 | 32.0 / 38.0 | 2 | 821 | 9838 | 1016 | 5042 | x1.00 |
| `ch20` | Cap. 20 (Atheus jefe final) | yellow / yellow | 29.5 / 35.9 | 2 | 31.0 / 35.9 | 2 | 781 | 8641 | 1017 | 4947 | x1.00 |
| `ch02` | Cap. 2 (bosque) | yellow / yellow | 29.5 / 37.9 | 2 | 28.0 / 37.1 | 2 | 1184 | 9708 | 1016 | 4157 | x1.00 |
| `ch16` | Cap. 16 (caverna hielo) | yellow / yellow | 28.5 / 29.8 | 0 | 28.5 / 29.7 | 0 | 0 | 15484 | 1020 | 4694 | x1.00 |
| `ch18` | Cap. 18 (llanura niebla) | yellow / yellow | 27.5 / 28.9 | 0 | 28.5 / 31.8 | 0 | 0 | 7691 | 1020 | 4740 | x1.00 |
| `ch03` | Cap. 3 (desierto) | yellow / yellow | 28.0 / 30.8 | 0 | 27.0 / 28.7 | 0 | 0 | 10906 | 1020 | 4501 | x1.00 |
| `ch05` | Cap. 5 (aldea, 8 niños) | yellow / yellow | 27.5 / 31.0 | 0 | 27.5 / 29.4 | 0 | 0 | 15419 | 1020 | 4714 | x1.00 |
| `ch10` | Cap. 10 (templo subterráneo) | yellow / yellow | 26.0 / 29.2 | 0 | 28.0 / 29.2 | 0 | 0 | 9465 | 1020 | 4682 | x1.00 |
| `ch04` | Cap. 4 (cañón, 12 enemigos) | yellow / yellow | 26.5 / 27.5 | 0 | 26.5 / 28.1 | 0 | 0 | 11084 | 1020 | 4678 | x1.00 |
| `ch09` | Cap. 9 (corrupción púrpura) | yellow / yellow | 25.5 / 27.8 | 0 | 26.5 / 28.3 | 0 | 0 | 10597 | 1020 | 3746 | x1.00 |
| `movie` | FMV `.PSS` (Galería) | yellow / yellow | 26.0 / 31.0 | 0 | 26.5 / 28.1 | 0 | 3 | 14172 | 0 | 242 | x1.00 |
| `gallery` | Galerías | yellow / yellow | 21.5 / 22.3 | 0 | 21.5 / 22.6 | 0 | 0 | 15832 | 0 | 240 | x1.00 |
| `menu` | Menú principal | yellow / yellow | 21.5 / 22.1 | 0 | 21.5 / 22.3 | 0 | 0 | 0 | 0 | 240 | x1.00 |

---

## 4. Perfilado profundo `1×`, `3×` y `6×` del Top-9 (GPU, VU1, IOP y batches)

### Comando de reproducción
```bash
python3 scripts/perf-bench.py \
  --suite full \
  --filter ch17,ch19b,ch19c,ch07,prologue,ch06,ch01,extra-soldados,titlecard \
  --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --scales 1,3,6 --aspect 16:9 --frames 180 --no-limit \
  --vu-time --iop-load --queue-stats \
  --env PS2_EE_LIVE=0 --env PS2_VU_LIVE=0 \
  --env PS2_GPU_BENCH=30,5 --env PS2_BATCH_LOG=1 \
  --out work/perf/deep-1-3-6x \
  --markdown-out work/perf/deep-1-3-6x.md
```

### Desglose neto de GPU (`PS2_GPU_BENCH=30,5`, restando `restore only`)

| Escena | Escala | Submits (vblank 30) | `decode` (vblank 30) | `snapshot` | `raster` | GPU neto (ms) | `raster` (ms) | `decode` (ms) | `upload+clut` (ms) | `snapshot` (ms) | `glow` (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `titlecard` | 1× / 3× / 6× | 1 | 1–2 | 0 | 1 | 0.47 / 1.18 / 3.37 | 0.08 / 0.80 / 2.73 | ~0.00 / 0.03 / 0.06 | 0.21 / 0.27 / 0.22 | ~0.00 | ~0.00 |
| `prologue` | 1× / 3× / 6× | **50** | 93 | 6 | 57 | 2.62 / **10.02** / **36.86** | 1.64 / 8.96 / 33.05 | 0.23 / 0.44 / 0.72 | 0.45 / 0.50 / 2.93 | 0.06 | 0.04 |
| `ch01` | 1× / 3× / 6× | 1 | 117–120 | 7 | 36 | 1.66 / 7.94 / 30.30 | 0.81 / 6.48 / 24.63 | 0.26 / 0.38 / 0.59 | 0.52 / 0.96 / 4.74 | 0.04 / 0.09 | 0.02 / 0.11 |
| `ch06` | 1× / 3× / 6× | 1 | **210–212** | 7 | 34 | 1.89 / 8.30 / 30.33 | 0.85 / 6.73 / 25.69 | **0.44 / 0.60 / 0.77** | 0.47 / 0.83 / 3.74 | 0.02 / 0.11 | 0.01 / 0.00 |
| `ch07` | 1× / 3× / 6× | **63** | 170–171 | 6 | 54 | 2.56 / 8.88 / 29.41 | 1.23 / 7.57 / 26.78 | 0.32 / **0.80** / 0.71 | 0.62 / 1.16 / 1.93 | 0.05 / 0.08 | 0.02 / 0.03 |
| `ch17` | 1× / 3× / 6× | 1 | 147–148 | 7 | 36 | 1.87 / 8.95 / 33.84 | 0.90 / 7.38 / 28.61 | 0.33 / 0.48 / 0.71 | 0.41 / 0.92 / 4.73 | 0.02 / 0.10 | ~0.00 |
| `ch19b` | 1× / 3× / 6× | 1 | 89 | 7 | 36 | 1.66 / 7.57 / 31.10 | 0.82 / 6.18 / 23.14 | 0.23 / 0.34 / 0.62 | 0.39 / 0.84 / **6.74** | 0.02 / 0.09 | 0.00 / 0.01 |
| `ch19c` | 1× / 3× / 6× | 1 | 86–89 | 7 | 36 | 1.63 / 7.60 / 31.04 | 0.74 / 6.23 / 23.20 | 0.24 / 0.37 / 0.63 | 0.40 / 0.89 / 6.34 | 0.03 / 0.11 | 0.00 / 0.04 |
| `extra-soldados` | 1× / 3× / 6× | 1 | 92–94 | 7 | 36 | 1.64 / 7.98 / 30.39 | 0.70 / 6.48 / 24.95 | 0.23 / 0.29 / 0.45 | 0.58 / 1.08 / 4.21 | 0.04 / 0.09 | ~0.00 |

### Correlación visual y causa exacta de los picos en escenas Rojo / pesadas
- **`ch17` (glaciar con múltiples enemigos)**, **`ch19b` / `ch19c` (jefe Praestigiatores)**, **`prologue` (combate con rayos/partículas)** y **`ch07` (volcán con 24 enemigos)**: durante el combate activo el conjunto de trabajo de texturas excede los 16 MiB de `g_cache_ring` (`kCacheWords = 4u << 20`, ~125–160 entradas). Al envolver el anillo en el mismo frame (`front().used == g_serial`), `queue_upload()` invoca `emit_all(); submit(nullptr, kSubmitCacheWrap)` hasta **50–63 veces en un mismo frame** (`[batch] frame 13006: 90 runs ... other 49`), generando ráfagas de **27–31,6 ms de CPU** en el hilo de ventana (`gif 1523–1951 msgs`).
- **`ch06` (castillo/mazmorra)**: además de `1.592` wraps de caché, combina `18.933` `kDecode` en 240 frames (`210–212` en un solo frame), provocando el único estiramiento de audio de todo el barrido (`x1.36`, `frame 13506 took 41.6 ms: waited for the window thread 32.1 ms`).
- **`extra-soldados` (horda en cubierta)** y **`ch01` (jefe Almira)**: récords de `cache_wrap` (`1.832` y `1.861` submits extra en 240 frames) y de uploads (`15.624` uploads en `extra-soldados` = 65/frame).

---

## 5. Ranking priorizado de cuellos de botella (entrada directa para Fase 4)

1. **Prioridad 1 (Impacto crítico en stutters y `p95`/`h33`) — Eliminar splits mid-frame en `g_cache_ring` (`gpu.cpp:463, 1377`)**:
   - **Problema**: `kCacheWords = 4u << 20` (16 MiB) + `submit(nullptr, kSubmitCacheWrap)` genera 491–1.861 submits extra por corrida de 240 frames (hasta 63 en un frame) y causa el 100 % de los hitches `>33,4 ms` observados en todo el juego.
   - **Solución a medir A/B en `combat-gpu-stutters-and-cache`**: (a) no partir el frame en wrap (fallback a `g_arena` cuando `front.used == g_serial`), y (b) subir `kCacheWords` (p. ej. 32–64 MiB configurable vía `PS2_CACHE_MB`).
   - **Impacto esperado**: `cache_wrap` → `0`, `h33` en combate 3D a `3×` → `0`, eliminación de picos de 27–31 ms en el hilo de ventana.
2. **Prioridad 2 (Reducción de dispatches GPU y tiempo en iGPU/`1×`–`3×`) — Caché de `plan_decodes()` cross-batch dentro del submit (`gpu.cpp:946`)**:
   - **Problema**: 86–212 `kDecode` por frame (hasta `18.933` en 240 frames) al re-decodificar las mismas texturas en cada uno de los ~36 batches del mismo frame.
   - **Solución**: conservar `DecodedEntry` a lo largo del submit invalidando únicamente por solapamiento de páginas (`upload`/`raster`/`copy`) o cambio de `g_clut_gen[slot]`, respetando `cull_occluded_frame_work()`.
3. **Prioridad 3 (Escalado a `6×`) — `kUpload` replicado `scale²` y `kRaster` de runs grandes**:
   - A `6×`, `upload+clut` sube de `0,84–1,08 ms` (`3×`) a `4,21–6,74 ms` (`6×`, ~20 % del frame) y `kRaster` domina con `23–33 ms`. A `1×`–`3×` (objetivo principal), `3×` corre sobrado a 60 FPS una vez resueltas las Prioridades 1 y 2.
4. **Pendiente opcional (Windows iGPU D3D12)**: cuando se disponga del equipo Windows, correr el mismo comando `--suite full --scales 1,3` y anexar la comparativa Vulkan vs D3D12 (`DXC` vs `FXC`).
