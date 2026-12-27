# Tasks: FPS del HUD a ancho completo — batching de las pasadas de feedback 2D

> Evidencia: `work/hudfix/bench-detail-{safe,wide}.log` (frame 9996, `PS2_GPU_BENCH=497,2`),
> `work/hudfix/breaks-{safe,wide}.log` y `breaks-ch1-{safe,wide}.log` (`PS2_BATCH_LOG`),
> `work/hudfix/scale{2,3}-dialog-{safe,wide}.json`, `work/hudfix/scale3-ch1-{safe,wide}.json`,
> `work/barkley-repro/trace-dialog.log` (frame 9999, pasadas `0x3F00`).
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Línea base y causa (hecha)

- [x] Medir el coste de chip y los cortes de batch del diálogo (frames 9500 → 9997 desde
      `work/reports/2026-12-26_21-54-35_f009500/report.state`) en safe vs `--hud-wide` con
      `PS2_GPU_BENCH=497,2` y `PS2_BATCH_LOG=1`, y los fps de pared a 1×/2×/3×; gameplay
      (`state-chapter1` 13000 → 13120) como control. Hecho: chip 16,81 → 18,84 ms (+12 %),
      `raster` 97 → 166, `snapshot` 48 → 117, batches 104 → 173, `drawn-under` 47 → 116
      (también en gameplay: 84 → 153 batches, 47 → 116); fps 1× ~igual, 2× 11,75 → 11,04,
      3× 7,88 → 7,06; gameplay 3× 10,16 → 9,66. Comandos y logs en `work/hudfix/`.
- [x] Trazar y localizar las primitivas responsables. Hecho: las pasadas de blur/glow
      `0x3F00`→`0x3F00` (`TEX0 tbp 3F00 128x128`, `FRAME fbp 3F00 fbw 2`, `q=2`, prim 5,
      24 tiles de ~32×42 px, `ALPHA a0 b2 c2 d1 fix 80`; `#14130–…` en
      `trace-dialog.log`) y las copias `q=0.1` `3E00`→`3F00`; cada tile dispara
      `emit_all()` + `snapshot` por `drawn_under` (`written(tex)` + `shares_frame`). El
      squeeze 2D de safe mueve/recorta esos quads (23–24 px en x≈65–127) y deja menos
      shapes: problema de correctitud aparte (`hud-wide-offscreen-squeeze`).
- [x] Descartar la música como causa independiente: el `tempo` del `SoundPipe`
      (`host/stretch.hpp`, `window.cpp`) sigue la velocidad real del juego; fps < tiempo
      real ⇒ música más lenta.

**Gate**: línea base de chip/batches/fps y causa localizada con traza y JSON reproducibles. ✅

## Fase 1 — Diseñar y validar el predicado

- [x] Definir y documentar el predicado de «pase 2D self-feedback en buffer offscreen
      chico» (texturado, `shares_frame`, textura ≤128×128, framebuffer `FBW ≤ 2`) y
      comprobar en las trazas de diálogo (9999–10001), gameplay (13079–13080), menú,
      stage select y FMV que marca sólo los pases `0x3F00`/`0x3E00` y ningún pase de
      pantalla. Hecho: `kFlagFeedback = 1 << 16` en `make_setup` (TME, `w[12..14] == w[1..3]`,
      `w[2] ≤ 2`, `tw/th ≤ 7`); barrido de trazas (`work/hudfix/trace-*.log`): sólo los 36
      grupos `fbp 3F00 fbw 2 psm 00 128x128 tbp 3F00` del diálogo, 12 de ch1, 24 de aventura y
      12 de ch2; 0 en menú, stages y FMV.
