# Proposal: FPS del HUD a ancho completo — batching de las pasadas de feedback 2D

## Problem

Con el HUD 2D en **ancho completo** (`--widescreen --hud-wide`) los fps caen y la música se
pone más lenta, sobre todo al pasar de gameplay a un diálogo. No es la música la que cambia
de política: el `SoundPipe` sigue la velocidad real del juego (`tempo` en
`host/stretch.hpp` / `window.cpp`), así que cada frame más lento hacia abajo del tiempo real
baja el tempo y estira el sonido.

Medido en el diálogo de dos retratos desde
`work/reports/2026-12-26_21-54-35_f009500/report.state` (frame 9500 → 9997, pulsos
9520/9660/9800/9940), headless, GPU D3D12 (Intel UHD 620), `--widescreen` (safe) vs
`--widescreen --hud-wide`:

- **Chip por frame** (`PS2_GPU_BENCH=497,2`, frame de juego 9996, `work/hudfix/bench-detail-*.log`):

  | Métrica | safe | `--hud-wide` |
  |---|---:|---:|
  | comandos totales | 264 | 402 |
  | comandos `raster` | 97 | 166 |
  | comandos `snapshot` | 48 | 117 |
  | grupos de snapshot (suma) | 6 624 | 13 184 |
  | batches por frame (`PS2_BATCH_LOG=1`) | 104 | 173 |
  | … terminados por `drawn-under` | 47 (104 shapes) | 116 (145 shapes) |
  | shapes | 4 489 | 4 521 |
  | último run 2D: área | 872 730 px | 1 087 205 px (+25 %) |
  | último run 2D: tiempo | 2,75 ms | 3,61 ms (+31 %) |
  | bench `everything` | 16,81 ms | 18,84 ms (+12 %) |

- **fps de pared** (mismos 497 frames, `work/hudfix/scale*-dialog-*.json`):

  | `PS2_SCALE` | safe | `--hud-wide` |
  |---|---|---:|
  | 1× | 34,49 s (14,64 fps) | 34,28 s (14,73 fps) — CPU-bound acá |
  | 2× | 42,31 s (11,75 fps) | 45,02 s (11,04 fps) — −6,4 % |
  | 3× | 63,11 s (7,88 fps) | 70,44 s (7,06 fps) — −11,6 % |

  En gameplay (`state-chapter1` 13000 → 13120 a 3×): 11,81 s (10,16 fps) vs 12,42 s
  (9,66 fps).

- **Reparto del +2,03 ms por frame a 1×**: +0,86 ms por el run de composición 2D (+25 % de
  píxeles, intrínseco al ancho completo), +0,59 ms en el resto de `raster`, +0,29 ms en
  `snapshot` (y −0,38 ms de `decode`, ruido). O sea, ~0,9 ms (≈45 % del delta) vienen de los
  **69 cortes de batch y 69 snapshots extra por frame**.

**Causa**: en el diálogo y en gameplay el juego dibuja un blur/glow ping-pong en un buffer
offscreen chico, `0x3F00` (128×128 CT32):

- 6 pasadas de 24 tiles (~32×42 px, prim 5, path 1, `q=2`, `TEX0 tbp 3F00 128x128`,
  `FRAME fbp 3F00 fbw 2`, `ALPHA a0 b2 c2 d1 fix 80`): `#14130–14153` (offset 0,+1),
  `#14154–14177` (0,−1), `#14178–14201` (0,+1), `#14202–14225` (+1,0), `#14226–14249`
  (−1,0), `#14250–14273` (+1,0) — 144 shapes self-feedback por frame, blur separable
  vertical/horizontal. Cada tile **muestrea el mismo buffer que escribe** (`TBP == FBP`),
  con `s`/`t` mapeando 1:1 sobre `0..127` y un desplazamiento subpíxel (`0,25` px) —
  feedback in-place.
- Entre pasadas hay copias `q=0.1` `3E00` → `3F00` (`#7271–7272`, etc.) y tiras `32×128`
  sin TME (`#7287–7290`).

En `runtime/src/gs/gpu/gpu.cpp`, `gpu::draw()` ve `flags & 2` (texturado) y
`written(tex)` con `shares_frame(setup, b)`; `drawn_under(b, rect)` compara el rect de
texels leído (`0,0–127,127`) contra la caja del tile anterior del batch y da `true`, así que
hace `emit_all()` **por cada tile**: un comando `raster` nuevo y un `snapshot_batch()` por
shape. En `--hud-wide` los 24 tiles de cada pasada se dibujan a su tamaño real (144 shapes
self-feedback en el frame 9996); en 16:9 safe el squeeze 2D mueve esos quads a x≈65–127
(23–24 px y recortados por el scissor `0..127`), de modo que quedan menos shapes y menos
cruces `drawn-under` (esto último es un problema de correctitud *aparte*, fuera de alcance).

