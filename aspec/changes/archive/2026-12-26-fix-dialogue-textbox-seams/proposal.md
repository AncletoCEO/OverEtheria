# Proposal: Costuras en el cuadro de diálogo en 16:9 con HUD 4:3

## Problem

La captura `line in textbox when 16＞9 wuth 4＞3 hud.png` muestra una línea vertical fina
en el centro del cuadro de texto del diálogo (y de la escena de fondo) y una línea
horizontal sobre el borde superior de un panel que sale del centro hacia el borde derecho
del área segura.

Medido en el repo:

- `work/horplus/dialog-169/frame_10000.png` (captura headless 512×448 de 16:9, sin
  presentación ni ventana) reproduce las dos costuras: la vertical cae en x=256 del
  framebuffer (el centro exacto del área segura, x≈960 en pantalla 16:9) y atraviesa el
  cuadro de texto y la escena; la horizontal recorre la parte superior de un panel hasta el
  borde derecho del área segura. Al estar en el framebuffer y no en la presentación, no es
  un artefacto del filtro de ventana.
- `work/barkley-crops/dialog169_full.png` y `work/barkley-crops/textbox.png` muestran el
  mismo resultado en los diálogos de dos retratos.
- No hay en `work/` una captura 4:3 del mismo frame de diálogo como referencia directa; la
  primera tarea del change es generarla (`state-modes`, frames 9000/10000, 4:3 vs 16:9).

Hipótesis a confirmar con traza (ninguna se da por cierta):

1. **Doble squeeze de copias de framebuffer**: la escena y el cuadro de texto pasan por tiles
   `q=2` que muestrean el framebuffer y se comprimen, igual que el fantasma del HUD de
   `fix-hud-duplicated-safe-area`. El borde del tile en x=256 y la línea horizontal de un
   panel encajan con un corte en el centro del framebuffer.
2. **Costura entre primitivas 2D contiguas**: el diálogo y sus paneles se dibujan como
   mitades o tiles que comparten borde; tras `squeeze_2d()` (redondeo a 1/16 px) queda una
   grieta de 1 píxel o un solape con doble mezcla en la unión.
3. **Mezcla de capas con distinto tratamiento**: una capa `is_fullscreen_2d` se excluye del
   squeeze mientras otra parte contigua sí se comprime, dejando el borde visible.

## Medición (2026-12-26)

Captura y traza del frame de referencia (`state-modes` 9000 y 10000, pulsos documentados):

- **La referencia 4:3 tiene las mismas dos líneas**: `work\horplus\dialog-43` (headless) y
  `work\barkley-repro\dialog-43-win` (ventana, idéntico byte a byte) muestran la banda
  vertical en x=255–265 y la línea horizontal en y=286, igual que
  `work\barkley-repro\dialog-169-hl` (headless 16:9) y `work\horplus\dialog-169` (ventana).
  El área 2D 4:3 comprimida ×0,75 contra el área segura 16:9 difiere 2,33/255 de media
  (sólo remuestreo); métricas en `work\barkley-repro\dialog-seam-metrics.json`.
- **Traza** (`PS2_TRACE_DRAWS=9999,3`, `work\barkley-repro\trace-dialog.log`, vértices y
  textura en `trace-dialog2.log` / `panel_*`):
  - la **vertical** es el haz de luz 3D `#7599–13807` (path 1/VU1, bbox 234,−32 a 312,259,
    núcleo en x 255–263, ya visible sobre el panel en la escena) visto a través del panel
    translúcido (`alpha 0x65`); a su vez el panel se compone de 60 quads de 64 px
    (`#14362–14481` y `#14531–14650`, TBP 3700 PSMT8 64×64) con `u` 0→1 en cada mitad de
    256 px y reset en x≈256,5;
  - la **horizontal** es una tira de 1 px del propio juego `#14663–14671` (9 prims, bbox
    −5,286 a 409,287, misma textura, alfa degradada 0x3F→0x00);
  - las copias de framebuffer (`#14060–14083`, TBP `E00` CT32 512×512) ya las excluye del
    squeeze el guard `reads_framebuffer` y no participan.
- Hipótesis descartadas: (1) doble squeeze de copias de framebuffer — el guard ya está
  activo y las líneas siguen, y existen en 4:3 donde no hay squeeze; (2) costura entre
  primitivas contiguas — los vértices 256,438/256,5 sólo pasan de 0,062 a 0,047 px tras el
  squeeze, sin grieta; (3) mezcla de capas — la única capa fullscreen excluida es la copia
  de framebuffer, sin efecto visible aquí.

Conclusión: en el diálogo de dos retratos (frames 9000/10000) no hay costura introducida por
el widescreen; las líneas son contenido del juego presentes también en 4:3. Queda como
cuestión abierta el diálogo de un retrato de Fiel de la captura original (línea subpíxel de
~0,6 px de framebuffer en el borde de tile), que no está en `state-modes` y necesita un
savestate/entrada reproducible; y la comparación opcional con PS2/PCSX2.

## Proposed change (replanteado)

1. **Medición registrada** (hecho): matriz 4:3/16:9 × headless/ventana en `work/`,
   `dialog-seam-metrics.json`, traza y textura del frame 10000. Sin cambios de runtime ni
   del parche: la causa no está en el `squeeze_2d`.
2. **Reorientar si se retoma**: el diálogo del tutorial con Fiel (un retrato, captura
   `line in textbox…png`) necesita savestate/entrada reproducible; sólo entonces se decide
   si su línea es un borde de tile o un artefacto del runtime.