- [x] Prototipar en el clon local (`runtime/src/gs/gpu/gpu.cpp`): bit en `Setup.flags` +
      saltear el `emit_all()` por `drawn_under` para ese predicado, dejando que los tiles
      compartan batch y que `snapshot_batch()` haga un solo snapshot de pre-pasada. Medir con
      `PS2_BATCH_LOG=1` y `PS2_GPU_BENCH=497,2`. Hecho: un batch por pasada (24 shapes; la
      pasada siguiente se detecta porque sus triángulos pisan píxeles de la anterior —
      `paints_under`, SAT entre triángulos). Frame 9997 wide: 166 → 56 runs, `drawn-under`
      116 → 0, `feedback` 6 (122 shapes); bench wide 166 → 56 `raster`, 117 → 7 `snapshot`,
      402 → 182 comandos, `everything` 18,93 → 17,80 ms (safe 17,25 → 16,77 ms). Logs en
      `work/feedback-batch/after/`.
- [x] Verificar la imagen del prototipo: capturas 4:3 y 16:9 `--hud-wide` antes/después en
      diálogo (10000), gameplay (13080), menú (4920), stage select (7340) y FMV (8860) con
      SSIM/RMSE y revisión del blur. Hecho (`work/feedback-batch/captures-compare.txt`): todo
      byte a byte idéntico salvo el glow del diálogo en 4:3 y wide (301 px, máx ±2 LSB,
      PSNR 80,5, bbox 215,0-296,446); safe, ch1, menú, stages y FMV sin diferencias. El
      experimento de juntar las 6 pasadas en un batch sí se veía (8161 px, máx 35), así que
      la frontera por pasada es necesaria.
- [x] Confirmar que `drawn_under` sigue igual para el resto de los pases y que el setup de
      los tiles de la pasada no cambia en medio del batch (`b.key` estable). Hecho: en
      diálogo/ch1 los cortes `drawn-under` restantes eran todos de las pasadas `0x3F00`
      (0 tras el cambio); 6 batches de 24 shapes por frame confirman setup/clave estables;
      `feedback` sólo dispara al entrar/salir de un batch marcado.

**Gate**: prototipo que compila, reduce `drawn-under`/`raster`/`snapshot` en wide y no
introduce cambios visibles en el blur ni en otras escenas. ✅

## Fase 2 — Implementar y llevar al parche

- [x] Implementar el cambio final en `runtime/src/gs/gpu/gpu.cpp` (y `gs.wgsl`/`gpu.hpp`
      sólo si hace falta) con el comentario del criterio y el bit coordinado con
      `graphics-upscale-fmv-hud`. Hecho: `kFlagFeedback = 1u << 16` (bit 16; el siguiente
      libre es el 17 para el upscale), `triangle_overlap`/`paints_under`, `batch.feedback` y
      `kWhyFeedback`; `gs.wgsl`/`gpu.hpp` sin cambios (el shader ignora el bit).
- [x] Recompilar runtime/host y correr los tests del runtime de CI (`ps2spu2test`,
      `ps2disctest`, `ps2vuregtest`, `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`,
      `ps2iopboundstest`, `ps2discinputtest`) y `scripts/port.sh --native-only --no-explore`.
      Hecho: 8/8 tests en verde (`build/runtime-tests`); `port.sh sword ... --native-only
      --no-explore` exit 0 (`work/feedback-batch/port-sh.log`).
- [x] Regenerar `patches/ps2-native-recomp-sword.patch` desde el commit pineado `2635083`
      y verificar `git apply --check` limpio. Hecho: sólo cambia la sección de
      `runtime/src/gs/gpu/gpu.cpp` respecto del parche anterior; `git apply --check` exit 0
      sobre un worktree limpio en `2635083` (27 archivos, gs.cpp idéntico al parche previo).

**Gate**: fix en el parche versionado, aplica limpio, compila y tests en verde. ✅

## Fase 3 — Verificar

