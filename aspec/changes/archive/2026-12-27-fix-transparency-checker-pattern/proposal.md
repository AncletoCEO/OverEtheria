# Proposal: Patrón de cuadros en efectos de transparencia

## Problem

La captura `Checkered pattern in transparency effect.png` (1920×1032, 16:9, con el efecto de
brillo rojo del arma) muestra una rejilla regular de texels claros y oscuros sobre el efecto
translúcido.

Medido en la propia captura: la autocorrelación de una zona lisa del brillo da un periodo
horizontal de ≈3,5 px de pantalla y vertical de ≈2,26 px. Son exactamente 1 píxel del
framebuffer 512×448 presentado en el viewport 16:9 de 1800×1012 (1800 / 512 = 3,52 y
1012 / 448 = 2,26). El patrón ya está, por tanto, en el framebuffer: no es un artefacto del
filtro de presentación (CAS/bilineal/entero) ni de la ampliación de ventana.

El GS del runtime vive en `runtime/src/gs/raster.cpp` (CPU) y
`runtime/src/gs/gpu/gs.wgsl` (GPU). Ambos implementan textura, alpha test y blending `ABE`,
pero el registro `DTHE` (dither) sólo se decodifica a `s.dthe`
(`runtime/src/gs/gs.cpp:972`) y no se usa en ninguna de las dos rutas; tampoco hay una ruta
de *stipple* o dithering explícita. Sin reproducir la escena y trazar la primitiva no se
puede afirmar si el juego usa `DTHE`, una textura con alfa en damero, `SCANMSK`, un blend
`A1/B1` con alfa de destino o si el runtime omite un filtrado `TEX1` o una regla de blend
que en PS2 suaviza el efecto. Ninguna causa se da por cierta.

Medición (2026-12-27): en la captura original el patrón **está en el framebuffer**:
re-muestreando el viewport 1782×1002 de la captura a 512×447, el halo del brillo alterna entre
píxeles contiguos (diferencias adyacentes / a dos píxeles = **1,98**), frente a **≤ 0,97** en los
efectos rojos de los ataques de Capítulo 1 tomados como control. El personaje de la captura es
**Caín** (en el selector de jugador se cambia con `left`; el valor por defecto es Fiel).

El brillo rosado del ala de Caín, trazado en el Capítulo 1 accesible (`state-cain.state`, frame
10700→10802, `PS2_TRACE_DRAWS=10799`), es un pipeline del juego: el ala se renderiza cada frame
a una textura de 128×128 en `3F00` (CT32), se desenfoca con ping-pong `3F00`/`3E00` (bilineal,
desplazamiento ~1 texel) y se compone tres veces sobre el framebuffer con `ABE a0 b2 c0 d1`
(`#20527–20532`). En la traza no hay `DTHE=1`, `SCANMSK` ni `PABE`; la máscara de alfa de
`3F00` es un trazo suave sin damero. CPU y GPU coinciden (SSIM 1,00000) y la ventana con
`PS2_LOOK` 0/2/5 no introduce rejilla. Esa escena (y los fotogramas de inicio 10706–10742, con
y sin R1) **no muestra el damero** de la captura: el save 100 % no muestra los tutoriales y el
prólogo de historia no alcanza el Capítulo 1 (26000 frames, aún en la cueva). El instante exacto
del tutorial requiere el savestate + entradas (o una grabación `replay.py`) del usuario.

**Causa medida (2026-12-27, con el F9 del usuario)**: el reporte `F9` del tutorial
(`C:\Users\tendo\OneDrive\barkley\quick\reports\2026-12-27_15-52-13_f004552\report.state`,
frame 4552, copiado a `work/transparency/user4552/`) se reprodujo en headless en este
equipo: a `PS2_SCALE=1` el brillo es liso (wide == 43 byte a byte; `PS2_GS=cpu` difiere en
1506 px de bordes; `--widescreen` arrastra otro problema de capa 2D), pero con
`PS2_SCALE=6` (el del `launcher.ini` del usuario: `scale = 6, filter = cas`) el GPU dibuja
una rejilla de puntos rojos de período `SCALE` subpíxeles (1 píxel de juego) — también a
2–5×, y en 4:3 igual que en 16:9, así que no es Hor+ ni `--hud-wide` ni la presentación
(`presentado16x9/` del usuario: la ventana real a scale 6 también lo muestra; a scale 1 y
en CPU no). La traza del frame 4553 (`work/transparency/user4552/trace-4553.log`) descarta
`DTHE`, `SCANMSK`, `PABE` y blend raros en el tutorial: el patrón viene del muestreo GPU de
**texturas renderizadas a escala** (`3F00` 128×128 CT32: ala → blur `3F00`/`3E00` → 6
pasadas de 24 tiles de self-feedback → composición aditiva). `gs.wgsl` `sample()` leía las
4 muestras bilineales con la capa `k` del subpíxel **de destino**; en un buffer renderizado
a `SCALE > 1` cada capa es un subpíxel real del texel, así que `k` sumaba un subpíxel del
origen a la posición que ya da la coordenada de textura → sierra de período 1 píxel de
juego (en el glow: 66→220 por bloque en vez de ~68).

