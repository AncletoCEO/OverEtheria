# Tasks: HUD 2D duplicado en 16:9 con área segura 4:3

> Evidencia: `hud 2d duplicate when 4：3 hub in 16：9 windows.png` y
> `hud dupluicated in 16＞9 with 4＞3 hud.png` en `C:\Users\tendo\OneDrive\barkley\`;
> referencias deterministas en `work/horplus/play-169/frame_13080.png` vs
> `play-43/frame_13080.png`, `work/barkley-repro/gpu-ch1.png` vs `cpu-ch1.png` y
> `wide-ch1.png`.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2); no hay herramienta E2E
> web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Reproducir y medir

- [x] Correr headless con `scripts/run-scenario.py` desde `work/state-chapter1.state`
      (frame 13080), `work/state-aventura.state` (6905) y `work/state-chapter2.state`
      (13000): 4:3 vs `--widescreen` y `--hud-wide`, CPU y GPU; guardar PPM en `work/` y JSON
      de métricas. Hecho: 18 corridas antes y 18 después en `work\hudfix\{before,after}\`
      (ch1 13080, av 6905, ch2 13060; 3 modos × GPU/CPU), todas PASS; en headless hacen
      falta `--env PS2_EE_LIVE=1 --env PS2_VU_LIVE=1` (si no, `missing code` al cargar el
      savestate). La arena (av) a 6905 es transitoria: el savestate se cargó en 4:3 y sus
      framebuffers alimentan la copia de pantalla durante los primeros frames (media del
      escudo 4:3 163,0 → 60,0 → 42,5 → 39,4 → 38,7 → 38,6 en 6901–6912); se añadieron
      capturas estables a 6920 en GPU y CPU (antes/después, 4:3 y `--hud-wide`).
- [x] Registrar en JSON la métrica del fantasma: recorte del HUD 16:9 comparado con la
      referencia 4:3 y con una copia a escala 0,75 alrededor del centro; documentar el
      umbral que decide (hoy el fantasma existe en `play-169` y no en `play-43`/`wide`).
      Hecho: `scripts/hud-ghost-metrics.py` (NCC de magnitudes de borde entre el frame y la
      referencia 4:3 comprimida `hud_scale·0,75` alrededor de x=256 sobre el footprint del
      fantasma, fuera de la máscara nítida dilatada; umbral 0,20 sobre el máximo de los
      recortes `top` 8,8–430,130 y `bottom` 8,356–430,446). JSON en
      `work\hudfix\ghost-{ch1,ch2}-{gpu,cpu}.json`, `ghost-av-{gpu,cpu}.json`,
      `ghost-av-6905-gpu.json`, `ghost-dialog-gpu.json`. Ch1: `play-43`/`wide-ch1`
      −0,0511; `play-169`/`gpu-ch1`/`cpu-ch1`/antes 0,3592; después −0,0095 (GPU y CPU).
      Ch2: antes 0,5509, después 0,1235, 4:3/wide 0,0322. Arena 6920: antes 0,5361,
      después 0,0815 (GPU y CPU). Diálogo 10000 (recorte `dialog`): antes 0,1692, después
      0,0647 (los paneles anchos hacen que el fantasma se solape; sin cruzar 0,20).
- [x] Confirmar con `PS2_TRACE_DRAWS` (path, `q`, `TEX0`, `TBP`, bbox) qué primitivas `q=2`
      y tiles de pantalla producen la segunda compresión. Hecho: `work\hudfix\trace-ch1-169.log`
      (frames 13079–13080, `PS2_TRACE_DISPLAY=1`): DISPFB1/2 alternan 0x1000/0x1070 → TBP
      0/`E00`; `#20166–20181` + `#20182–20189` (24 prims, prim 5, path 1, `q=2`, `TEX0 tbp 0`
      CT32 512×512, destino `fbp E00`, box 0,0–512,458) son la copia a pantalla completa del
      display buffer (frame anterior, HUD a ×0,75) que `squeeze_2d` comprime otra vez;
      `#84–85` y `#20194–20219` (`tbp E00`) reducen el frame actual al buffer de brillo
      `3F00`, que `#20380–20403` redibuja a pantalla completa. Mismo patrón en av
      (`trace-av.log`), ch2 (`trace-ch2.log`) y diálogo (`trace-dialog.log` existente).

**Gate**: capturas deterministas y métrica del fantasma antes/después disponibles, con
comandos reproducibles. ✅

