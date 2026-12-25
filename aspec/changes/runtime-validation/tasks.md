# Tasks: Validación robusta del runtime y del juego

> Change `runtime-validation`. Los gates separan lo que corre sin contenido del juego
> (CI público) de lo que necesita el ISO/save del usuario (opt-in local, en `work/`).

## Fase 0 — Inventario y línea base

- [x] Compilar y correr los targets unitarios del runtime pineado (`ps2vuregtest`,
      `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`, `ps2iopboundstest`,
      `ps2discinputtest`) y registrar resultado y tiempos en
      `docs/analysis/10-validacion.md` (6/6 en verde, 0,3–2,9 s cada uno).
- [x] Correr `scripts/autotests.py --list` y registrar la suite: 55 tests (el Python
      embebido de `tools/python` no agrega el script dir al `sys.path`; usar el Python
      del sistema).
- [x] Correr `scripts/test_memcard.py --checker-only` y anotar los casos: 8/8 pasan y no
      dependen de ventana/Windows.
- [x] Escribir en `docs/analysis/10-validacion.md` la matriz actual: qué se prueba, cómo,
      y dónde la confianza es manual.
- [x] Correr un subconjunto de `ps2autotests` (`cpu-ee-alu`, `dma-dmac-cpcond`) con el
      runtime y registrar PASS/DIFF/HANG/FAIL: ambos **PASS** (787/787 líneas en 64,4 s y
      8/8 en 23,1 s; sin syscalls ni warnings), con `ninja/clang/cmake` en el `PATH` y
      Python del sistema; comandos en `10-validacion.md`.
- [x] Ampliar el subconjunto con `cpu-ee-fpu-arithmetic` (293/293 líneas, 35,0 s),
      `cpu-ee-muldiv` (498/498, 30,9 s), `dma-dmac-tagintr` (10/10, 28,9 s) y
      `memory-ee-default` (13/13, 26,6 s): 6 de 55 tests en PASS, 0 DIFF/HANG/FAIL
      (208 s acumulados).
- [x] Correr las 8 suites `kernel-ee-thread-*` (`delete`, `exit`, `resume`, `sleep`,
      `stat`, `suspend`, `terminate`, `wakeup`): todas **PASS** (4–23 líneas, 0 frames,
      22,5–24,9 s; 187,8 s acumulados); en total 14 de 55 tests PASS, 0 DIFF/HANG/FAIL
      (397 s); quedan 41 suites pendientes.
- [x] Correr las 7 suites `vu-*`: **6 PASS** (`vu/games/triace` 5/5, `vu/lower/branch`
      4/4, `vu/lower/fdivdelay` 350/350, `vu/lower/integer` 167/167, `vu/lower/random`
      53/53, `vu/upper/clip` 32/32) y **1 DIFF conocido** (`vu/lower/efu`, 13/223
      líneas por bits basura de EFU; está en `KNOWN_DIFF` del harness). Acumulado:
      21 de 55 con resultado, 20 PASS, 1 DIFF, 0 HANG/FAIL (615 s).
- [x] Correr las 6 suites `cpu-ee_simd-*` (`arithmetic` 744/744, `compare` 182/182,
      `funnel` 46/46, `logic` 400/400, `muldiv` 770/770, `shuffle` 626/626): todas
      **PASS**, 139,0 s. Acumulado: **27 de 55** con resultado, 26 PASS, 1 DIFF
      conocido, 0 HANG/FAIL (754 s).
- [x] Correr las 8 suites `cpu-ee_fpu-*` restantes (`branch` 26/26, `branchdelay` 4/4,
      `compare` 170/170, `convert` 70/70, `fcr` 53/53, `muldiv` 360/360, `sqrt` 66/66,
      `transfer` 26/26): todas **PASS** (177,6 s); `arithmetic` se repitió en 6,3 s con
      caché. Acumulado: **35 de 55** con resultado, 34 PASS, 1 DIFF conocido, 0
      HANG/FAIL (902 s).
- [x] Correr las 5 suites `cpu-ee` restantes (`branch` 326/326, `branchdelay` 13/13,
      `lsu` 171/171, `lsudelay` 3/3, `cop0-performance` 13/13): todas **PASS** (102,0
      s). Acumulado: **40 de 55** con resultado, 39 PASS, 1 DIFF conocido
      (`vu/lower/efu`), 0 HANG/FAIL (1004 s).
