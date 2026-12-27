# Proposal: HUD 2D duplicado en 16:9 con área segura 4:3

## Problem

Las capturas `hud 2d duplicate when 4：3 hub in 16：9 windows.png` y
`hud dupluicated in 16＞9 with 4＞3 hud.png` documentan el mismo defecto: con 16:9 y el
HUD en área segura 4:3, el HUD de gameplay aparece dos veces. La copia nítida está en el
área segura centrada y detrás hay una copia fantasma, más grande/desplazada, con las barras
de Almira, el emblema, `TIME` y el escudo inferior.

Medido en las referencias deterministas del repo:

- `work/horplus/play-169/frame_13080.png` (16:9 seguro) reproduce el HUD duplicado;
  `work/horplus/play-43/frame_13080.png` (4:3) no lo tiene.
- `work/barkley-repro/gpu-ch1.png` y `work/barkley-repro/cpu-ch1.png` (mismo frame, CPU y
  GPU) muestran el mismo fantasma: no es un fallo de un backend.
- `work/barkley-repro/wide-ch1.png` (`--hud-wide`) no tiene fantasma.
- La geometría del fantasma coincide con una segunda compresión ×0,75 alrededor de x=256
  (posición `x·0,5625` respecto de la original), que es exactamente lo que produce comprimir
  dos veces un tile de pantalla que muestrea un framebuffer ya compuesto.

En `runtime/src/gs/gs.cpp`, `is_2d_layer()` clasifica como 2D los pases `q=2`, y
`squeeze_2d()` comprime sus vértices. Entre esos pases están los tiles *screen-space* que
copian el framebuffer (textura CT32 512×512 cuyo `TBP` es uno de los `DISPFB`), que deben
quedarse en sus posiciones de pantalla: al comprimirlos, comprimen también la capa 2D ya
comprimida que contienen.

El clon local `tools/ps2-native-recomp/runtime/src/gs/gs.cpp` ya contiene un candidato sin
commitear, `reads_framebuffer(s)` (modificado el 2026-12-26 17:38 junto con el rebuild de
`ps2run.exe`), que excluye esos tiles del squeeze. El parche versionado
`patches/ps2-native-recomp-sword.patch` (11:20) **no** lo incluye y el candidato no tiene
medición registrada.

## Proposed change

1. **Reproducir y medir** el duplicado en headless con `scripts/run-scenario.py` desde
   `work/state-chapter1.state` (frame 13080), `work/state-aventura.state` (6905) y
   `work/state-chapter2.state` (13000): 4:3 vs `--widescreen`, CPU y GPU, y `--hud-wide` como
   control. Guardar PPM/capturas en `work/` y métricas JSON.
2. **Validar el candidato** `reads_framebuffer`: comprobar en traza que identifica los tiles
   `q=2` que leen `PSMCT32` 512×512 con `TBP` en `DISPFB0`/`DISPFB1` y que, tras excluirlos
   del squeeze, el HUD se dibuja una sola vez en el área segura. Auditar falsos positivos
   (texturas de 512×512 que casualmente apuntan al framebuffer) y ampliar el criterio si es
   necesario (ambos DISPFB, `PSMCT16`, overlay de display).
3. **Mantener la cobertura 2D y el pillarbox**: verificar que menú principal, selección de
   etapa, diálogo y FMV siguen con las bandas negras y el área segura correctos
   (`mark_2d_coverage`, `hud_frame_advance`, `hud_pillarbox`), y que `--hud-wide` no cambia.
4. **Llevar el fix al parche versionado** `patches/ps2-native-recomp-sword.patch` (regenerado
   desde el commit pineado) y comprobar `git apply --check` limpio.
5. **Verificar y documentar** con métricas de regresión del HUD (recorte del HUD 16:9 vs
   referencia 4:3, detección de la copia fantasma) y actualizar `docs/widescreen.md`
   (ES/EN) y `docs/analysis/07-runtime-nativo.md`.

## Scope

**In of scope**

- Clasificación de la capa 2D y squeeze en `runtime/src/gs/gs.cpp`/`gs.hpp`, en particular
  la exclusión de tiles que leen el framebuffer.
- Parche versionado `patches/ps2-native-recomp-sword.patch` y fork pineado.
- Métricas y capturas de regresión (HUD 4:3 vs 16:9, menú, diálogo, FMV, `--hud-wide`).
- Documentación de video/widescreen y spec delta de `graphics`.