## Fase 1 — Validar el guard de copias de framebuffer

- [x] Auditar `reads_framebuffer(s)` del clon local
      (`tools/ps2-native-recomp/runtime/src/gs/gs.cpp`, candidato del 2026-12-26 17:38):
      comprobar que exige TME, `PSMCT32`, `TW/TH >= 512` y `TBP` de `DISPFB0/1`, y cubrir
      también el segundo circuito/ámbito si la traza lo pide. Hecho: el candidato comprobaba
      TME sobre `s.prim` en vez del atributo efectivo (PRIM o PRMODE según PRMODECONT); se
      corrigió para calcular `attr` primero y exigir `attr & 0x10`. Cubre DISPFB1 y DISPFB2
      (`g_dispfb[0]`/`[1]`) con `(dispfb & 0x1FF) * 32` = TBP; la traza confirma que los dos
      circuitos se usan (0 y E00) y que no aparece otro ámbito (PSMCT16 no se usa para las
      copias).
- [x] Aplicar el candidato en una corrida determinista de `state-chapter1` y comprobar que el
      HUD se dibuja una sola vez (sin copia a 0,5625) y que la cobertura 2D/pillarbox no
      cambia (`hud_pillarbox`, menú, stage select, FMV, diálogo). Hecho: `ghost-ch1-gpu/cpu.json`
      0,3592 → −0,0095 (sin copia a 0,5625); 4:3 y `--hud-wide` idénticos byte a byte
      antes/después; menú, stage select y FMV 16:9 idénticos byte a byte antes/después
      (0,99979 / 0,99316 / 0,99901–0,99902 SSIM del área 4:3, bandas negras máx. 0); en el
      diálogo desaparece el fantasma (diff 4,66 de media) y el área 4:3 mantiene SSIM
      0,95056 GPU / 0,95063 CPU (línea base 0,953).
- [x] Probar el candidato en `state-aventura` y `state-chapter2` y con `--hud-wide` como
      control (sin cambios). Hecho: ch2 0,5509 → 0,1235; av estable 6920 0,5361 → 0,0815
      (GPU y CPU); `--hud-wide` idéntico antes/después (SHA-256) en las tres escenas y ambos
      backends; av 6905 documentado como transitorio del savestate 4:3 (sin fantasma 0,5625
      en ninguno de los dos builds).
- [x] Buscar falsos positivos: texturas 512×512 que no sean copia de pantalla y escenas con
      texturas CT32 grandes; ajustar el predicado si aparece alguno. Hecho: barrido de las
      trazas de ch1, av, ch2, menú, stage select, FMV y diálogo; todos los `PSMCT32`
      ≥512×512 con TME son TBP 0/E00 (DISPFB). Menú y stage select no tienen ninguno; el FMV
      usa una CT32 512×512 en `tbp 3200` (textura del vídeo) que no coincide con DISPFB y no
      se excluye; el `3F00` es 128×128 y no entra por dimensiones. Sin falsos positivos; sólo
      se ajustó el TME al atributo efectivo.

**Gate**: el guard está justificado por traza, elimina el fantasma en las tres escenas y
no rompe cobertura/pillarbox/`--hud-wide`. ✅

## Fase 2 — Corregir y llevar al parche

- [x] Integrar el fix en `runtime/src/gs/gs.cpp`/`gs.hpp` (y en el cargador de parches si
      aplica) con el comentario actualizado del criterio. Hecho: `reads_framebuffer(s)` +
      guard en `kick()` dentro de `ps2::hud_safe_area()`, con comentario del criterio
      (DISPFB1/2, CT32 512×512, TME); `gs.hpp` no necesita cambios.
- [x] Reconciliar el clon local con el patch versionado y regenerar
      `patches/ps2-native-recomp-sword.patch`; verificar `git apply --check` sobre el commit
      pineado y `scripts/port.sh`/build reproducible. Hecho: patch regenerado en un worktree
      limpio del commit `2635083` a partir del parche vigente + el diff de `gs.cpp` (27
      archivos); `git apply --check` exit 0; el worktree parcheado configura y compila
      `ps2runtime` + tests con Ninja; `scripts/port.sh sword games/sword/disc.iso
      --native-only --no-explore` corrió de punta a punta (exit 0, 242 s,
      `work\hudfix\port-verify.log`) y el `ps2run.exe` reconstruido da el frame 13080
      idéntico byte a byte (métrica −0,0095) al build previo (el clon conserva además el
      cambio `_alpha.pgm` de `fix-transparency-checker-pattern`, fuera de este parche).