**Fix**: `sample()` lee siempre la capa 0 (la muestra del texel en su posición de
resolución de juego; las texturas subidas de EE RAM tienen todas las capas iguales), y las
lecturas de destino (blend, z) siguen usando `k`. Medido en el tutorial (región del glow,
bloque de 60 subpíxeles): amplitud de fase 73,8 (2×) → 134,3 (6×) antes, 1,9–2,7 después;
diferencia media del glow contra la captura a 1×: 3,1–11,1 antes, 1,0–1,4 después; a
`PS2_SCALE=1` el frame es idéntico byte a byte (tutorial, ch1, menú, stages, FMV, diálogo).

## Proposed change

1. **Reproducir y capturar** el efecto exacto: **requisito** obtener del usuario un
   savestate + entradas (o una grabación `replay.py`) del momento del tutorial con
   «Defeat Almira» y «While holding R1…» (personaje **Caín**, `TIME 00:00:00`), y el
   build/commit si no coincide con el actual. Sin esa captura determinista no se toca
   código: el save 100 % desactiva los tutoriales, `work/state-chapter1.state` está a
   `TIEMPO 00:00:38` (Fiel) y el prólogo de historia no alcanza el Capítulo 1. Mientras
   tanto, los estados reproducibles son `work/transparency/state-cain.state` (Capítulo 1
   con Caín, frame 10700, selector con `8300:left:8`) y
   `work/transparency/state-ch1-mission.state` (Fiel, 11000). Usar como controles las
   corridas ya existentes de ataques de Capítulo 1 a 1× y 3×
   (`work/barkley-repro/ch1atk/`, `work/barkley-repro/scale3-ch1atk/`).
2. **Trazar la primitiva**: ejecutar con `PS2_TRACE_DRAWS` en el frame del efecto y registrar
   el path GIF, `TEX0` (PSM, dimensiones, CLUT), `TEX1` (filtro), `PRIM`/`PRMODE`
   (`IIP`, `FST`, `ABE`, `TCC`), `ALPHA` (A, B, C, D, FIX), `PABE`, `DTHE`, `SCANMSK`,
   `FBP`/`FPSM`/`FBW` y el formato de framebuffer. En el caso de Caín, incluir además el
   render del ala a la textura `3F00` (128×128, `FRAME fbp 3F00`), el ping-pong
   `3F00`/`3E00` y la composición aditiva sobre `fbp 0` (ya medidos en
   `work/transparency/trace-f10799.log` y `glow20527_alpha.pgm`).
3. **Comparar con una referencia**: capturar el mismo frame en PS2/PCSX2 (o el material de
   referencia del usuario) y comparar framebuffer y ventana; separar renderizado de
   presentación y filtrar CPU vs GPU (`PS2_GS_COMPARE`, `PS2_GPU=0/1`).
4. **Corregir lo medido** en las dos rutas del GS (CPU y GPU) manteniendo paridad: dither
   `DTHE`, filtrado `TEX1` o regla de blend, según marque la traza. El parche mínimo no
   cambia el resto de primitivas.
5. **Verificar** a `PS2_SCALE` 1×/2×/3× y con los filtros `PS2_LOOK` 0 (entero), 2
   (bilineal) y 5 (CAS), en 4:3 y 16:9, CPU y GPU, con métricas de la rejilla (autocorrelación
   a resolución de framebuffer) y capturas de ventana en `work/`.