3. **Opcional**: comparar el frame 10000 con PCSX2 para cerrar la tarea pendiente de la
   Fase 1 (hardware como referencia).
4. **Documentar** la medición en `docs/analysis/07-runtime-nativo.md` y sincronizar la spec
   `graphics` (sólo la exigencia de que 16:9 no añada costuras a la referencia 4:3).

## Scope

**In of scope**

- Registro de la medición y descarte del fix de squeeze para el diálogo de dos retratos.
- Capturas y métricas de continuidad 4:3/16:9.
- Documentación de widescreen y spec delta de `graphics`.

**Out of scope**

- Rediseñar el cuadro de diálogo, los retratos o la UI del juego.
- Corregir líneas o efectos que el propio juego dibuja también en 4:3.
- Cambiar la relación de aspecto o el comportamiento de FMV.
- Modificar la lógica de menús o de selección de etapa más allá de la regresión.

## Risks

- **Compartir raíz con el HUD duplicado**: arreglar uno puede arreglar el otro y duplicar
  trabajo. *Mitigación*: el fix de base (guard de copias de framebuffer) vive una sola vez;
  este change verifica su efecto en el diálogo y añade sólo lo residual.
- **Las primitivas contiguas se rompen al evitar la costura**: forzar solapes puede teñir
  el borde. *Mitigación*: capturas con una escena de fondo muy contrastada y métrica de la
  fila/columna central antes y después.
- **Sin referencia 4:3 del mismo frame**: riesgo de llamar costura a algo normal del juego.
  *Mitigación*: primera tarea generar la captura 4:3 determinista desde `state-modes`.
- **La costura viene de una textura del juego**: la traza lo dirá. *Mitigación*: comparar
  con PS2/PCSX2 del mismo frame; si hardware la muestra, se documenta y se replantea.
- **Parche desactualizado respecto del clon local**: *Mitigación*: reconciliar y regenerar
  `patches/ps2-native-recomp-sword.patch` desde el commit pineado.

## Decisiones

### dialogue-seam-measure-first

- **memory_key**: `dialogue-seam-measure-first`
- **Elección**: capturar 4:3 y 16:9 del mismo frame de diálogo y trazar las primitivas que
  cruzan x=256 antes de modificar el squeeze.
- **Descartado**: cambiar el factor 0,75 o mover el centro a ciegas.
- **Justificación**: la costura aparece en el framebuffer headless; sólo la traza distingue
  entre doble squeeze, unión de tiles o mezcla de capas excluidas.
- **Refs**: `work/horplus/dialog-169/frame_10000.png`,
  `work/barkley-crops/dialog169_full.png`, `runtime/src/gs/gs.cpp`,
  `docs/analysis/07-runtime-nativo.md`.
- **Estado**: aplicada (2026-12-26): referencia 4:3 vs 16:9 y traza de primitivas hechas
  (`work\barkley-repro\dialog-seam-metrics.json`, `trace-dialog.log`).

### dialogue-seam-shared-guard

- **memory_key**: `dialogue-seam-shared-guard`
- **Elección**: reutilizar el guard de copias de framebuffer del change del HUD como
  primera línea de corrección; sólo añade código propio si la medición muestra una costura
  residual.
- **Descartado**: crear una segunda exclusión independiente para diálogos.
- **Justificación**: el frame de diálogo tiene las mismas capas `q=2` que copian el
  framebuffer que el HUD de gameplay; duplicar el criterio aumenta el riesgo de divergencia.
- **Refs**: `aspec/changes/fix-hud-duplicated-safe-area/proposal.md`,
  `runtime/src/gs/gs.cpp` (`reads_framebuffer`).
- **Estado**: descartada (2026-12-26): el guard ya está activo y las líneas siguen; la
  causa medida no es una copia de framebuffer.

### dialogue-seam-no-layout-change

- **memory_key**: `dialogue-seam-no-layout-change`
- **Elección**: conservar exactamente las proporciones y posiciones del texto, retratos y
  paneles; la corrección sólo elimina la discontinuidad.
- **Descartado**: recolocar o reescalar manualmente el cuadro para tapar la línea.
- **Justificación**: la spec `graphics` exige que retratos, textos y barras conserven la
  proporción 4:3; el `squeeze_2d` es la única transformación permitida.
- **Refs**: `aspec/specs/graphics/spec.md` §HUD 2D en área segura 4:3.
- **Estado**: vigente (2026-12-26).

### dialogue-seam-game-content

- **memory_key**: `dialogue-seam-game-content`
- **Elección**: no corregir en el runtime las líneas del diálogo de dos retratos: son el
  haz de luz 3D y la tira de borde de 1 px del propio juego (presentes en 4:3) y el
  `squeeze_2d` las reproduce fielmente.
- **Descartado**: filtrar la textura del panel, borrar la tira de borde o comprimir el haz
  de luz (todos cambian el arte del juego y rompen la comparación con 4:3).
- **Justificación**: medición del 2026-12-26 (`dialog-seam-metrics.json`, traza del frame
  10000): 4:3 y 16:9 tienen ambas líneas; diferencia media 2,33/255 sólo por remuestreo.
- **Refs**: `work\horplus\dialog-43`, `work\barkley-repro\dialog-169-hl`,
  `work\barkley-repro\dialog-seam-metrics.json`, `work\barkley-repro\trace-dialog.log`.
- **Estado**: decidida (2026-12-26).
