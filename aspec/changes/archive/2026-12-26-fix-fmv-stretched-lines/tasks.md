# Tasks: Líneas diagonales en FMV estirado a 16:9

> Evidencia: `lines in streched fmv.png` en `C:\Users\tendo\OneDrive\barkley\`;
> `work\barkley-repro\scale3-movie\frame_08860.ppm` y
> `work\barkley-repro\scale3-movie.json`; referencias
> `work/horplus/movie-state-43/frame_08860.png` y
> `work/horplus/movie-state3-169/frame_08860.png`.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Matriz de medición

- [x] Repetir la captura headless del FMV desde `work/state-movie.state` (frame 8860) con
      `PS2_SCALE=1,2,3,6`, en 4:3 pillarbox y en `--hud-wide`; guardar PPM en `work/` y JSON
      con la métrica de grietas por diagonal `(x+y) mod (64·scale)`. Medido (antes del fix):
      1× `512×447` 0 píxeles 0; 2× `1024×894` 0; 3× `1536×1341` **85** (sólo subpíxeles
      (1,2)/(2,1), `(x+y) mod 192 = 189`); 4× `2048×1788` 0; 6× `3072×2682` **382**
      (`work\barkley-repro\movie-scale*`, `scale3-movie`). Tras el fix, 1×–6× dan **0**.
- [x] Capturar la ventana 16:9 con el FMV estirado (ancho completo) y con la vista 4:3 para
      reproducir la captura del usuario; registrar comandos y rutas. Ventana 16:9 ancho
      completo 3×: `work\barkley-repro\winfix3.png` (sin líneas); 4:3 a 3×:
      `work\barkley-repro\fix2-movie-s3-43` y `s3-new-movie43` (idéntico al shader
      original: 0 px de diferencia).
- [x] Repetir la misma captura con el rasterizador CPU y con el GPU (`PS2_GS_COMPARE` /
      configuraciones separadas) para ver si la grieta es de ambos. `PS2_GS=cpu` con
      `PS2_SCALE=3` ignora la escala y captura 512×447 (`work\barkley-repro\cpu-scale3-movie`):
      la ruta escalada es sólo GPU (`gs.wgsl`). A 1× CPU y GPU coinciden (comparación de
      matrices y frame de FMV byte-idéntico).

**Gate**: tabla escala × encuadre × rasterizador con métrica de grietas y comandos
reproducibles. ✅

## Fase 1 — Trazar la malla del FMV

- [x] Con `PS2_TRACE_DRAWS` en el frame 8860, listar las primitivas que dibujan el video
      (112 triángulos de 64×64): coordenadas de vértices, `q`, `FST`, `TEX0`, estado y bits
      `inclusive`/regla de borde. Traza: `#206–317`, prim 5, 112 primitivas, textura CT32
      512×512, quads de 64×64 (vértices `#206–221` y `#240–269` en
      `work\barkley-repro\trace-movie.log` y `trace-movie-v.log`).
- [x] Localizar en el código de `raster.cpp` y `gs.wgsl` la regla de cobertura
      (`edge_in`/`inclusive`, `SCALE > 1`, guardas de quad/shape) y explicar por qué queda
      una banda de ~1 píxel de framebuffer en la diagonal a escala >1. `gs.wgsl` evalúa
      cada píxel escalado en subposiciones `(x + (sx%SCALE)/SCALE, y + (sy%SCALE)/SCALE)`
      y aplica la regla top-left con `edge_in(w, inclusive)`; `raster.cpp` no usa `SCALE`.
- [x] Verificar si la grieta se debe al redondeo de la posición escalada, a la regla de
      relleno (top-left/edge) o a una diferencia de coordenadas entre los dos triángulos de
      cada quad; documentar la conclusión. Causa: con DXC `EXPLICIT_FMA=true`,
      `cross2(a,b,c,d) = fma(a,b,-(c*d))` no es antisimétrico entre los dos triángulos que
      comparten la diagonal; con `SCALE` no potencia de dos (3, 5, 6) las subposiciones no
      son binarias exactas y un punto exactamente sobre la diagonal puede quedar fuera de
      ambos (hueco 0) o dentro de ambos (doble mezcla). El `DISPFB2` de la captura tiene
      `DBY=1`, que pone esas muestras en `x_fb + y_fb = 64·k`; simulación f32/FMA con error
      máximo `|w| = 2,46e-7` y 0 huecos/dobles con la tolerancia aplicada. En 1×/2×/4× no
      ocurre (coordenadas binarias exactas).

**Gate**: causa localizada en el código con traza y explicación medible. ✅

## Fase 2 — Corregir