**Hecho (2026-12-27)**: con el estado del usuario se localizó la causa en el muestreo de
texturas del GPU a `PS2_SCALE > 1` (no en dither/TEX1/blend ni en el CPU) y se corrigió en
`runtime/src/gs/gpu/gs.wgsl` (`sample()` lee la capa 0; destino/z siguen con `k`). El
rasterizador CPU no cambia (ignora `PS2_SCALE`). Verificado a 1–6×, con regresión byte a
byte a 1× y mejora del glow a 6× (`work/transparency/user4552/`), parche regenerado.

## Scope

**In of scope**

- Investigación y corrección del camino GS: `runtime/src/gs/raster.cpp`,
  `runtime/src/gs/gpu/gs.wgsl`, estado/registros en `runtime/src/gs/gs.cpp`/`gs.hpp`.
- Diagnóstico con `PS2_TRACE_DRAWS` y comparación de fotogramas CPU/GPU.
- Paridad de comportamiento entre rasterizador CPU y GPU.
- `patches/ps2-native-recomp-sword.patch` (el fix debe quedar en el parche versionado, no
  sólo en el clon local `tools/ps2-native-recomp`).
- Documentación de la medición y del caso en `docs/analysis/07-runtime-nativo.md`.
- Spec delta de `graphics`.

**Out of scope**

- Modificar assets, texturas o el código del juego.
- Añadir un filtro CRT/post-proceso global para tapar el patrón.
- Rediseñar el pipeline de presentación (`blit.wgsl`) salvo que la medición demuestre que
  el origen está ahí.
- Cambios de rendimiento no necesarios para la corrección.

## Risks

- **Escena no reproducible desde los savestates actuales (confirmado 2026-12-27)**:
  `state-chapter1.state` está a `TIEMPO 00:00:38` (Fiel), el save 100 % no muestra
  tutoriales y el prólogo de historia no alcanza el Capítulo 1; el Capítulo 1 con Caín
  (`state-cain.state`) reproduce el brillo del ala pero sin el damero. *Mitigación*:
  obtener del usuario el savestate + entradas (o la grabación `replay.py`) del instante
  del tutorial y el build; no se toca código hasta tenerlo. Lo medido queda en
  `work/transparency/findings.md`.
- **Tocar el blend/dither del GS rompe otros efectos**: el camino es compartido. *Mitigación*:
  A/B con capturas deterministas de menú, gameplay, diálogo y FMV y métricas SSIM/RMSE antes
  y después; el cambio queda acotado al caso de la primitiva.
- **La causa es del contenido y no del runtime** (el juego usa dither a propósito): *Mitigación*:
  la comparación con PS2/PCSX2 decide; si hardware también lo muestra, se documenta como
  comportamiento fiel y se replantea el alcance con el usuario.
- **Divergencia CPU/GPU**: corregir sólo una ruta deja dos resultados. *Mitigación*: mismo
  escenario en ambos rasterizadores y `PS2_GS_COMPARE` en la verificación.
- **El fork se re-pinea y se pierde el fix**: *Mitigación*: llevarlo al parche del repo y
  registrar el commit pineado.

## Decisiones

### transparency-measure-first

- **memory_key**: `transparency-measure-first`
- **Elección**: ninguna corrección de dither/filtro/blend se escribe sin traza de la
  primitiva (`PS2_TRACE_DRAWS`) y comparación con una referencia.
- **Descartado**: implementar `DTHE` o cambiar el filtrado «porque el patrón parece un
  dither».
- **Justificación**: `AGENTS.md` exige medición reproducible; el patrón puede venir de
  dither del GS, de una textura de stipple del juego o de una regla de blend, y cada causa
  pide un arreglo distinto.
- **Refs**: captura `Checkered pattern in transparency effect.png`,
  `runtime/src/gs/gs.cpp:972` (`s.dthe`), `runtime/src/gs/raster.cpp`,
  `runtime/src/gs/gpu/gs.wgsl`.
- **Estado**: propuesta (2026-12-26).

### transparency-cpu-gpu-parity

- **memory_key**: `transparency-cpu-gpu-parity`
- **Elección**: la corrección se aplica en `raster.cpp` (CPU) y `gs.wgsl` (GPU) con el
  mismo resultado observable.
- **Descartado**: corregir sólo el rasterizador usado en la captura.
- **Justificación**: el runtime tiene dos caminos y las capturas previas
  (`work/barkley-repro/gpu-ch1.png` vs `cpu-ch1.png`) coinciden; una divergencia sería una
  regresión latente en el otro backend.