- [x] Recompilar runtime/host y ejecutar los tests existentes del runtime (`ctest` /
      `runtime-tests`) sin fallos. Hecho: 8 tests del CI compilados desde el worktree
      parcheado y en verde (`ps2spu2test`, `ps2disctest`, `ps2vuregtest`, `ps2savetest`,
      `ps2thbasetest`, `ps2sifcmdtest`, `ps2iopboundstest`, `ps2discinputtest`); log en
      `work\hudfix\runtime-tests\`.

**Gate**: el fix está en el parche versionado, aplica limpio y compila sin errores. ✅

## Fase 3 — Verificar

- [x] Matriz de verificación: 4:3 vs 16:9 seguro vs `--hud-wide` en `state-chapter1`,
      `state-aventura`, `state-chapter2`, menú principal, stage select, diálogo de dos
      retratos y FMV; CPU y GPU. Hecho: 7 escenas × 3 modos × 2 backends en `work\hudfix\after\`
      (gameplay también en `before\`); diálogo desde `work\reports\2026-12-26_21-54-35_f009500\report.state`
      (frame 9500) a 10000 con los pulsos 9520/9660/9800/9940; todas PASS.
- [x] Confirmar que menú/stage select/FMV mantienen bandas negras (máximo 0) y SSIM en el
      área 4:3 dentro de la línea base. Hecho: `work\hudfix\regression-metrics.json`: bandas
      máx. 0 y fracción no negra 0,0; SSIM del área 4:3 (vs 4:3 comprimido ×0,75) 0,99979 /
      0,99316 / 0,99901–0,99902 (GPU y CPU), por encima de la línea base del change de
      widescreen (0,97437 / 0,96890 / 0,98276 con el método anterior).
- [x] Medir fps antes/después y descartar regresión. Hecho: `fps_before_after` en
      `work\hudfix\regression-metrics.json`; diferencias dentro del ruido entre corridas
      cortas (ch1 16:9 GPU 12,33 → 11,81; ch2 16:9 GPU 10,95 → 11,27; av 6920 GPU 5,68 →
      5,36; CPU ±8 %); el guard sólo añade una comprobación por primitiva 2D.
- [x] Verificar que el HUD conserva proporciones 4:3 y no aparecen huecos ni bandas nuevas
      en las laterales de gameplay. Hecho: runs de tinta del texto `TIEMPO` 4:3 `[24..155]`
      → 16:9 `[82..180]` (×0,75 exacto); bandas laterales de gameplay con fracción no negra
      1,0 (escena 3D) en ch1/av/ch2; `--hud-wide` y 4:3 idénticos byte a byte antes/después.

**Gate**: métricas y capturas A/B sin fantasma, sin regresión de pillarbox/proporciones/fps. ✅

## Fase 4 — Documentación y cierre

- [x] Actualizar `docs/widescreen.md` y `docs/es/widescreen.md` si cambia la explicación del
      squeeze/copias de framebuffer. Hecho: punto «Frame-buffer copies»/«Copias del
      framebuffer» con el criterio (DISPFB1/2, `PSMCT32` 512×512) y el chequeo de duplicado
      con `scripts/hud-ghost-metrics.py` (umbral 0,20).
- [x] Registrar la medición y el fix en `docs/analysis/07-runtime-nativo.md`. Hecho:
      sección «HUD 2D duplicado en 16:9 con área segura 4:3 (2026-12-27)» con traza, guard,
      tabla de traza/fantasma, transitorio de av 6905, regresión, fps, parche, tests y
      comandos reproducibles.
- [x] Sincronizar el spec `graphics` y archivar el change. Hecho: requisito «HUD sin
      duplicados en área segura 4:3» añadido a `aspec/specs/graphics/spec.md`; change movido
      a `aspec/changes/archive/2026-12-27-fix-hud-duplicated-safe-area/`.
- [x] Revisar `git status --short`: sin contenido del juego ni capturas; parche actualizado.
      Hecho: sólo cambios de repo (aspec, docs, `patches/ps2-native-recomp-sword.patch` y
      `scripts/hud-ghost-metrics.py`); capturas, PPM, trazas y worktrees quedan en `work/`
      (ignorado).

**Gate**: documentación reproducible, spec sincronizado, `git status` limpio de contenido y
change archivado.