- [x] Implementar la corrección mínima de cobertura/redondeo para los triángulos adyacentes
      en `runtime/src/gs/raster.cpp` (CPU) y `runtime/src/gs/gpu/gs.wgsl` (GPU) con el mismo
      criterio, sin cambiar el resultado a 1× ni el resto de primitivas. Implementado en
      `gs.wgsl` (`edge_in`): `EDGE_EPS=1e-6`, la arista inclusiva acepta `w >= -1e-6` y la
      exclusiva exige `w > 1e-6` **sólo** cuando `SCALE` no es potencia de dos; en 1×/2×/4×
      queda la expresión original. `raster.cpp` no aplica: el CPU no escala (`PS2_GS=cpu`
      con `PS2_SCALE=3` da 512×447), así que no hay ruta escalada que corregir.
- [x] No reintroducir el centrado global de half-pixel revertido; acotar el cambio a la
      cobertura de diagonales compartidas/redondeo escalado. No se tocó el muestreo ni el
      centrado de subpíxel (`gs.wgsl` sin cambios fuera de `edge_in`).
- [x] Llevar el fix al fork pineado y regenerar `patches/ps2-native-recomp-sword.patch`;
      verificar `git apply --check` sobre el commit pineado y build reproducible. Parche
      regenerado en un worktree limpio del commit `2635083` con el parche previo + el diff
      de `gs.wgsl` (27 archivos); `git apply --check` exit 0.

**Gate**: sin grietas en la métrica a 2×/3×/6× y 1× byte-idéntico; parche actualizado. ✅
(1×–6×: 0 huecos; 1× byte-idéntico; parche OK.)

## Fase 3 — Verificar

- [x] Matriz de verificación: `PS2_SCALE=1,2,3,6`, 4:3 pillarbox y `--hud-wide`, CPU y GPU;
      métrica de grietas y capturas de ventana. 1×–6× ancho completo: **0** huecos
      (`work\barkley-repro\fix4-movie-s1..s6`); 4:3 a 3×: 0 px de diff vs original;
      ventana 16:9 3× CAS (`winfix3.png`) sin líneas.
- [x] Regresión: menú principal, stage select, gameplay con HUD, diálogo y FMV; SSIM/RMSE
      frente a la línea base y comprobación visual de bordes en 3×. 1× old vs new
      byte-idénticos en menú (`8BA01108…`), stage select (`158EB22C…`), gameplay con HUD
      (`6769E1C9…`) y diálogo 2 retratos (`A0598392…`); menú 3× 0 px de diff; gameplay 3×
      18 px de 2,06 M (SSIM 1.00000, RMSE 0.00); FMV 3× ancho completo SSIM 0.99997,
      RMSE 0.51 (758 px de frontera, 85 huecos → 0); FMV 4:3 3× 0 px de diff.
- [x] Medir fps a 3× antes/después y descartar regresión. FMV 3× headless (62 frames):
      17,39 → 18,6 fps (`scale3-movie.json` vs `fix2-movie-s3.json`); sin caída.
- [x] Confirmar que la referencia 4:3 pillarbox (`movie-state-43`/`movie-state3-169`)
      permanece sin cambios. `s3-new-movie43` vs `old-movie-s3-43` (shader original): 0 px
      de diferencia; `fix2-movie-s3-43` idem.

**Gate**: métricas y capturas A/B sin grietas, sin regresión en 1×/4:3 y sin caída de fps. ✅

## Fase 4 — Documentación y cierre

- [x] Documentar la medición, la traza y el fix en `docs/analysis/07-runtime-nativo.md`
      (§Multiplicadores internos / FMV). Añadida la sección «Costuras en la malla del FMV
      al escalar (2026-12-26)» con tabla, causa, fix, comandos y resultados.
- [x] Actualizar `docs/widescreen.md`/`docs/es/widescreen.md` si la explicación del FMV o del
      escalado cambia. Añadido el punto «FMV mesh»/«Malla del FMV» en ambos documentos.
- [x] Sincronizar el spec `graphics` y archivar el change. `ancleto specs merge` aplica el
      `ADDED` de `specs/graphics/spec.md` y el change se archiva en
      `aspec/changes/archive/2026-12-26-fix-fmv-stretched-lines/`.
- [x] Revisar `git status --short` sin contenido del juego ni capturas; parche actualizado.
      `git status` muestra sólo cambios de repo (aspec/docs/parche); capturas y PPM quedan
      en `work/` (ignorado); `patches/ps2-native-recomp-sword.patch` actualizado.

**Gate**: documentación reproducible, spec sincronizado, `git status` limpio de contenido y
change archivado. ✅