**Out of scope**

- Cambiar el layout del HUD o anclarlo a los bordes.
- Modificar el modo `--hud-wide`.
- Cambiar la composición de FMV o de menús (fuera de verificar que no regresan).
- Rehacer la política de squeeze para 3D o el FOV Hor+.

## Risks

- **Falso positivo del guard**: una textura 512×512 que no es copia de pantalla podría
  quedar sin comprimir. *Mitigación*: comprobar `PSM`, dimensiones y `TBP` contra `DISPFB0/1`
  con traza, y verificar menús/FMV/escenas con texturas 512.
- **Regresión de cobertura/pillarbox**: al no marcar cobertura de los tiles excluidos puede
  cambiar el umbral de `hud_pillarbox()`. *Mitigación*: medir bandas negras en menú, stage
  select, FMV y diálogo antes/después con SSIM y máximo de las bandas.
- **El candidato local no coincide con el parche versionado**: el árbol local está 6 horas
  más nuevo que el parche. *Mitigación*: reconciliar primero `patches/` con el commit
  pineado, regenerar el parche y verificar `git apply --check`.
- **El fantasma tiene otra fuente** (p. ej. una copia del juego): *Mitigación*: traza de
  primitivas con bbox y `q`/path en el frame 13080 y comparación 4:3/16:9 antes de cerrar.
- **Dependencia con la costura del cuadro de diálogo**: `fix-dialogue-textbox-seams` puede
  compartir este mismo guard. *Mitigación*: mantener ambos changes independientes y
  verificar cada escena por separado.

## Decisiones

### hud-duplicate-framebuffer-copy-guard

- **memory_key**: `hud-duplicate-framebuffer-copy-guard`
- **Elección**: excluir del squeeze 2D los pases `q=2` que muestrean un framebuffer de
  display CT32 512×512 (`reads_framebuffer`), dejándolos en sus coordenadas de pantalla.
- **Descartado**: desactivar el squeeze 2D en gameplay, reescribir el HUD del juego o
  comprimir también la copia para «cuadrar» escalas.
- **Justificación**: el fantasma está a `0,75²` respecto de la posición original, que es
  exactamente el resultado de comprimir dos veces el framebuffer ya comprimido; la copia de
  pantalla no es un elemento HUD sino el propio cuadro.
- **Refs**: `work/horplus/play-169/frame_13080.png` vs `play-43/frame_13080.png`,
  `runtime/src/gs/gs.cpp` (`is_2d_layer`, `squeeze_2d`, `reads_framebuffer`),
  capturas de `C:\Users\tendo\OneDrive\barkley\`.
- **Estado**: propuesta (2026-12-26).

### hud-duplicate-patch-carrier

- **memory_key**: `hud-duplicate-patch-carrier`
- **Elección**: el fix se confirma y entrega en `patches/ps2-native-recomp-sword.patch`, no
  sólo en el clon local `tools/ps2-native-recomp`.
- **Descartado**: dejar el candidato local sin volcar al parche.
- **Justificación**: `tools/` es descartable; el parche es lo que `scripts/port.sh` aplica y
  lo que sobrevive a un re-pin. Hoy el parche no tiene `reads_framebuffer`.
- **Refs**: `patches/ps2-native-recomp-sword.patch`,
  `tools/ps2-native-recomp/runtime/src/gs/gs.cpp`, `AGENTS.md`.
- **Estado**: propuesta (2026-12-26).

### hud-duplicate-regression-metric

- **memory_key**: `hud-duplicate-regression-metric`
- **Elección**: cada verificación del HUD compara el recorte 16:9 contra la referencia 4:3
  y busca la copia fantasma a escala 0,75 mediante correlación/coincidencia de recortes,
  registrando el resultado en JSON.
- **Descartado**: aprobar sólo con inspección visual de la captura.
- **Justificación**: `AGENTS.md` exige medición reproducible y las imágenes no van a git; la
  métrica permite detectar el retorno del fantasma en futuras corridas.
- **Refs**: `work/horplus-metrics.json`, `work/barkley-repro/gpu-ch1.png`/`cpu-ch1.png`,
  `aspec/specs/runtime-testing/spec.md` §Métricas visuales.
- **Estado**: propuesta (2026-12-26).
