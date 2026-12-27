# Tasks: Efectos de sonido del SPU2 en el prólogo y el tutorial

> Evidencia principal: `docs/analysis/09-audio-spu2.md`. Issue #16 cerrado con el A/B
> del fix. Las tareas de escucha humana/fps restantes usan el harness de
> `runtime-validation` cuando aplique.

## Fase 0 — Reproducir y capturar

- [x] Preparar la corrida PAL (`SLES_537.68`) desde el launcher o `scripts/port.sh` y
      registrar el comando exacto en `docs/analysis/09-audio-spu2.md`.
- [x] Correr hasta el prólogo/tutorial con `PS2_DUMP_AUDIO=<wav>` y `PS2_SPU2_COUNT=1`
      (16.000 frames, 318,6 s de WAV) y anotar cuándo se agotan las voces.
- [x] Destrabar la captura: identificar `prg_player_0` + `mission01` en el dump de RAM,
      registrarlos y re-traducir el build (368 unidades); la corrida llega al tope sin
      `missing code` (ver `docs/analysis/09-audio-spu2.md`).
- [x] Usar `PS2_TRACE_ADMA=1` como control: el stream de música sigue durante el fallo.
- [x] Repetir con `PS2_TRACE_SPU2=1` (dump final de voces) y, como control,
      `PS2_SPU2_REVERB=0`, guardando el `game.log` de la corrida. Usado el escenario
      `scripts/scenarios/audio-prologue.json` (5350→10000):
      `work\audio-trace.json` **PASS** 10000 frames, 285,30 s (16,30 fps),
      `work\audio-trace.log` 2124 líneas con 16 volcados `voices at` (último 75 s) y
      dump final (todas `env 0`/`end 1`);
      `work\audio-noreverb.json` **PASS** 10000 frames, 285,56 s (16,28 fps),
      `work\audio-noreverb.log` 946 líneas. Un primer trace con timeout 180 s se cortó
      a los 61,6 s; el completo ronda 285 s. Detalle en `09-audio-spu2.md`.