- [x] Correr las 9 suites `dma-spr-*` y `dma-vif-*` (`spr/chain` 25/25,
      `spr/interleave` 629/629, `spr/normal` 36/36, `vif/basic` 12/12, `vif/intstall`
      18/18, `vif/mskpath3` 5/5, `vif/stcycl` 510/510, `vif/stmod` 134/134,
      `vif/unpack` 56/56): todas **PASS** (201,2 s). Acumulado: **49 de 55** con
      resultado, 48 PASS, 1 DIFF conocido, 0 HANG/FAIL (1206 s).
- [x] Completar las 6 suites restantes: `cpu-vu0_macro-integer` 118/118 (18,9 s),
      `cpu-vu0_macro-transfer` 36/36 (19,4 s), `gs-label` 4/4 (20,1 s), `gs-signal`
      4/4 (20,9 s), `kernel-ee-interrupt-dmac_order` 9/9 (19,4 s),
      `kernel-ee-interrupt-intc_order` 10/10 (20,5 s), todas **PASS** (119,2 s).
      **55 de 55** suites con resultado: **54 PASS, 1 DIFF conocido** (`vu/lower/efu`),
      0 HANG/FAIL (1325 s). Decidido (2026-12-25): se acepta el DIFF en `KNOWN_DIFF`; las
      13/223 líneas difieren solo en bits bajos de ERCPR/ERLENG/ERSQRT/ESIN y replicar la
      LUT/aproximación VU no aporta efecto observable; ver `10-validacion.md`.

**Gate**: matriz de cobertura actual con comandos reproducibles y una corrida base de
unitarios y autotests documentada. ✅

## Fase 1 — Save 100 % e importador PSU

- [x] Extraer `OneDrive/barkley/sword_of_etheria_pal.zip` a `work/` (nunca a git) y
      registrar en `docs/analysis/10-validacion.md` su ruta local y SHA-256, sin
      versionar el archivo (`a076005c…cccc1`, 159.232 B).
- [x] Crear `scripts/mc-import-psu.py`: parsea el PSU (cabecera de directorio + entradas
      de 512 B intercaladas con datos alineados a 1024 B), escribe un `.ps2` formateado
      conservando nombres, modos, fechas y longitudes, y rechaza colisiones salvo
      `--force`.
- [x] Tests del importador sin contenido del juego: fixture PSU sintético generado a
      partir de `mcformat.py`, roundtrip y verificación con `mcformat.py check` (ECC y
      sistema de archivos).
- [x] Importar el save real a `work/memcard-100.ps2`, validar con `mcformat.py check`
      (`RESULT: fine`, 2 directorios, 14 archivos, 157 clusters), arrancar
      `ps2run --memcard …` y confirmar que `Load Game` lista `NO.01 — Desde el
      principio — 36:02` y carga hasta el menú de modos y el Prólogo.
- [x] Guardar savestates estables en `work/`: `state-menu.state` (4900),
      `state-loadlist.state` (5150), `state-modes.state` (5350) y `state-win.state`
      (11950, ventana); documentar frames. (Un estado en la transición 5750 quedó
      inservible y se descartó: guardar lejos de los pulsos.)
- [x] Guardar savestate de gameplay (`state-play.state`, 19900, con ventana): el
      combate del Prólogo se retoma directo sin repetir menús ni cutscene; documentado
      en `10-validacion.md`. (Un estado en la transición 5750 quedó inservible y se
      descartó: guardar lejos de los pulsos. El modo headless tiene una meseta lenta
      (~9 fps, ~7450–8100) que con timeout corto parecía cuelgue; usar timeout ≥150 s.)

**Gate**: save real importado y validado por ECC/FS; `Load Game` lista, carga, lleva al
menú de modos y al Prólogo, y `state-play.state` retoma gameplay directamente. ✅

## Fase 2 — Tests unitarios del código propio (vía parche)

- [x] Agregar en `patches/ps2-native-recomp-sword.patch` el header
      `runtime/src/iop/spu2_envelope.hpp` y el test C++ `tests/spu2_envelope.cpp`
      (target `ps2spu2test`): 16/16 tasas exponenciales terminan en 0, la curva sobre el
      piso no cambia, desde 4095 avanza 4095 pasos, la fórmula sin fix se estanca en
      4095, `kOff` deja `env` en 0 y el slot se reutiliza.
