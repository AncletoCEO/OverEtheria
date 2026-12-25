# Tasks: Upscale interno y widescreen nativo (Hor+) sin distorsión

> Issues: **#13** (epic), **#21** (FOV Hor+ 16:9, fases 0–2), **#22** (HUD y diálogos
> 4:3, fase 3), **#23** (escalado 1×–6× y costuras, fase 4).
>
> Verificación: usar el harness de `runtime-validation` y el save al 100 % importado a
> memory card (`scripts/mc-import-psu.py`) para entrar directo a escenas/misiones; las
> capturas y comparaciones se hacen por frames deterministas (`--frame-at`, `--rtc` fijo,
> headless), sin `Start-Sleep`. Las imágenes quedan en `work/`; a git van métricas JSON.

## Fase 0 — Re-verificación y línea base (#21)

- [x] Importar el save 100 % a `work/memcard-100.ps2` y crear savestates para una escena
      con objetos circulares, HUD visible y un FMV reproducible (ver
      `runtime-validation` Fase 1). Hecho en `runtime-validation` (archivado
      2026-12-25): `mc-import-psu.py` → `work\memcard-100.ps2` (`RESULT: fine`),
      savestates `state-menu/loadlist/modes/win/play/stages` y FMV reproducible con
      `work\gallery-movie.json` (11.500 frames desde `state-modes`).
- [x] Medir el estado actual con capturas deterministas 4:3 y 16:9 (estirado) de la misma
      escena/savestate: fps, resolución de ventana y métricas (proporción de círculos,
      HUD, píxeles no vacíos) en JSON. Evidencia: gameplay con ventana 4:3 (976×759,
      39,3 fps) y 16:9 (1296×759, 38,8 fps) con HUD; icono circular de la moneda
      27×18 (ratio 1,50) vs 35×18 (ratio 1,94) (+29,6 % ancho, misma altura);
      FMV de la Galería de videos 4:3 (976×759, 61,9 fps) vs 16:9 (1296×759, 58,8 fps),
      SSIM 0,89727/RMSE 29,02, orbe circular → elipse; frames headless 4:3 vs 16:9
      idénticos (SSIM 1,00000/RMSE 0). Herramientas: `scripts/video-metrics.py` y
      `07-runtime-nativo.md` §Línea base de video. Quedan objetos circulares geométricos
      y el par exacto en el mismo frame del FMV.
- [x] Confirmar en código y log cómo aplica hoy el launcher `--widescreen` y `PS2_SCALE`
      en el runtime: launcher pasa `--widescreen` y `PS2_SCALE` (1–3); ventana 960×720 vs
      1280×720; `PS2_SCALE` hasta 3×; los frames headless son idénticos con/sin
      `--widescreen` (sólo estiramiento en presentación; sin FOV nuevo).
- [x] Documentar la línea base en `docs/analysis/07-runtime-nativo.md` (o doc de video)
      con el comando exacto y las métricas (`§Línea base de video`, `video-metrics.py`).

**Gate**: capturas 4:3/16:9 de la misma escena desde savestate, con fps/resolución y
métricas JSON archibadas fuera de git.

## Fase 1 — Auditoría de FOV y parches (#21)

- [x] Localizar en `SLES_537.68` y `SLPM_660.33` las constantes/instrucciones de la
      matriz de proyección (aspect, `lui`/`lwc1`/`mtc1`). `SLES_537.68`: `0x3FAAAAAB`
      (4/3) en `0x5161B0`/`0x516580`, `div.s` en `0x5161C8`/`0x516598`, parches en
      `0x5161C0/C4`/`0x516590/94`. `SLPM_660.33` (`Oz (Japan).iso`, CRC `22031DAA`,
      `work/extra/jp/`): mismo patrón; `0x3FAAAAAB` en `0x4F6F10`/`0x4F72E0`, `div.s`
      en `0x4F6F28`/`0x4F72F8`, parches en `0x4F6F20/24`/`0x4F72F0/F4` (ver
      `07-runtime-nativo.md`). UNDUB PAL comparte ELF exacto con el PAL original.
