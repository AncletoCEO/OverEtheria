# Tasks: Efectos de sonido del SPU2 en el prólogo y el tutorial

## Fase 0 — Reproducir y capturar

- [x] Preparar la corrida PAL (`SLES_537.68`) desde el launcher o `scripts/port.sh` y
      registrar el comando exacto en `docs/analysis/09-audio-spu2.md`.
- [x] Correr hasta el prólogo/tutorial con `PS2_DUMP_AUDIO=<wav>` y `PS2_SPU2_COUNT=1`
      (16.000 frames, 318,6 s de WAV) y anotar cuándo se agotan las voces.
- [x] Destrabar la captura: identificar `prg_player_0` + `mission01` en el dump de RAM,
      registrarlos y re-traducir el build (368 unidades); la corrida llega al tope sin
      `missing code` (ver `docs/analysis/09-audio-spu2.md`).
- [x] Usar `PS2_TRACE_ADMA=1` como control: el stream de música sigue durante el fallo.
- [ ] Repetir con `PS2_TRACE_SPU2=1` (dump final) y `PS2_SPU2_REVERB=0` para separar el
      ruido de la reverb.
- [ ] Guardar el reporte F9 del launcher y el `game.log` del reportante.
- [ ] Registrar la diferencia audible (escucha humana) entre el antes y el después.
- [ ] Repetir con `PS2_TRACE_SPU2=1` (dump final de voces) y, como control, con
      `PS2_SPU2_REVERB=0` y `PS2_TRACE_ADMA=1`.
- [ ] Guardar el reporte F9 del launcher y el `game.log` de la corrida.
- [ ] Registrar en `docs/analysis/09-audio-spu2.md` las duraciones, rutas de los WAV y la
      diferencia audible entre el antes y el después del corte.

**Gate**: hay WAV del chip antes y después del corte, log con conteo de fases y dump de
voces, y comando de reproducción documentado.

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
- [ ] Probar **H4**: con `PS2_SPU2_REVERB=0` y todas las voces en `kOff`, comprobar si el
      WAV del chip sigue teniendo ruido. La evidencia actual lo explica por las voces
      atascadas a 4095; falta la escucha con el fix.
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
      release deja de acumularse (23 → 1 voces atascadas como máximo).
- [ ] Repasar menú de video, diálogo de memory card, menú principal y cutscene inicial.
- [ ] Repetir en PAL y NTSC, en Windows y Linux.
- [ ] Confirmar que el ruido de fondo desaparece o queda explicado por una fuente medida.
- [ ] Medir fps antes/después y descartar regresión.
- [ ] Pedir al reportante del issue #16 la reproducción del prólogo completo y adjuntar el
      `game.log` nuevo.

**Gate**: efectos presentes de forma sostenida en prólogo, tutorial y gameplay; música
intacta; sin ruido nuevo; fps sin regresión.

## Fase 4 — Documentación y cierre

- [x] Completar `docs/analysis/09-audio-spu2.md` (síntoma, hipótesis, evidencia, fix,
      comandos y resultados).
- [x] Corregir `docs/formats/tyosd.md`, `docs/analysis/04-estrategia-decomp.md` y
      `docs/analysis/06-herramientas.md`: el runtime sí emula SPU2 (voces, ADSR, ADMA,
      reverb).
- [ ] Actualizar la tabla `## Estado` del `README.md` con el estado de audio.
- [ ] Sincronizar el spec `audio` y archivar el change.
- [ ] Reportar el fix al upstream si toca código genérico del fork.

**Gate**: documentación sin afirmaciones desactualizadas sobre SPU2, spec sincronizado y
`git status` sin contenido del juego.