- [x] Agregar test C++ del modo carpeta de `runtime/src/disc.cpp` (target
      `ps2disctest`): mapeo sector→archivo, lectura que cruza el final con relleno de
      ceros, lectura cross-file de varios sectores, archivo inexistente y `open()`
      fallido que cierra la carpeta. Los tests encontraron y corrigieron dos bugs
      (lectura multi-sector a través de archivos y estado sin limpiar en
      `close_folder()`). Pool LRU de 8 descriptores: pendiente con vita/handheld.
- [x] Tests Python con `unittest` y fixtures sintéticos para `patch-elf-window.py`,
      `register-overlay.py`, `make-overlay-entries.py`, `mc-import-psu.py` y
      `extract-disc.py` (18 tests).
- [x] Documentar el comando de compilación de targets y verificar que los tests nuevos
      fallan sin el fix y pasan con él (en docs 10).
- [x] Agregar test Python para `extract-disc.py` con un ISO 9660 sintético (PVD,
      `SYSTEM.CNF`, `OL.BIN` en dos sectores, subdirectorio y `INNER.TXT` en dos
      sectores; extracción, marcador/serial, skip/`--force`, `--pick`, no-ISO).

**Gate**: tests unitarios nuevos en verde con el código actual, fallando contra el código
sin fix, en menos de 60 s y sin contenido del juego. ✅ (`ps2spu2test` 0 fallos,
`ps2disctest` 0 fallos, 18 tests Python en 2,3 s).

## Fase 3 — Escenarios deterministas del juego

- [x] Crear `scripts/run-scenario.py`: ejecuta `ps2run` headless (o `--window`) con
      `--frames`, `--rtc` fijo, `--press`/`--axis` por frame, `--frames-dir`/`--frame-at`,
      `--memcard` y `--save-state`/`--load-state`; sin `Start-Sleep`; valida log, frames,
      halt y patrones `require`/`forbid`, y emite JSON (incluye `loaded_frame` y fps desde
      ese frame).
- [x] Definir escenarios locales opt-in documentados en `10-validacion.md`:
      `Load Game` desde el save 100 % (`state-menu`/`state-loadlist`/`state-modes`) y
      arranque→menú→Prólogo→gameplay con `--window` (`state-win`→`state-play`).
- [x] Añadir escenarios opt-in de secuencia de audio con `PS2_SPU2_VOICES`, captura 4:3
      vs 16:9 y selección de misión/mapa. Versionados en `scripts/scenarios/`:
      `video-43.json` y `video-169.json` (state-play → 20100, **PASS** 12,20/12,25 s,
      1 captura c/u), `stage-select.json` (`state-stages`, `down` 7500/7600 + `cross`
      7800 → Captura 8000 de Cap. 3/Normal, **PASS** 8000 frames, 15,69 s),
      `audio-prologue.json` (`state-modes` 10000 con `PS2_SPU2_VOICES=5`,
      `PS2_DUMP_AUDIO=../../work/scenario-audio.wav`, `PS2_THREADS=1`; smoke 5700
      **PASS** 3,3 s, 2 volcados de voces y WAV 1.120.044 B). Test de carga/rutas
      locales en `tests/python` (22/22); documentado en `10-validacion.md`.
- [x] Validaciones automáticas por log/estado: sin `missing code`, sin `[ee] halted`
      inesperado, frames alcanzados y patrones de tarjeta/lecturas; resultados a JSON.
      (Métricas de frame/fps mínimos: parcial.)
- [x] Adoptar `--record` + `replay.py`: grabada una sesión de gameplay desde
      `state-play.state` (cuadrado, movimiento y cámara, 19900→21200) y reproducida
      headless con `replay.py`: 87/87 checkpoints iguales, exit 0 (`RESULT: same to the
      end`, ver `10-validacion.md`).
- [x] Re-diagnosticar el supuesto cuelgue headless de la cutscene: **no es deadlock**.
      Muestreo temporal de frames/PC en `preempt()` (revertido) sobre `state-modes →
      8150` con pulsos: frames siempre avanzan; tras ~f7450 baja a ~9 fps con PC casi
      siempre en `0x0050B8B0` (`sub_0050b7e0`, bucle de lista/espera en `unit_0012.cpp`)
      y otras muestras en `0x6E4D98`/`0x7435BC`/`0x5AEAE4`; trace-threads/syscalls
      normales (`WaitSema(7)` ~36/frame). Con timeout 140 s: **PASS** 8150 frames,
      98,73 s, 28,36 fps (`work/hang-diag4.json`); con 75–90 s se cortaba antes. El
      workaround `PS2_THREADS=1` (10000 frames en 319,23 s, 14,57 fps) sigue válido
      pero no es necesario para avanzar; falta entender/optimizar `sub_0050b7e0`.