La traza del diálogo es `work/barkley-repro/trace-dialog.log` (frame 9999); el patrón es
idéntico en `work/hudfix/breaks-ch1-*.log` (frame de gameplay 13080: 84 vs 153 runs,
`drawn-under` 47 vs 116).

## Proposed change

1. **Predicado acotado**: marcar en el `Setup` (bit libre de `flags`, incluido en la clave
   del setup) las pasadas **2D self-feedback sobre buffer offscreen chico**: texturado
   (`flags & 2`), `shares_frame(setup, b)` (`TBP == FBP`), textura ≤128×128 y framebuffer
   con `FBW ≤ 2` (128 px, no es el framebuffer de pantalla). Comprobar en las trazas de
   diálogo, gameplay, menú, stage select y FMV que selecciona sólo los pases del blur/glow
   `0x3F00`/`0x3E00` y ningún pase de pantalla.
2. **Un batch con un snapshot por pasada**: en `gpu::draw()`, dentro de
   `if (flags & 2u) { if (written(tex)) { ... } }`, para esos pases no forzar `emit_all()` por
   `drawn_under`; dejar que los tiles de la pasada compartan batch (mismo setup) y que el
   `snapshot_batch()` de `flush_batch()` copie una vez la intersección `0x3F00` escrita/leída.
   El shader (`gs.wgsl`, `read_word`/texel reads) ya sirve las lecturas cuyo word cae en
   `[snapshot_lo, snapshot_hi)` desde `scratch`. `drawn_under` y el resto del batcher quedan
   igual para todos los demás pases.
3. **Validar la imagen**: comparar capturas 4:3 y 16:9 `--hud-wide` antes/después en diálogo
   (frame 10000), gameplay (13080), menú (4920), stage select (7340) y FMV (8860) con
   SSIM/RMSE y revisión del blur. Si el resultado de leer el snapshot pre-pasada difiere de
   forma visible del feedback secuencial por tile, acotar el predicado (p. ej. tiles con
   destinos disjuntos) o descartar el prototipo.
4. **Medir**: `PS2_GPU_BENCH=497,2` y `PS2_BATCH_LOG=1` antes/después (objetivo: `drawn-under`
   116 → ~47, `raster` 166 → ~97, `snapshot` 117 → ~48, chip 18,8 → ~17,5 ms a 1×), y fps a
   1×/2×/3× en el diálogo y gameplay a 3×. El fill 2D de +25 % (≈0,86 ms) sigue siendo el
   resto intrínseco de la diferencia.
5. **Llevar al parche y documentar**: regenerar `patches/ps2-native-recomp-sword.patch` desde
   el commit pineado, `git apply --check`, `scripts/port.sh` reproducible, tests del runtime
   en verde, sección nueva en `docs/analysis/07-runtime-nativo.md` y nota de coste en
   `docs/widescreen.md`/`docs/es/widescreen.md`.

## Scope

**In of scope**

- Batching de GPU en `runtime/src/gs/gpu/gpu.cpp` (`gpu::draw`, `make_setup`, `Setup`
  flags) para las pasadas 2D self-feedback en buffer offscreen chico; `gs.wgsl` sólo si el
  snapshot actual no cubre el caso.
- Otras pasadas: sin cambios de comportamiento (`drawn_under` intacto).
- Métricas (`PS2_GPU_BENCH`, `PS2_BATCH_LOG`, fps 1×/2×/3×), capturas de regresión,
  `patches/ps2-native-recomp-sword.patch`, documentación y spec delta de `graphics`.

**Out of scope**

- El squeeze 4:3 aplicado a pases 2D que dibujan en un target offscreen (bug de correctitud
  en safe; se registra como decisión separada `hud-wide-offscreen-squeeze`).
- El fill 2D intrínseco del ancho completo (+25 % de área) y el layout/proporciones del
  modo `--hud-wide`.
- El change `graphics-upscale-fmv-hud` (sólo coordinar el bit libre de `Setup.flags`).
- Política de estiramiento de audio o el límite de `PS2_AUDIO_STRETCH`.

## Risks

- **Semántica del feedback in-place**: hoy cada tile lee lo que escribió el anterior
  (flush secuencial); con un solo snapshot de pre-pasada cada tile lee el estado previo a la
  pasada. *Mitigación*: comparar capturas 4:3 y 16:9 antes/después (SSIM/RMSE + revisión del
  blur) y, si difiere de forma visible, restringir el predicado o descartar.