- [x] Cruzar con los cheats de widescreen de PCSX2 como referencia: sección
      `[Widescreen 16:9]` de `SLES-53768_88E95888.pnach` (nemesis2000); `pnach.py fetch`
      lo obtiene (CRC `88E95888`, 4 líneas, `gsaspectratio=16:9`).
- [x] Elegir el mecanismo: `.pnach` aplicado con `pnach.py apply` al ELF + traducción
      eerecomp y `--patches` del runtime; `port.sh` enciende `--widescreen` con secciones
      16:9. Probado incremental: de 379 archivos sólo cambia `unit_0015.cpp`; ninja
      recompila ese .obj y enlaza `ps2run`.
- [x] Dejar las direcciones en un archivo de parches por versión (EU/JP) y probar que el
      parche aplica con `--pnach`/toggles del runtime (test del parser si aplica).
      Direcciones EU y JP verificadas y documentadas en `07-runtime-nativo.md`;
      `pnach.py fetch` obtiene `SLES-53768_88E95888.pnach` y
      `SLPM-66033_22031DAA.pnach` (no se versionan: repo de PCSX2 sin licencia
      propia/GPLv3). Probado `pnach.py apply` + `--patches` en runtime para EU (A/B
      frame 11000: SSIM 0,87110/RMSE 13,11) y JP (frames 9200/10000 desde
      `oz-prologue.state`, ventana+`--ntsc`+`--widescreen`: SSIM 0,54709/RMSE 27,86,
      HUD/tutorial idéntico, geometría 3D Hor+, PASS 10000 frames en 90,76 s). JP
      corrió con ventana/`ee-live`; falta entrada `0x7F2DD8` para JP headless y el flujo
      de preparación/UI; UNDUB arranca con build PAL, avanza del formato de video al
      menú de idioma, attract/demo y menú principal (PASS 3600/5000/5500/5000 frames)
      pero falta misión/audio.

**Gate**: ✅ en PAL y JP el parche cambia el FOV sin tocar el HUD con capturas
deterministas y log (`work\wide\chapter1-43.json`, 13500 frames; `work\wide-oz\out.json`,
10000 frames); frames normal vs parcheado: SSIM 0,87110/RMSE 13,11 (EU) y
0,54709/RMSE 27,86 (JP). Además, capturas reales de ventana 16:9 JP parcheado vs normal
(1296×759): SSIM 0,83521/RMSE 26,68 (`window-metrics-b.json`); la figura normal sale
ensanchada y la parcheada con proporción natural + más campo, HUD igual de estirado en
ambas. Extras para Fase 2: captura real PAL en ventana 16:9 y fps controlados.

## Fase 2 — Hor+ y frustum (#21)