- [x] Dejar `scripts/play-sword.ps1` y `capture-window.ps1` como wrappers o utilidades
      manuales documentadas sobre el harness: `play-sword.ps1` (-Seconds/-Cutscene
      Fast|Skip/-Shot) reproduce la secuencia de botones medida; `capture-window.ps1`
      (-Out/-ProcessName) captura la ventana real con PrintWindow; ambos usan
      `Start-Sleep` y quedan documentados en `07-runtime-nativo.md` y `10-validacion.md`
      §Utilidades manuales (los gates deterministas usan `run-scenario`/`replay`).

**Gate**: un comando emite PASS/FAIL de los escenarios (menú, cutscene, gameplay con save
100 %, replay) y deja log + métricas JSON reproducibles. ⏳ menú/lista en PASS; en curso el
resto.

## Fase 4 — Métricas visuales y de audio

- [x] Crear `scripts/video-metrics.py` (PPM/PNG/BMP sin dependencias): tamaño, aspecto,
      ratio de píxeles no negros, media RGB y bbox de píxeles amarillos por región; usado
      para la línea base de video (HUD 27×18 → 35×18 en `07-runtime-nativo.md`).
- [x] Completar métricas de frames en `scripts/video-metrics.py`: histograma de luma
      (16 bins), luma media, dHash/aHash de 64 bits, SSIM global 128×128, RMSE y
      distancia de Hamming; usado en la línea base de video (`07-runtime-nativo.md`:
      headless 4:3 vs 16:9 SSIM 1,00000/RMSE 0; ventanas 0,97694/RMSE 9,86); imágenes
      solo en `work/`.
- [x] Métricas de audio con `wavcheck.py` (Python del sistema + numpy): RMS/pico por
      canal, clippeo, `silent_share`, cuotas de banda, gaps/clicks y segmentos por 5 s;
      A/B comparable de los primeros 83 s (RMS ±0,01 dB, bandas ±0,0004, 0 gaps/clicks) y
      tramo completo de 318,6 s; umbrales propuestos en `10-validacion.md`.
- [x] Conectar las métricas (histograma/SSIM y audio) a los gates de
      `graphics-upscale-widescreen` y `audio-spu2-sfx` sin duplicar mediciones:
      `video-metrics.py` + JSON de `07-runtime-nativo.md` se citan en las tareas de
      gráficos (SSIM 0,87110/13,11; 0,54709/27,86; 0,83521/26,68); `wavcheck.py` y sus
      umbrales A/B (`10-validacion.md` §Métricas de audio) cubren el gate de audio con
      mediciones en `09-audio-spu2.md`; `ps2spu2test`/`spu2-envelope-check.py` cubren el
      fix sin recalcular. Enlazado en `10-validacion.md` §Métricas conectadas a gates.

**Gate**: las métricas distinguen regresiones medidas (audio antes/después del fix, 4:3
vs 16:9 estirado) y los umbrales quedan documentados.

## Fase 5 — CI y documentación

- [x] Workflow `.github/workflows/runtime.yml` en ubuntu: clona el runtime pineado y
      aplica el parche, compila y corre 8 tests unitarios (incluidos `ps2spu2test` y
      `ps2disctest`) sin GPU, corre los tests Python con `MCFORMAT`, `mcformat.py
      --selftest`, `test_memcard.py --checker-only` y `bash -n prepare-game.sh` (pendiente
      de verlo correr en GitHub).
- [x] Dejar explícito en `docs/analysis/10-validacion.md` qué no corre en CI (escenarios
      con ISO/save del usuario) y el comando local equivalente.
- [x] Documentar el harness en `docs/analysis/10-validacion.md` y enlazarlo desde
      `docs/STATUS.md`/`docs/es/STATUS.md`, `docs/README.md`/`docs/es/README.md`,
      `README.md`/`README.es.md`.
- [ ] Sincronizar el spec `runtime-testing` y archivar el change.

**Gate**: CI verde con unitarios + scripts + autotests sintéticos; documentación con
comando por afirmación; `git status` sin contenido del juego.
