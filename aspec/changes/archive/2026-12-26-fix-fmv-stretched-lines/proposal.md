# Proposal: Líneas diagonales en FMV estirado a 16:9

## Problem

La captura `lines in streched fmv.png` (FMV a ancho completo en 16:9, con el texto «So this
is the one the gods want us to destroy…») muestra líneas diagonales oscuras y punteadas
cruzando toda la imagen.

Medido en la captura y en el repo:

- Los puntos oscuros detectados en la ventana cumplen, en coordenadas de framebuffer,
  `x_fb + y_fb ≈ 64·k`; su pendiente en pantalla (≈0,643) coincide con la relación del
  estirado 16:9 `(1012/448)/(1800/512) = 2,259/3,516`. Son las diagonales de los triángulos
  de 64×64 con los que el juego dibuja el video: la tarea archivada de widescreen registra
  «El video se dibuja en 112 triángulos de 64×64»
  (`aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/tasks.md`).
- Reproducido en headless a escala interna 3× desde `work/state-movie.state` (frame 8860,
  `PS2_SCALE=3`, `work\barkley-repro\scale3-movie\frame_08860.ppm`, 1536×1341): los píxeles
  oscuros de la grieta satisfacen `(x + y) mod 192 = 189` (192 = 64×3), es decir, una grieta
  de ~1 píxel de framebuffer a lo largo de cada diagonal compartida de la malla.
- En las capturas a 1× (512) del mismo FMV (`movie-wide.png`, `movie-undub.png`) el escaneo
  no encontró esos puntos, y las referencias en 4:3 con pillarbox
  (`work/horplus/movie-state-43/`, `movie-state3-169/`) se ven limpias. El artefacto aparece
  al escalar internamente en `PS2_SCALE > 1` y se vuelve muy visible cuando el FMV ocupa el
  ancho estirado de 16:9.

El rasterizador propio del GS (`runtime/src/gs/raster.cpp` y
`runtime/src/gs/gpu/gs.wgsl`) decide la cobertura de bordes con `edge_in(...)` / `inclusive`;
hay que comprobar si la regla de relleno, el redondeo de coordenadas o los bits `inclusive`
dejan una grieta entre los dos triángulos que comparten cada diagonal al multiplicar la
resolución interna. No se da la causa por cierta sin la traza y la comparación CPU/GPU.

## Proposed change

1. **Matriz de medición**: capturar el mismo frame del FMV desde `work/state-movie.state`
   con `PS2_SCALE=1,2,3,6` en headless (4:3 pillarbox y `--hud-wide`), y como referencia la
   ventana 16:9. Guardar PPM en `work/` y una métrica JSON de grietas por diagonal
   (`(x+y) mod (64·scale)`).
2. **Trazar la malla**: con `PS2_TRACE_DRAWS`, registrar las 112 primitivas de 64×64 del FMV
   (vértices, coordenadas fijas, `q`, `FST`, `TEX0`, `inclusive`/estado) y localizar qué
   triángulo deja la banda sin cubrir en cada diagonal.
3. **Comparar CPU y GPU** a 3× (`PS2_GS_COMPARE`/capturas separadas) para saber si la grieta
   está en `raster.cpp`, en `gs.wgsl` o en ambos.
4. **Corregir la cobertura**: ajustar la regla de borde/redondeo de los triángulos (o el
   tratamiento de la escala) para que los triángulos adyacentes compartan la diagonal sin
   hueco ni doble mezcla, manteniendo el resultado de 1× idéntico y sin alterar el
   comportamiento de las primitivas tipo *shape*.
5. **Verificar** 1×–6×, 4:3 pillarbox y ancho completo, CPU/GPU, menús/gameplay/diálogo sin
   regresión, coste de fps a 3×; llevar el fix a `patches/ps2-native-recomp-sword.patch` y
   documentar en `docs/analysis/07-runtime-nativo.md` y `docs/widescreen.md`.

## Scope

**In of scope**

- Cobertura de triángulos en el rasterizador GS a escala interna (`runtime/src/gs/raster.cpp`,
  `runtime/src/gs/gpu/gs.wgsl`, parametrización en `runtime/src/gs/gpu/gpu.cpp` si aplica).