- **Refs**: `runtime/src/gs/raster.cpp`, `runtime/src/gs/gpu/gs.wgsl`,
  `PS2_GS_COMPARE`.
- **Estado**: propuesta (2026-12-26).

### transparency-no-global-defilter

- **memory_key**: `transparency-no-global-defilter`
- **Elección**: no se enmascara el patrón con un filtro global de presentación ni
  post-proceso; la corrección es en la causa GS medida.
- **Descartado**: añadir un desenfoque o CRT general para ocultar el damero.
- **Justificación**: el patrón está a resolución de framebuffer y afectaría a cualquier
  medición de fidelidad; enmascararlo cambia también el resto de la imagen.
- **Refs**: medición de autocorrelación (periodo 3,5×2,26 px = 1 píxel de 512×448),
  `runtime/src/gs/gpu/blit.wgsl`.
- **Estado**: propuesta (2026-12-26).

### transparency-patch-carrier

- **memory_key**: `transparency-patch-carrier`
- **Elección**: el fix se entrega en `patches/ps2-native-recomp-sword.patch` y en el fork
  pineado; el clon `tools/ps2-native-recomp` es sólo de trabajo.
- **Descartado**: editar sólo el clon local y reconstruir a mano.
- **Justificación**: `tools/` es descartable y no es la fuente que consumen los scripts de
  build; el parche es la fuente de verdad del repo.
- **Refs**: `patches/ps2-native-recomp-sword.patch`, `scripts/port.sh`, `AGENTS.md`.
- **Estado**: propuesta (2026-12-26).

### transparency-repro-needs-user-state

- **memory_key**: `transparency-repro-needs-user-state`
- **Elección**: la reproducción determinista del caso reportado exige un savestate + entradas
  (o grabación `replay.py`) del usuario en el instante exacto del tutorial; sin eso no se
  implementa ningún cambio.
- **Descartado**: aproximar el caso con el Capítulo 1 de selección de etapa (Caín/Fiel) o con
  la captura original como única evidencia.
- **Justificación**: en la escena accesible el halo del ala de Caín es un blur 128×128
  (`3F00`/`3E00`) con alfa suave, sin `DTHE`/`SCANMSK`, idéntico en CPU/GPU y sin rejilla en
  la ventana; el damero de la captura sólo aparece en el estado exacto del tutorial, no
  alcanzable con los savestates actuales (save 100 % sin tutoriales; prólogo en cueva).
- **Refs**: `work/transparency/findings.md`, `work/transparency/state-cain.state`,
  `work/transparency/trace-f10799.log`, `work/transparency/controls.json`.
- **Estado**: propuesta (2026-12-27).

### transparency-scale-sampler-layer

- **memory_key**: `transparency-scale-sampler-layer`
- **Elección**: en `gs.wgsl`, `sample()` lee las texturas de la capa de subpíxel 0 (la
  muestra a resolución de juego del texel); las lecturas de destino (blend y z) siguen
  usando la capa `k` del subpíxel que se dibuja. `raster.cpp` no cambia (ignora
  `PS2_SCALE`).
- **Descartado**: muestrear la rejilla fina de subpíxeles del buffer renderizado (probado:
  deja un residuo de fase y se aleja más de la referencia 1×: glow 20,0 vs 5,9 de
  diferencia media), usar la capa central fija (glow 108,4 vs 68,5 de la referencia) y
  tocar dither, filtrado, blend o la presentación.
- **Justificación**: a `PS2_SCALE > 1` cada capa del texel es un subpíxel real de un buffer
  renderizado a escala; indexar por la capa del subpíxel de destino sumaba un subpíxel del
  origen a la posición de la coordenada de textura y producía una rejilla de período
  `SCALE` (1 píxel de juego) en el glow, y amplificaba además el error en las pasadas de
  blur con feedback. Leer la capa 0 reproduce el pipeline 1× (texturas subidas de EE RAM
  tienen las capas iguales) y conserva la precisión de destino por subpíxel.
- **Refs**: `runtime/src/gs/gpu/gs.wgsl` (`sample`, `plot`),
  `work/transparency/user4552/trace-4553.log`,
  `work/transparency/user4552/regress/` (1× idéntico; glow 2→6×).
- **Estado**: propuesta (2026-12-27).
