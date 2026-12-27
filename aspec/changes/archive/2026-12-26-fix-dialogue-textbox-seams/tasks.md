# Tasks: Costuras en el cuadro de diálogo en 16:9 con HUD 4:3

> Evidencia: `line in textbox when 16＞9 wuth 4＞3 hud.png` en
> `C:\Users\tendo\OneDrive\barkley\`; `work/horplus/dialog-169/frame_10000.png`,
> `work/barkley-crops/dialog169_full.png`, `work/barkley-crops/textbox.png`.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Línea base y reproducción

- [x] Capturar el mismo frame de diálogo en 4:3 y 16:9 (`state-modes`, frames 9000 y 10000,
      pulsos documentados en la tarea archivada de widescreen), headless y con ventana;
      guardar PPM/PNG en `work/` y JSON de métricas. Hecho: 4:3 headless
      (`work\horplus\dialog-43`), 16:9 headless (`work\barkley-repro\dialog-169-hl`), 4:3
      ventana (`work\barkley-repro\dialog-43-win`, idéntico byte a byte al headless 4:3) y
      16:9 ventana (`work\horplus\dialog-169`); métricas en
      `work\barkley-repro\dialog-seam-metrics.json`.
- [x] Confirmar en las capturas la costura vertical en x=256 del framebuffer (centro del
      área segura) y la costura horizontal del panel, y comprobar si la referencia 4:3 la
      tiene o no. Hecho: **la referencia 4:3 tiene las dos líneas** — columna 255–265 (4:3,
      mapa a 255–263 con el squeeze ×0,75, luma media 78,4 vs flanco 64,8/71,8) y fila 286
      (dev +91,6 en 4:3 vs +84,9 en 16:9); el área 2D comprimida ×0,75 contra el área segura
      16:9 da diferencia media 2,33/255 (sólo remuestreo).
- [x] Ejecutar con `PS2_TRACE_DRAWS` en el frame 10000 y listar las primitivas que cruzan
      x=256 y las que dibujan el borde horizontal (path GIF, `q`, `xyoffset`, bbox,
      `PRIM`, `TEX0`, `TBP`, `ABE`). Hecho (`work\barkley-repro\trace-dialog.log`, frames
      9999–10001 + `trace-dialog2.log` con vértices y textura 3700): paneles #14362–14481 y
      #14531–14650 (60 quads de 64×64, `prim 4` triángulo strip, path 1/VU1, `q=1`, TBP
      3700 PSMT8 64×64, `u` 0→1 en cada mitad de 256 px con reset en x≈256,5); línea de borde
      #14663–14671 (9 prims, bbox −5,286 a 409,287, misma textura, alfa 0x3F→0x00); haz de
      luz 3D #7599–13807 (path 1, bbox 234,−32 a 312,259, TBP 2AA0); copias de framebuffer
      #14060–14083 (TBP E00 CT32 512×512, excluidas del squeeze por `reads_framebuffer`).

**Gate**: referencia 4:3 vs 16:9 y traza de las primitivas del cuadro de texto disponibles.

## Fase 1 — Localizar la causa

- [x] Confirmar si la costura sale de doble squeeze de tiles/framebuffer (`reads_framebuffer`
      del change `fix-hud-duplicated-safe-area`): probar el guard y medir la columna/fila de
      costura antes y después. Descartado: el build actual ya lleva el guard (las copias TBP
      E00 quedan sin squeeze) y las líneas siguen; además aparecen igual en la referencia
      4:3, donde no hay squeeze alguno.
- [x] Si queda costura, localizar entre las hipótesis restantes: unión de mitades/tiles
      contiguos con hueco por redondeo o doble mezcla, o mezcla de capa `is_fullscreen_2d`
      excluida con otra parte comprimida. Localizado sin costura del squeeze: la «vertical»
      es el haz de luz 3D (#7599–13807, núcleo x 255–263 exacto, ya visible sobre el panel
      en la escena) visto a través del panel translúcido (alfa 0x65), y la «horizontal» es
      una tira de 1 px del propio juego (#14663–14671, alfa degradada 0x3F→0x00). Ambas
      presentes en 4:3 y 16:9.
- [ ] Comparar con PS2/PCSX2 el mismo frame para distinguir costura del runtime de un borde
      propio del juego. (Opcional tras el replante 2026-12-26: única tarea que queda abierta;
      la traza ya muestra que ambas líneas son geometría/textura del juego y existen en 4:3.)

**Gate**: causa confirmada con traza (2026-12-26: descartada como costura del runtime; las
líneas son contenido del juego presentes en 4:3). Alcance replanteado según la decisión
`dialogue-seam-game-content`; la comparación PCSX2 queda pendiente opcional.

## Fase 2 — Corregir (descartada tras la medición)

- [x] Aplicar el guard compartido de copias de framebuffer (si la fase 1 lo confirma) y
      verificar el resultado. No aplica: el guard `reads_framebuffer` ya está activo en el
      build y las líneas siguen; descartado.
- [x] Si hace falta, corregir en `runtime/src/gs/gs.cpp` el squeeze/cobertura de primitivas
      2D contiguas para que los vértices compartidos queden exactos y no haya grieta ni
      doble mezcla; en `raster.cpp`/`gs.wgsl` sólo si la traza lo señala. No aplica: no hay
      grieta del squeeze (vértices 256,438/256,5 → 256,33/256,375 px); sin cambios.
- [x] Mantener las proporciones 4:3 de textos, retratos y barras y no modificar el layout.
      Sin cambios de layout ni de arte (decisión `dialogue-seam-game-content`).
- [x] Llevar el fix al fork pineado y regenerar `patches/ps2-native-recomp-sword.patch`;
      `git apply --check` limpio y build reproducible. No aplica: sin fix no hay parche que
      regenerar; el parche versionado queda igual.

**Gate**: sin fix; no hay costura del squeeze que corregir en el diálogo de dos retratos.

## Fase 3 — Verificar (medición sin fix)

- [x] Matriz: `state-modes` 9000/10000, 4:3 vs 16:9 seguro, headless y ventana; diálogos de
      una y dos voces si están en los savestates; menú, stage select, HUD de gameplay y FMV
      como controles. Hecho para el diálogo de dos retratos: 4:3 headless
      (`work\horplus\dialog-43`), 16:9 headless (`work\barkley-repro\dialog-169-hl`), 4:3
      ventana (`dialog-43-win`) y 16:9 ventana (`work\horplus\dialog-169`); el diálogo de un
      retrato (Fiel) no está en los savestates. Los controles de menú/stage select/HUD/FMV
      no aplican sin fix (ya cubiertos por el change archivado de widescreen).
- [x] Métrica de continuidad: escaneo de la columna x=256 y de la fila del borde en el área
      segura, antes/después, en JSON. Hecho en `work\barkley-repro\dialog-seam-metrics.json`
      (columna 255–263: luma media 78,4 vs flancos 64,8/71,8 en 4:3; fila 286: dev +91,6 en
      4:3 y +84,9 en 16:9; ambos presentes antes y después del squeeze).
- [x] Confirmar proporciones y SSIM del área 4:3 frente a 4:3 sin caída y bandas laterales
      de gameplay/diálogo no negras. Área 2D 4:3 comprimida ×0,75 contra área segura 16:9:
      diferencia media 2,33/255 y 1.448 px >30 de 130.560 (remuestreo/texto, sin costura
      nueva); bandas laterales de diálogo con escena 3D (ya medido en el change archivado de
      widescreen: `left/right_band_nonblack_fraction ≈ 1,0`).
- [x] Medir fps antes/después. No aplica A/B sin fix; fps de referencia: 4:3 headless 24,8,
      16:9 headless 25,28, 4:3 ventana 20,98.

**Gate**: medición completa del diálogo de dos retratos sin cambios de código pendientes.

## Fase 4 — Documentación y cierre

- [x] Actualizar `docs/widescreen.md`/`docs/es/widescreen.md` si cambia la explicación del
      tratamento de capas 2D. Nota añadida: las líneas que el propio juego dibuja en 4:3
      (haz de luz tras el panel translúcido, tira de borde de 1 px) se conservan igual en el
      área segura 4:3 en 16:9; el squeeze no las corrige ni añade otras.
- [x] Registrar medición y fix en `docs/analysis/07-runtime-nativo.md`. Sección «Líneas del
      diálogo 2D en 16:9 (2026-12-26)» con traza, capturas, métricas y comandos.
- [x] Sincronizar el spec `graphics` y archivar el change (`ancleto specs merge --change
      fix-dialogue-textbox-seams` y archive a
      `aspec/changes/archive/2026-12-26-fix-dialogue-textbox-seams/`).
- [x] Revisar `git status --short` sin contenido del juego ni capturas.

**Gate**: documentación reproducible, spec sincronizado, `git status` limpio de contenido y
change archivado.
