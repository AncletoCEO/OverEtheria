# Tasks: Patrón de cuadros en efectos de transparencia

> Evidencia: captura `Checkered pattern in transparency effect.png` (1920×1032, 16:9) y
> `C:\Users\tendo\OneDrive\barkley\Checkered pattern in transparency effect.png`,
> `C:\Users\tendo\OneDrive\barkley\quick\reports\2026-12-27_15-52-13_f004552\` (F9 del
> usuario, frame 4552) y `C:\Users\tendo\OneDrive\barkley\result\notas.txt`; copia local en
> `work\transparency\user4552\` (ignorada por git).
> Las imágenes y PPM quedan en `work/`; a git van comandos y métricas.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Reproducir y capturar

- [x] **Bloqueante / requisito del usuario**: obtener un savestate + entradas (o una
      grabación `replay.py`) del instante exacto del tutorial y el build. Hecho: reporte F9
      `2026-12-27_15-52-13_f004552` (state frame 4552, `report.state.ps2`,
      `recording.inputs`, `log.txt`, `launcher.ini` con `scale = 6, filter = cas`) en
      `work\transparency\user4552\` y nota `result\notas.txt`.
- [x] Capturar el frame con el brillo rojo reproducible en headless y ventana; guardar
      PPM/PNG y métricas JSON. Hecho: mismos comandos que el usuario (512×447 a 1×; 3072×2682
      a `PS2_SCALE=6`) reproducidos en este equipo con el state del usuario: a 1× liso
      (wide == 43 byte a byte; `PS2_GS=cpu` difiere en 1506 px de bordes), a 6× rejilla de
      puntos rojos período 6 subpíxeles; las capturas reales de ventana del usuario
      (`result\presentado16x9\`) muestran lo mismo (6× sí, 1× y CPU no). Mediciones en
      `work\transparency\user4552\regress\`.
- [x] Registrar controles ya disponibles con ataques de Capítulo 1 a 1× y 3×
      (`work/barkley-repro/ch1atk/`, `work/barkley-repro/scale3-ch1atk/`) para confirmar que
      esos efectos no muestran el mismo damero.

**Gate**: existe una captura determinista del efecto de la captura original (o un
savestate reproducible) y el comando queda documentado. ✅

## Fase 1 — Localizar la causa

- [x] Ejecutar con `PS2_TRACE_DRAWS` en el frame del efecto y extraer del log el path GIF,
      `TEX0`, `TEX1`, `PRIM`/`PRMODE`, `ALPHA`, `PABE`, `DTHE`, `SCANMSK`, `FBP`/`FPSM`/`FBW`
      y el bbox. Hecho (`work\transparency\user4552\trace-4553.log`): el brillo del tutorial
      es el pipeline de texturas renderizadas a escala: ala a `3F00` (128×128 CT32), blur
      `3F00`/`3E00` (`q=0.1`, bilineal), 6 pasadas de 24 tiles de self-feedback `3F00→3F00`
      (`q=2`, `a0 b2 c2 d1`) y composición aditiva a `E00` (`#32024–32047`); `DTHE=0`,
      `SCANMSK=0`, `PABE=0`.
- [x] Trazar el pipeline del halo del ala de Caín: render del ala cada frame a una textura
      `3F00` (128×128 CT32, `FRAME fbp 3F00`), ping-pong `3F00`/`3E00` (bilineal, ~1 texel),
      máscara de alfa volcada con `PS2_DUMP_TEXAT` y composición aditiva tres veces sobre
      `fbp 0` (`#20527–20532`, `a0 b2 c0 d1`). Evidencia en
      `work/transparency/trace-f10799.log`; la máscara de alfa es un trazo suave sin damero.
- [x] Comprobar en la traza si la primitiva usa `DTHE=1`, una textura de alfa en damero,
      `SCANMSK` o un blend `A1/B1` con alfa de destino. Descartado: `DTHE=0`, `SCANMSK=0`,
      `PABE=0` en todas las escenas trazadas; la causa es el muestreo GPU a `PS2_SCALE > 1`
      (capa `k` del subpíxel de destino usada como capa de la textura).
- [x] Capturar el mismo fotograma en PS2/PCSX2 (o referencia del usuario) y comparar el
      área del efecto a resolución de framebuffer. Hecho con la referencia disponible: el
      render a `PS2_SCALE=1` y el rasterizador CPU del mismo estado (el usuario no aportó
      PS2/PCSX2; a 1× su ventana también está limpia); la rejilla sólo aparece en GPU a
      `PS2_SCALE > 1` (2–6×) y no en 4:3 vs 16:9 (43 == wide).