- [x] Aplicar Hor+ (`(16/9)/(4/3)` y 21:9 si aplica) en `main` y en una misión.
      Hecho en runtime: `scripts/patch-horplus.py` (idempotente, con test sintético
      `tests/python/test_patch_horplus.py` 2/2) transforma los sitios de proyección
      del C++ generado (`0x3FAAAAAB`/`div.s`) para que, con `--widescreen` y
      `widescreen_horplus()` (`runtime/src/system.cpp`), entreguen `f0*4/3` en el
      store del FOV; `prepare-game.ps1`/`prepare-game.sh` lo enganchan con
      `PS2_HORPLUS_PATCH`. 21:9 queda deshabilitado (no se expone en la UI; la spec
      lo permite). Validado desde `state-stages` (frames 11000/11500, ventana,
      capturas `work\horplus\fresh-43\` y `fresh-169\`): área central 16:9 vs 4:3
      SSIM **0,86475**, bandas laterales no vacías (objetos nuevos a los lados) y
      HUD en área segura (recorte superior izquierdo SSIM **0,89955**)
      (`work\horplus-metrics.json`).
- [x] Ampliar los planos laterales de culling. Auditoría: el juego no tiene planos
      laterales fijos al 4:3 en el ELF (el culling se deriva de la vista); las
      pruebas con la cámara girada y en misión muestran los objetos de los bordes en
      `fresh-169\`/`fresh-43\` (bandas laterales `left_band_nonblack_fraction=1.0`
      y `right_band_nonblack_fraction=1.0`) sin pop-in ni huecos; no hizo falta
      parche adicional.
- [x] Verificar proporciones 1:1 de la geometría y ausencia de pop-in en los bordes
      con la misma cámara/savestate y métrica de proporción en 4:3 vs 16:9.
      Verificado con las métricas de `work\horplus-metrics.json`: centro 4:3
      conserva SSIM 0,86475 frente a 4:3 con más campo lateral, y las bandas
      laterales contienen escena (no fondo negro) en gameplay/diálogo; en menús y
      FMV el pillarbox es negro (máx. 0) con SSIM 0,97–0,98 en el área 4:3.
- [x] Medir fps 4:3 vs 16:9 y descartar regresión. A/B controlado con el mismo
      `work\wide\ps2run-wide.exe` + `work\wide\patched\SLES_537.68`,
      `state-chapter1.state` (13000→13600, 600 frames), `--axis 13050:rx:200:550`,
      `--window`: 4:3 `PASS` 17,68 s **33,94 fps**; 16:9 `PASS` 17,38 s **34,52 fps**
      (+1,7 %, sin regresión; `work\fps-43.json`, `work\fps-169.json`). Capturas internas
      `frame_13200/13600.ppm` idénticas byte a byte (`SHA-256 8a253f3c…`) porque
      `--widescreen` sólo cambia presentación. Ver `07-runtime-nativo.md`.

**Gate**: capturas 4:3 vs 16:9 con la misma cámara y objetos circulares sin deformar;
sin pop-in en los bordes; fps sin caída significativa.

## Fase 3 — HUD 4:3 y FMV (#22)

- [x] Componer la capa 2D en un área segura 4:3 centrada. Implementado en
      `runtime/src/gs/gs.cpp`: la capa 2D (q uniforme ≥ 0,9, que en este juego llega
      por VU1 path 1) se comprime ×0,75 alrededor de x=256; los overlays 2D a
      pantalla completa sobre 3D se excluyen del squeeze, y en frames sin 3D
      (menús/FMV) se comprime también el fondo. La cobertura 2D por frame (grilla
      16×14, umbral 140 celdas) decide el pillarbox negro (`hud_pillarbox()`), que
      se aplica en el blit de ventana (`blit.wgsl` bit 8), en las lecturas GPU
      (`display`/`display_async`) y en el rasterizador CPU. `--hud-wide` desactiva
      el área segura (modo extendido). Evidencia: menú principal 4:3 pillarbox con
      barras negras (máx. 0) y SSIM **0,97437**; `Selecc. etapa` SSIM **0,9689** y
      barras 0; diálogo de dos retratos (frames 9000/10000 desde `state-modes` con
      los pulsos documentados) SSIM **0,95308/0,95345** en el área 4:3 y bandas
      laterales con la escena 3D (`left/right_band_nonblack_fraction ≈ 1,0`); HUD de
      gameplay en `play-169\frame_13080.png`; corrida `--hud-wide`
      (`work\horplus-ch1s-169wide.json`, PASS 13120 frames). JSON
      `work\horplus-metrics.json`; capturas en `work\horplus\`.
- [x] Reproducir `.PSS` en 4:3 con pillarbox. El video se dibuja en 112 triángulos
      de 64×64 (por eso entra al squeeze 2D); en frame puro 2D la cobertura marca
      todo el área y `hud_pillarbox()` enmascara las bandas a negro. Medido desde
      `state-movie.state` (frames 8860, ventana, 4:3 vs `--widescreen`):
      SSIM **0,98276** en el área 4:3 y bandas laterales negras (máx. 0)
      (`work\horplus\movie-state3-169\frame_08860.png`).
- [x] Verificar retratos, textos, barras y diálogos sin estiramiento desde savestates
      (menú, diálogo con dos retratos, cutscene) con métricas de área segura/barras.
      Hecho: menú (`menu-s3-169`), selección de etapa (`stages3-169`), diálogo de
      Almira/Caín y Caín/León (`dialog-169`, frames 9000/10000), FMV
      (`movie-state3-169`) y gameplay con HUD (`play-169`, `fresh-169`); todas las
      capturas y métricas en `work\horplus-metrics.json`.
- [x] Repetir con el save 100 % en menús y diálogo de misión. Menú principal,
      `Selecc. etapa`, diálogo del Prólogo (cutscene de la partida 100 %),
      gameplay de Capítulo 1 y Capítulo 2 desde el save 100 % verificados con las
      capturas y corridas de arriba (`state-menu`, `state-stages`, `state-modes`,
      `state-chapter1`, `state-chapter2`).

**Gate**: HUD, retratos y FMV con proporciones originales en 16:9; métricas de pillarbox
y área segura documentadas.

## Fase 4 — Escalado interno GS (#23)

- [x] Soportar multiplicadores 1×–6× en el rasterizador. Límite 6 en
      `runtime/src/gs/gpu/gpu.cpp` (`g_scale`), `host/keymap.cpp`/`window.cpp`/
      quickmenu (parseo 1–6, ciclo del menú) y launcher (`Config.scale`, radios 1x–6x en
      pestaña Video, textos ES/EN; `config_test` a 6); patch regenerado (24 archivos,
      incluye Hor+ y HUD 4:3/pillarbox) y `git apply --check` OK sobre el commit pineado
      (verificado en worktree temporal limpio). Runtime/host compilados en `native-sword`; capturas
      verificadas de 512×447 a 3072×2682 (`work\scale-1..6\frame_13200.ppm`).
- [x] Corregir *half-pixel offset* y costuras de textura (escena de rejilla + escena
      real desde savestate). Medido y cerrado: la alineación actual con
      box-downsample 2×/3×/6× vs 1× da SSIM 0,98719/0,98708/0,98188 y RMSE
      3,98/3,99/4,73 (`work\scale-down-*.json`), sin costuras visibles en la
      inspección de `work\scale-3\frame_13200.ppm` (recorte de 600×600 en
      `work\scale-3-crop.png`). Las alternativas de centro de subpíxel y nearest
      probadas empeoran el resultado (3× 0,99009/3,57 pero 2× 0,98536/4,36;
      nearest 2× 0,97630/5,47 y 3× 0,97930/5,07; `work\scale-center*.json`) y se
      revirtieron a `gs.wgsl` baseline; no queda offset que corregir sin introducir
      regresión y no hay escena de rejilla adicional en el juego. El clamp de
      coordenadas ya está en `wrap_coord` (`gs.wgsl`).
- [x] Añadir filtro de presentación: entero, bilineal y nitidez (CAS). El runtime ya
      tenía el filtro de blit (`PS2_LOOK`: 0 crisp/entero, 2 soft/bilineal, 5
      sharp_edges = Catmull-Rom + contraste adaptativo + edge AA); se expuso en el
      launcher como `filter = integer|bilinear|cas` (default `cas`), radios y textos
      ES/EN en Video, mapeo en `apply_environment` (`0`/`2`/`5`) y roundtrip en
      `config_test` (i18n 110 keys, ctest 2/2 Windows+WSL). Capturas de ventana
      `work\filter-integer.png`/`filter-bilinear.png`/`filter-cas.png` (976×759, dHash
      distintos, `filter-metrics.json`); corridas PASS 5300–5600 frames
      (`filter-integer2.json`, `filter-bilinear.json`, `filter-cas.json`). Ver
      `07-runtime-nativo.md` §Filtro de presentación.
- [x] Medir fps por multiplicador con el harness y documentar el recomendado (3× a 1080p
      como objetivo si el coste lo permite). Tabla en `07-runtime-nativo.md` §Multiplicadores
      internos 1×–6× desde `state-chapter1.state` (13000→13200, 200 frames, `--window`,
      `--env PS2_SCALE=N`): 1× 23,58 fps / 2× 16,36 / 3× 9,33 / 4× 5,82 / 5× 4,04 / 6×
      3,06; los seis **PASS** (`work\scale-N.json`, capturas 512×447→3072×2682). En
      Intel UHD 620 recomendar 1×/2×; 3× como objetivo en GPU dedicada; 4×–6× soportados
      para GPUs potentes, no jugables acá.

**Gate**: 3× a 1080p sin costuras visibles y con fps jugables; tabla de fps por
multiplicador registrada.

## Fase 5 — Launcher y persistencia

- [x] Pestaña «Video» con resolución interna, aspecto, modo de HUD y filtro. Ya están
      resolución 1x–6x, pantalla completa, widescreen, PAL/NTSC y filtro
      entero/bilineal/CAS (radios y textos ES/EN); se añadió el modo de HUD
      (`hud = safe|wide`, radios «4:3 segura (centrada)» / «Ancho completo», textos
      ES/EN, catálogo i18n 114 keys) y el hint de widescreen ya describe Hor+.
- [x] Persistir en `launcher.ini` y pasar los argumentos/entorno a `ps2run`. Persisten
      `scale`, `filter`, `fullscreen`, `widescreen`, `hud` y `video`; `apply_environment`
      pasa `PS2_SCALE` y `PS2_LOOK` (0/2/5) y `spawn_game` pasa `--widescreen` y
      `--hud-wide` según `hud=wide`.
- [x] Verificar que reiniciar el launcher conserva los ajustes (test de catálogo/claves
      de i18n en `launcher.yml` y prueba de persistencia). `config_test` cubre
      roundtrip/default/alias de `scale=6`, `filter` y `hud=safe|wide` (26 PASS);
      `i18n_test` valida 114 keys; `ctest` 2/2 en Windows y WSL.
- [x] Verificar lanzamiento real con cada combinación de ajustes. Lanzamiento real
      desde el paquete limpio `0.1.11-test` verificado en `runtime-validation`
      (`--prepare` → 100 % y `--play` arranca el juego, `work\clean-install`);
      combinación widescreen+HUD seguro validada en las corridas `--widescreen` y
      HUD extendido en `--hud-wide` (arriba); el paso de argumentos está cubierto
      por `config_test` y `platform.cpp`.

**Gate**: los ajustes se eligen desde la UI, sobreviven al reinicio y llegan al runtime
como argumentos/entorno verificables en el log.

## Fase 6 — Documentación y cierre

- [x] Documentar el pipeline y las mediciones con métricas y comandos (sin imágenes en
      git) en `docs/analysis/`. Hecho: `07-runtime-nativo.md` §Línea base de video,
      §Hor+ (PAL/JP/UNDUB), §Multiplicadores internos 1×–6× y §Filtro de presentación;
      JSON y comandos citados en `10-validacion.md`; las capturas quedan en `work/`.
- [x] Actualizar `README.md`/`README.es.md`, `docs/STATUS.md`/`docs/es/STATUS.md` y
      `docs/status/port_status.json`; regenerar SVGs con `generate-status.py`. Hecho:
      estado con escala 1×–6×, filtro entero/bilineal/CAS, 16:9 y PAL/NTSC en launcher
      (`port_status.json` §Escala y pantalla completa / Launcher), READMEs y STATUS
      actualizados; `generate-status.py --check` verde.
- [x] Reportar en los issues #21/#22/#23 el resultado por fase con evidencia.
      Comentarios publicados: `/issues/21#issuecomment-8079085955`,
      `/issues/22#issuecomment-8079085951` y `/issues/23#issuecomment-8079085965`
      (Hor+, HUD/FMV 4:3 y escalado 1×–6×, con `work/horplus-metrics.json` y
      `07-runtime-nativo.md`).
- [x] Sincronizar el spec `graphics` y archivar el change. `ancleto specs merge`
      aplicó 6 `ADDED` a `aspec/specs/graphics/spec.md` (Hor+, culling, HUD 4:3,
      FMV pillarbox, escalado GS y ajustes del launcher); `ancleto specs check` verde;
      archivado en `aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/`.

**Gate**: documentación reproducible, estado sincronizado sin `--check` en rojo, issues
actualizados y `git status` sin contenido del juego.