- [x] Medir chip y batches antes/después: `PS2_GPU_BENCH=497,2` (objetivo: `raster`
      166 → ~97, `snapshot` 117 → ~48, chip 18,84 → ~17,5 ms a 1×) y `PS2_BATCH_LOG=1`
      (`drawn-under` 116 → ~47, batches 173 → ~104) en el frame 9996 y en gameplay 13080.
      Hecho (`work/feedback-batch/`, build final): comandos 402 → 182, `raster` 166 → 56,
      `snapshot` 117 → 7 (safe 264 → 182, 97 → 56, 48 → 7); `everything` wide 18,93 → 17,65
      ms y safe 17,25–17,53 → 17,31 ms (brecha wide−safe 1,7–2,5 → 0,3–1,0 ms; a 3× en
      corridas únicas 14,4 → 4,0 ms); `snapshot only` wide 1,49–1,71 → 0,94 ms. Batch log:
      diálogo 9997 wide 166 → 56 runs, `drawn-under` 116 (145 shapes) → 0, `feedback` 6
      (122 shapes), safe 97 → 56 (47 → 0, 92); gameplay 13080 wide 153 → 43 (116 → 0, 122),
      safe 84 → 43 (47 → 0, 92). Ruido de la iGPU entre corridas: ±5–10 % en `everything`.
- [x] Medir fps de pared a 1×/2×/3× en el diálogo (9500 → 9997) y gameplay 3× (13000 →
      13120): 3× diálogo 7,06 → ≥7,4–7,5 fps, 2× y 1× sin regresión; registrar que el resto
      de la brecha (~0,86 ms a 1×) es el fill 2D intrínseco (+25 % de área). Hecho (A/B en
      la misma sesión, `work/feedback-batch/{before,after}/ab-*`): 1× wide/safe 36,60/37,79
      → 36,30/35,99 s; 2× 42,49/40,83 → 41,67/41,69 s (brecha 4,1 % → 0 %); 3× 72,79/68,15
      → 72,06/66,22 s (brecha 6,8 % → 8,8 %: los dos modos bajan ~1–3 % dentro del ruido,
      el 3× sigue mayormente atado al fill 2D +25 %, ~8 ms); gameplay 3× 12,28/11,45 →
      12,30/12,05 s. El 3× de pared no mejora fuera de ±2–3 % aunque el bench de chip sí
      baja; queda documentado como límite medido.
- [x] Regresión de imagen y modos: 4:3 safe, `--hud-wide`, menú, stage select, FMV, diálogo
      y gameplay (hashes/SSIM/RMSE); `PS2_GS=cpu` sin cambios; sin `missing code`; log de
      audio sin cambios de comportamiento. Hecho (`work/feedback-batch/captures-compare.txt`):
      5 escenas × 3 modos; byte a byte idénticos salvo el glow del diálogo en 4:3 y wide
      (301 px, máx ±2 LSB, PSNR 80,5). `PS2_GS=cpu` PASS (captura en
      `work/feedback-batch/after/cpu-dialog-wide/`); 0 `missing code` en todas las corridas;
      audio sin tocar (sólo `gpu.cpp`).

**Gate**: métricas A/B reproducibles, sin regresión de imagen/modos y con el techo de
ganancia documentado. ✅

## Fase 4 — Documentación y cierre

- [x] Registrar la medición y el fix en `docs/analysis/07-runtime-nativo.md` (sección nueva
      con comandos `PS2_GPU_BENCH`/`PS2_BATCH_LOG` y tablas antes/después). Hecho:
      `### HUD a ancho completo: blur 2D en batch (2026-12-27)`.
- [x] Actualizar `docs/widescreen.md` y `docs/es/widescreen.md` con la nota de coste del
      modo ancho completo si cambia. Hecho: viñeta de «Full-width mode» / «Modo ancho
      completo» (+25 % de píxeles 2D, ~1 ms/frame más de chip, enlace a la sección).
- [x] Sincronizar el spec `graphics` y archivar el change. Hecho: requisito «Pasadas 2D de
      feedback en un solo batch» añadido a `aspec/specs/graphics/spec.md`; change movido a
      `aspec/changes/archive/2026-12-27-fix-hud-wide-feedback-batching/`.
- [x] Revisar `git status --short`: sin contenido del juego ni capturas; parche actualizado.
      Hecho: sólo `patches/ps2-native-recomp-sword.patch` (cambio), docs y `aspec/`
      (sin ISO, capturas ni `work/`).

**Gate**: documentación reproducible, spec sincronizado, `git status` limpio de contenido y
change archivado.