- [x] Reproducir en CPU y GPU (`PS2_GS=cpu`/`gpu`/`both` + `PS2_GS_COMPARE`) y comparar el
      patrón: Fiel 11125 (SSIM 1,00000; 114 px con delta >2, RMSE 0,06) y Caín 10800
      (SSIM 1,00000, RMSE 0,05); en el tutorial, CPU a 1× no tiene rejilla y a 6× el CPU
      ignora la escala.
- [x] Falsar/confirmar cada hipótesis (dither DTHE, stipple del juego, filtrado TEX1, blend)
      en `docs/analysis/07-runtime-nativo.md` con su evidencia. Hecho: sección «Patrón de
      cuadros del tutorial a PS2_SCALE > 1 (2026-12-27)».

**Gate**: una causa confirmada con traza + comparación de referencia. ✅

## Fase 2 — Corregir

- [x] Implementar la corrección medida en `runtime/src/gs/raster.cpp` (CPU) y
      `runtime/src/gs/gpu/gs.wgsl` (GPU) con el mismo comportamiento, sin cambiar otras
      primitivas. Hecho: sólo `gs.wgsl` (`sample()` lee la capa 0; blend/z siguen con `k`);
      `raster.cpp` no cambia porque ignora `PS2_SCALE` (render 1× equivalente).
- [x] Mantener 1× sin regresión y no enmascarar con filtros globales de presentación.
      Hecho: a `PS2_SCALE=1` tutorial, ch1, menú, stages, FMV y diálogo son idénticos byte a
      byte antes/después (`work\transparency\user4552\regress\`).
- [x] Llevar el cambio al fork pineado y regenerar `patches/ps2-native-recomp-sword.patch`;
      verificar `git apply --check` sobre el commit pineado. Hecho: sólo cambia la sección
      `runtime/src/gs/gpu/gs.wgsl` respecto del parche anterior; `git apply --check` exit 0
      en `2635083`; 8/8 tests del runtime en verde.
- [x] Instrumentación de traza: el clon volvió a coincidir con el parche (se quitó el
      volcado `_alpha.pgm` de `dump_texture` y el comentario divergente; no se lleva al
      parche).

**Gate**: con el fix, el patrón desaparece y el parche versionado lo contiene. ✅

## Fase 3 — Verificar

- [x] Matriz determinista del efecto: `PS2_SCALE=1..6` (tutorial, frame 4556): amplitud de
      fase en el glow 73,8 (2×) → 134,3 (6×) antes, 2,0–2,7 después; glow vs captura 1×
      3,1–11,1 antes, 1,0–1,4 después; 4:3 y 16:9 idénticos (43 == wide), presentación/CAS
      descartados con las capturas de ventana del usuario (`presentado16x9/`).
- [x] Regresión en menú principal, selección de etapa, gameplay con HUD, diálogo y FMV:
      mismas capturas que la línea base; a 1× idénticos byte a byte; a 6× menú, stages y FMV
      idénticos (no muestrean texturas renderizadas) y tutorial/ch1 más cerca de la captura
      1× (MAD 6,52 → 5,44 y 5,42 → 4,79).
- [x] Medir fps antes/después y descartar regresión. Hecho: mismos taps por muestra; a 6×
      en el tutorial `fps_fix.py` da 6,29/4,49 y 4,50/4,59 antes/después (ruido; sin cambio
      de coste esperado ni observado).
- [x] Confirmar que el patrón no es un artefacto del filtro de presentación ni del escalado
      de ventana. Hecho: en las capturas de ventana presentada del usuario (`scale=6` con
      `filter=cas`, 4:3 y 16:9) aparece; a `scale=1` y en CPU no; el dump crudo ya lo tiene
      a `PS2_SCALE=6`.

**Gate**: métricas y capturas A/B registradas; sin rejilla en el efecto y sin regresión en
escenas de control. ✅

## Fase 4 — Documentación y cierre

- [x] Documentar la medición, la traza, la causa y el fix con comandos reproducibles en
      `docs/analysis/07-runtime-nativo.md`. Hecho: sección nueva «Patrón de cuadros del
      tutorial a PS2_SCALE > 1 (2026-12-27)».
- [x] Actualizar la documentación de video/widescreen afectada (ES/EN) si cambia algún
      comportamiento observable. No aplica: el modo widescreen/HUD no cambia; el fix es del
      muestreo GPU a `PS2_SCALE > 1` (documentado en el análisis congelado).
- [x] Sincronizar el spec `graphics` y archivar el change. Hecho: requisito «Muestreo de
      texturas sin patrón al escalar (PS2_SCALE > 1)» en `aspec/specs/graphics/spec.md`;
      change en `aspec/changes/archive/2026-12-27-fix-transparency-checker-pattern/`.
- [x] Revisar `git status --short`: sin ISO, ELF, capturas, PPM ni contenido del juego, y
      con `patches/ps2-native-recomp-sword.patch` actualizado.

**Gate**: documentación reproducible, spec sincronizado, `git status` limpio de contenido y
change archivado. ✅