- **Cambio genérico del batcher**: afectar otros pases que leen/escriben el mismo
  framebuffer. *Mitigación*: predicado por `Setup` (TBP==FBP, buffer ≤128 px), verificar con
  `PS2_BATCH_LOG=1` en todas las escenas y dejar `drawn_under` igual para el resto.
- **Colisión de bits en `Setup.flags`**: `graphics-upscale-fmv-hud` prevé usar un bit libre
  en `Setup.flags`. *Mitigación*: acordar el bit y documentarlo en el comentario del setup.
- **Ganancia acotada**: aun eliminando los 69 cortes/snapshots, queda el +25 % de fill 2D
  (~0,86 ms de 2,03 ms a 1×). *Mitigación*: documentar el techo esperado (wide ≈ safe en
  cortes; ~4–5 % de chip a 1× y más a 3×; no paridad total con safe).
- **Regresión en safe/4:3**: el predicado no debe cambiar lo que dibuja safe. *Mitigación*:
  comparar hashes/capturas de 4:3 y safe antes/después y correr `PS2_GS=cpu`.

## Decisiones

### hud-wide-feedback-single-snapshot

- **memory_key**: `hud-wide-feedback-single-snapshot`
- **Elección**: para las pasadas 2D self-feedback en un buffer offscreen chico (`TBP == FBP`,
  ≤128×128) dejar los tiles en un único batch respaldado por un `snapshot` de pre-pasada, en
  vez de un `emit_all()` + `snapshot` por tile.
- **Descartado**: desactivar el blur en `--hud-wide`, bajar la resolución 2D en ancho
  completo, tocar la política de audio, o quitar `drawn_under` para todos los pases.
- **Justificación**: los 69 cortes y 69 snapshots extra por frame son ~45 % del delta de
  chip medido entre safe y wide; `snapshot_batch` ya existe y `gs.wgsl` ya lee de `scratch`
  para el rango `[snapshot_lo, snapshot_hi)`.
- **Refs**: `work/hudfix/bench-detail-{safe,wide}.log`,
  `work/hudfix/breaks-{safe,wide}.log`, `work/hudfix/breaks-ch1-{safe,wide}.log`,
  `runtime/src/gs/gpu/gpu.cpp` (`gpu::draw`, `drawn_under`, `snapshot_batch`),
  `runtime/src/gs/gpu/gs.wgsl` (`snapshot_lo`/`snapshot_hi`).
- **Estado**: propuesta (2026-12-27).

### hud-wide-offscreen-squeeze

- **memory_key**: `hud-wide-offscreen-squeeze`
- **Elección**: dejar como change aparte no comprimir en 4:3 safe los pases 2D que dibujan en
  un buffer offscreen (hoy el squeeze mueve los quads de `0x3F00` a x≈65–127 y los recorta
  por el scissor `0..127`).
- **Descartado**: incluirlo en este change.
- **Justificación**: es un problema de correctitud de safe (hace que safe rinda más de lo
  que debería); mezclarlo cambiaría el rendimiento de safe y confundiría la medición de esta
  optimización, que apunta al coste de `--hud-wide`.
- **Refs**: `work/hudfix/breaks-{safe,wide}.log` (shapes `tbp 16128`/`fbp 16128`),
  `runtime/src/gs/gs.cpp` (`kick`, `squeeze_2d`).
- **Estado**: propuesta (2026-12-27).

### hud-wide-perf-metric

- **memory_key**: `hud-wide-perf-metric`
- **Elección**: medir el coste con `PS2_GPU_BENCH=<vblank>,<reps>` (ms de chip por frame),
  `PS2_BATCH_LOG=1` (runs y motivos de corte) y fps de pared a 1×/2×/3× desde
  `report.state` (9500 → 9997) y `state-chapter1` (13000 → 13120), guardando logs/JSON en
  `work/`.
- **Descartado**: aprobar con inspección visual o sólo con fps promedio.
- **Justificación**: separa coste de GPU por tipo de trabajo (`raster`/`snapshot`) y explica
  el efecto en la música (`tempo` del `SoundPipe`); `AGENTS.md` exige medición reproducible.
- **Refs**: `work/hudfix/bench-dialog-{safe,wide}.*`,
  `work/hudfix/scale{2,3}-dialog-{safe,wide}.json`, `host/stretch.hpp`.
- **Estado**: propuesta (2026-12-27).