- Métrica y capturas deterministas del FMV a varias escalas.
- Parche versionado `patches/ps2-native-recomp-sword.patch` y fork pineado.
- Documentación de video/escalado y spec delta de `graphics`.

**Out of scope**

- Cambiar la relación de aspecto del FMV en `--hud-wide` o forzar pillarbox en ese modo.
- Cambiar el decodificador IPU, el contenido de los `.PSS` o la tasa de fotogramas.
- Tocar el `PS2_SCALE` máximo (1×–6×) o la corrección de half-pixel ya revertida.
- Añadir filtros de presentación nuevos.

## Risks

- **Cambiar la regla de relleno afecta a toda la geometría**: *Mitigación*: mantener 1×
  byte-idéntico, capturas A/B de menú, gameplay, diálogo y FMV, SSIM/RMSE frente a la línea
  base y revisión de bordes en 3×.
- **La corrección de half-pixel ya empeoraba 2×**: *Mitigación*: no reintroducir ese cambio;
  la corrección se acota a la cobertura de diagonales compartidas y se mide con la métrica
  de grietas, no sólo con SSIM global.
- **Divergencia CPU/GPU**: *Mitigación*: mismo criterio y misma captura en ambos caminos.
- **Coste de rendimiento a 3×**: *Mitigación*: medir fps antes/después del fix.
- **El FMV estirado no es el modo por defecto**: la captura del usuario es ancho completo;
  *Mitigación*: medir también 4:3 pillarbox y dejar claro que el fix cubre la malla a
  cualquier escala, no sólo el estirado.

## Decisiones

### fmv-seam-fix-in-rasterizer

- **memory_key**: `fmv-seam-fix-in-rasterizer`
- **Elección**: corregir la cobertura de las diagonales compartidas en el rasterizador GS
  (CPU y GPU) y no en el filtro de presentación.
- **Descartado**: suavizar la presentación o reducir el filtro CAS para ocultar las líneas.
- **Justificación**: la medición a 3× headless muestra la grieta ya en el framebuffer, con
  `(x+y) mod 192 = 189`; una presentación más borrosa ocultaría la evidencia y degradaría
  toda la imagen.
- **Refs**: `work/barkley-repro/scale3-movie/frame_08860.ppm`,
  `runtime/src/gs/raster.cpp`, `runtime/src/gs/gpu/gs.wgsl`,
  captura `lines in streched fmv.png`.
- **Estado**: propuesta (2026-12-26).

### fmv-seam-keep-1x-baseline

- **memory_key**: `fmv-seam-keep-1x-baseline`
- **Elección**: el resultado a 1× y en 4:3 pillarbox debe permanecer igual al de la línea
  base; el ajuste sólo actúa donde hoy queda grieta.
- **Descartado**: cambiar el muestreo de todas las escalas o re-centrar subpíxeles de forma
  global.
- **Justificación**: la línea base 1× no muestra el defecto y los intentos previos de
  centrado de subpíxel se revirtieron por empeorar 2× (`docs/analysis/07-runtime-nativo.md`
  §Multiplicadores internos 1×–6×).
- **Refs**: `docs/analysis/07-runtime-nativo.md:503-537`, `work/scale-*`.
- **Estado**: propuesta (2026-12-26).

### fmv-seam-no-aspect-change

- **memory_key**: `fmv-seam-no-aspect-change`
- **Elección**: no cambiar el comportamiento de `--hud-wide` ni la relación de aspecto del
  FMV en este change.
- **Descartado**: hacer que el FMV fuerce pillarbox también en ancho completo para ocultar
  las líneas.
- **Justificación**: el usuario reporta las líneas en el FMV estirado, no pide cambiar el
  modo; además la grieta existe a 3× en el framebuffer con cualquier encuadre, así que el
  arreglo tiene que ser de rasterizado.
- **Refs**: `docs/widescreen.md` §What happens under the hood,
  `aspec/specs/graphics/spec.md` §Cinemáticas en 4:3 con pillarbox.
- **Estado**: propuesta (2026-12-26).