- [x] Guardar el reporte F9 del launcher y el `game.log` de la corrida; registrar en
      `docs/analysis/09-audio-spu2.md` las rutas de los WAV. Hecho: rutas WAV y logs
      (`work\audio-trace.wav` 14.880.044 B, SHA-256 `18251475…`;
      `work\audio-noreverb.wav` 14.880.044 B, SHA-256 `307c3455…`, ambos 77,50 s) y
      logs de escenario; **reporte F9** en `work\reports\2026-12-26_23-16-37_f009500\`
      (`info.txt`, `log.txt` 65 líneas, `picture.png`, `report.state`,
      `report.state.ps2`, `recording.state.inputs`; corrida con ventana
      `prologue-win-f9.json` **PASS** 23,61 fps) y log completo
      `work\audio-spu2\prologue-win-f9.log`.
- [x] Registrar la diferencia audible (escucha humana) entre el antes y el después del
      corte (F9/reportante del issue #16). Hecho (2026-12-26): escucha humana confirmada OK
      por el usuario (antes/después del corte).

**Gate**: hay WAV del chip antes y después del corte, log con conteo de fases y dump de
voces, y comando de reproducción documentado; la escucha humana queda para la Fase 3.

## Fase 1 — Localizar la causa

- [x] Añadir un dump periódico de voces por flag (`PS2_SPU2_VOICES=<segundos>`) con
      `phase`, `env`, `end`, `ssa` y `pitch` de las 24 voces de cada core
      (`patches/ps2-native-recomp-sword.patch`, verificado en una corrida corta).
- [x] Probar **H1** en el juego: con `PS2_SPU2_VOICES=5`, core 1 llega a **23/24** voces
      en release con `env 4095` a los 165 s; promedio 8,8 voces/batch y 5,8 en release.
      *Aritmética* confirmada con `scripts/spu2-envelope-check.py`.
- [x] Probar **H2**: no implicada. Las voces atacan y suenan mientras el release se
      acumula, así que los samples llegan a la RAM del SPU2.
- [x] Probar **H3**: no implicada. El driver sigue disparando `KON` en cada snapshot
      mientras queden slots; el agotamiento lo explica la fuga de H1.
- [x] Probar **H4**: con `PS2_SPU2_REVERB=0` y todas las voces en `kOff`, comprobar si el
      WAV del chip sigue teniendo ruido. La evidencia actual lo explica por las voces
      atascadas a 4095; falta la escucha con el fix. Ya hay WAV de control
      `work\audio-noreverb.wav` (PASS 10000 frames; difiere del trace
      `work\audio-trace.wav`) y dump final con todas las voces `env 0`/`end 1`; falta
      escucha/análisis de ruido. Hecho (2026-12-26): escucha humana con el fix y el control
      `PS2_SPU2_REVERB=0` sin ruido de fondo → H4 falsada.
- [x] Escribir en `docs/analysis/09-audio-spu2.md` la confirmación o falsación de cada
      hipótesis con su evidencia.

**Gate**: una hipótesis confirmada y las otras tres falsadas (o reformuladas) con evidencia
reproducible.

## Fase 2 — Corregir

- [x] Implementar el cruce por cero del release en `Envelope::step()` /
      `update_envelope()` según el fix del design, sin cambiar la curva audible.
- [x] Cerrar la voz en `kOff` cuando el release llega al piso y dejar `env` en 0 (el nivel
      llega a 0 y `update_envelope()` la pasa a `kOff`).
- [x] Añadir el dump periódico de voces si no quedó como herramienta permanente.
- [x] Llevar el parche al fork pineado y al set de `patches/` (no dejar la edición sólo en
      `tools/ps2-native-recomp`).
- [x] N/A: la causa medida fue H1; H2/H3 quedaron no implicadas y H4 se explica por las
      voces atascadas.

**Gate**: con el fix, el release termina en 0 y las voces vuelven a `kOff` en la captura;
los efectos se recuperan sin tocar la música.

## Fase 3 — Verificar

- [x] Comparar el WAV del chip antes/después: la música se mantiene equivalente y el
      release deja de acumularse (23 → 1 voces atascadas como máximo); tabla A/B en
      `docs/analysis/09-audio-spu2.md`.
- [x] Verificación numérica del fix: 16/16 tasas exponenciales se estancaban sin el fix y
      0/16 quedan sin llegar a 0 con el fix (`scripts/spu2-envelope-check.py`).
- [x] Portar la verificación numérica a un test C++ del runtime (`ps2spu2test`, ver
      `runtime-validation` Fase 2): 0 fallos, compila la misma `Envelope::step()` del
      runtime.
- [x] Repasar con escucha y capturas deterministas: menú de video, diálogo de memory card,
      menú principal y cutscene inicial. Hecho (2026-12-26): capturas en
      `work\audio-spu2\boot\` y `boot2\` (corridas headless sin memcard con los pulsos de
      `play-sword.ps1`): menú de vídeo frames 240/270/295, diálogo de memory card
      1000–1500, menú principal 3100, cutscene inicial 4400–5800; `boot.json` **PASS**
      4000 frames 114,1 fps y `boot2.json` **PASS** 6000 frames 39,6 fps. Escucha humana
      confirmada OK (2026-12-26).
- [x] Repetir en PAL y NTSC, en Windows y Linux. Hecho (2026-12-26): Windows
      `prologue-pal.json` **PASS** 23,35 fps y `prologue-ntsc.json` **PASS** 22,89 fps
      (voces: release máx 1/core, `env` máx 10759); Linux WSL Ubuntu 24.04 (build CPU
      `PS2_NO_GPU=ON`, `build/linux-sword/ps2run`): `prologue-linux-pal.log` y
      `prologue-linux-ntsc.log`, 10000 frames sin `missing code` y las mismas voces.
- [x] Confirmar que el ruido de fondo desaparece con las voces liberadas (escucha humana;
      control `PS2_SPU2_REVERB=0`). Hecho (2026-12-26): escucha humana confirmada OK con el
      fix y el control `PS2_SPU2_REVERB=0`.
- [x] Medir fps antes/después y descartar regresión (usar `runtime-validation`). Hecho
      (2026-12-26): `audio-prologue` con `PS2_SPU2_VOICES=5` sin fix en
      `spu2_envelope.hpp` → `prologue-before.json` **PASS** 22,59 fps (205,81 s; fuga
      reproducida: release core 1 1→16, `env 4095`); con fix → `prologue-after.json`
      **PASS** 23,59 fps (197,09 s), +4,4 %, sin regresión.
- [x] Pedir al reportante del issue #16 el `game.log` del prólogo completo si responde
      (el issue ya está cerrado con el A/B del repo). No aplica: issue cerrado y el
      reportante no respondió (último comentario 2026-12-03).

**Gate**: efectos presentes de forma sostenida en prólogo, tutorial y gameplay; música
intacta; sin ruido nuevo; fps sin regresión; test C++ en verde.

## Fase 4 — Documentación y cierre

- [x] Completar `docs/analysis/09-audio-spu2.md` (síntoma, hipótesis, evidencia, fix,
      comandos y resultados).
- [x] Corregir `docs/formats/tyosd.md`, `docs/analysis/04-estrategia-decomp.md` y
      `docs/analysis/06-herramientas.md`: el runtime sí emula SPU2 (voces, ADSR, ADMA,
      reverb).
- [x] Actualizar la tabla `## Estado` del `README.md` con el estado de audio (audio ✅,
      fuga del release corregida #16; espejo `README.es.md`).
- [x] Corregir afirmaciones viejas que quedan: `docs/STATUS.md` §Gaps («Audio: not
      implemented») y `docs/roadmap.md` §Open decisions (decisión de audio ya resuelta);
      actualizados también `docs/es/STATUS.md` y `docs/es/roadmap.md`.
- [x] Sincronizar el spec `audio` y archivar el change (tras la escucha/fps de Fase 3).
      Hecho (2026-12-26): `ancleto specs merge --change audio-spu2-sfx` crea
      `aspec/specs/audio/spec.md` con los 5 requisitos `ADDED`; change archivado en
      `aspec/changes/archive/2026-12-26-audio-spu2-sfx/`.
- [x] Reportar el fix al upstream si toca código genérico del fork. No se reporta: decisión
      del usuario (2026-12-26) de no hacer nada en repos externos; el fix
      (`runtime/src/iop/spu2_envelope.hpp` y `spu2.cpp`, código genérico de
      `exoteric33/ps2-native-recomp`) queda sólo en `patches/ps2-native-recomp-sword.patch`
      de este repo.

**Gate**: documentación sin afirmaciones desactualizadas sobre SPU2, spec sincronizado y
`git status` sin contenido del juego.
