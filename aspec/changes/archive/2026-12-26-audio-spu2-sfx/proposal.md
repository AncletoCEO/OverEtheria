# Proposal: Los efectos de sonido del SPU2 se pierden en el prólogo y el tutorial

## Problem

El issue **#16** reporta que, al avanzar el prólogo/tutorial de la primera misión, los
**efectos de sonido** (botones, voces, ataques) dejan de escucharse. La **música sigue
sonando** y queda un **ruido de fondo** tenue. Ocurre tanto en Windows como en Linux con
launcher 0.1.9 y contenido extraído (PAL `SLES_537.68`).

Hechos medidos en el árbol actual:

- El runtime **sí emula el SPU2**: `runtime/src/iop/spu2.cpp` (≈39 KB) implementa 24 voces
  por core, ADPCM con filtros, ADSR, key on/off, `ENDX`, ADMA de entrada, reverb y
  volúmenes maestros. `docs/formats/tyosd.md` y `docs/analysis/04`/`06` todavía dicen lo
  contrario ("el runtime no emula SPU2"): están desactualizados.
- La música sobrevive. En este runtime la música es el **stream ADMA** (`feed_input` →
  `render_input`), que no usa voces: mezcla muestras PCM que llegan por DMA. Que siga
  sonando prueba que el dispositivo de audio, el reloj del chip y el camino ADMA
  funcionan.
- Los efectos son **voces ADPCM**: el driver del juego sube samples a la RAM del SPU2 y
  dispara `KON`. Que se callen apunta a la asignación o al ciclo de vida de las voces, no
  al dispositivo.
- El síntoma aparece **después de un rato de gameplay** (prólogo/tutorial), no desde el
  primer frame.

### Hipótesis principal (H1): fuga de voces por release exponencial

En `Envelope::step()` (`spu2.cpp:43`) el decremento exponencial es:

```cpp
delta = delta * level / 0x8000;
level = std::clamp(level + delta, 0, 0x7FFF);
```

Con `level` bajo, `delta * level / 0x8000` trunca hacia cero (p. ej. `-8 * 1000 / 32768
== 0`), así que el nivel **estaciona** en ~4095 y nunca llega a 0. En `update_envelope()`
la fase de release solo termina con `if (e.level <= 0) v.phase = kOff;`, de modo que la
voz queda en `kRelease` **para siempre** y sigue ocupando uno de los 24 slots.

Si el juego usa release exponencial (`ADSR2` bit 5, habitual en efectos de un solo
disparo), cada SFX filtra una voz. Tras ~24 disparos no quedan voces libres y el driver
deja de poder arrancar efectos nuevos: **la música sigue, los efectos no, y las voces
atascadas a nivel bajo pueden oírse como ruido de fondo**. Encaja con el momento
reportado.

### Otras hipótesis a descartar con medición

- **H2 — Subida de samples**: el DMA hacia la RAM del SPU2 (`dma(..., to_spu=true)`) deja
  de copiar tras cierto tamaño/dirección; las voces leen ceros o basura.
- **H3 — Semántica de `ENDX`/`ENVX`**: el driver espera bits de fin que el runtime no
  marca/limpia igual que el hardware y deja de reciclar voces por su cuenta.
- **H4 — Ruido del chip**: no hay generador de ruido implementado; si el driver habilita
  una voz de ruido, el runtime la reproduce como ADPCM y eso explicaría el ruido residual.

Ninguna se da por cierta: el change exige la captura antes de tocar código.

## Proposed change

1. **Reproducir y capturar** el fallo con la instrumentación existente
   (`PS2_SPU2_COUNT`, `PS2_TRACE_SPU2`, `PS2_DUMP_AUDIO`) y guardar el WAV del antes y el
   después del corte.
2. **Localizar la capa**: comparar el estado de las voces (fase, `ENDX`, `ENVX`, `SSA`,
   pitch, volúmenes) antes y después del corte, y el flujo de DMA hacia la RAM del SPU2.
3. **Corregir la causa medida** con el parche mínimo, sin cambiar el comportamiento de la
   música ni la reverb, y con la corrección aislada detrás de una comparación A/B.
4. **Verificar** en menú, cutscene, prólogo, tutorial y gameplay: efectos presentes de
   forma sostenida, música intacta, sin ruido nuevo, fps sin regresión.
5. **Corregir la documentación** que niega la emulación de SPU2 y registrar el caso en
   `docs/analysis/09-audio-spu2.md` con los comandos de reproducción.

## Scope

**In of scope**

- Envolvente ADSR y ciclo de vida de las voces (`Envelope`, `update_envelope`, `key`,
  `key_on`, `ENDX`) en `runtime/src/iop/spu2.cpp`.
- Diagnóstico periódico de voces por flag (p. ej. `PS2_SPU2_VOICES=<segundos>`).
- DMA hacia la RAM del SPU2 **solo si la medición lo señala**.
- Generador de ruido **solo si la medición lo señala**.
- Documentación: `docs/formats/tyosd.md`, `docs/analysis/04-estrategia-decomp.md`,
  `docs/analysis/06-herramientas.md`, nuevo `docs/analysis/09-audio-spu2.md`.
- Spec delta de la capacidad `audio`.

**Out of scope**

- Parser offline de `TYOSD` / `SD.BIN` o sustitución de audio por muestras pregrabadas.
- Cambios en el camino de música (ADMA), reverb o mezcla maestra salvo regresión
  demostrada.
- Dispositivo de audio del host (SDL/PulseAudio) y del launcher.
- Backends de audio para Vita u otras plataformas.
- Ajustes de mezcla, volumen o ecualización por preferencia.

## Risks

- **Regresión en toda la emulación de audio**: el fix toca el camino común de las voces.
  *Mitigación*: A/B con `PS2_DUMP_AUDIO` (WAV del chip) antes/después, `PS2_SPU2_REVERB=0`
  como control, y escucha de menú/cutscene/música.
- **El fork se re-pinea y el arreglo se pierde**: *Mitigación*: llevar el cambio al fork y
  al set de parches del repo, y registrar el commit pineado.
- **Hipótesis equivocada**: *Mitigación*: criterio de falsación por hipótesis antes de
  escribir el fix; si H1 se refuta, se documenta y se pasa a H2/H3/H4.
- **Sin ISO del usuario no se reproduce**: *Mitigación*: usar el contenido PAL ya extraído
  en `work/` y el reporte F9 del issue; el gate manual queda a cargo del reportante.
- **El "ruido" tiene otra fuente** (reverb o stream): *Mitigación*: medirlo por separado
  con `PS2_SPU2_REVERB=0` y con el dump del chip, antes de atribuirlo a las voces.

## Decisiones

### audio-spu2-voices-scope

- **memory_key**: `audio-spu2-voices-scope`
- **Elección**: corregir el camino de **voces ADPCM** del SPU2 existente; no reemplazar el
  audio del juego por un parser de `TYOSD` ni por muestras pregrabadas.
- **Descartado**: implementar un decodificador offline de `SD.BIN` para esta iteración.
- **Justificación**: la música ya funciona por el mismo chip y el fallo es de efectos, así
  que el camino de voces es el mínimo necesario; el parser offline es un cambio de
  arquitectura que no resuelve el bug.
- **Refs**: issue #16, `runtime/src/iop/spu2.cpp`, `docs/formats/tyosd.md`.
- **Estado**: propuesta (2026-11-30).

### audio-spu2-measure-first

- **memory_key**: `audio-spu2-measure-first`
- **Elección**: ninguna corrección se escribe sin WAV del chip y conteo de fases de voz que
  muestren el estado antes y después del corte.
- **Descartado**: parchear la envolvente "porque parece obvio".
- **Justificación**: el repo exige medición reproducible por guardrail; además el síntoma
  puede venir de DMA, `ENDX` o ruido, y un parche a ciegas puede enmascarar la causa.
- **Refs**: `AGENTS.md` (guardrails), `docs/analysis/07-runtime-nativo.md`.
- **Estado**: propuesta (2026-11-30).

### audio-spu2-upstream-patch

- **memory_key**: `audio-spu2-upstream-patch`
- **Elección**: el fix vive en el fork pineado y en `patches/`, no como edición local
  efímera de `tools/ps2-native-recomp`.
- **Descartado**: editar sólo el clon de `tools/` y reconstruir a mano.
- **Justificación**: `tools/` es descartable; el parche debe sobrevivir a un re-pin y ser
  reproducible con `scripts/port.sh`.
- **Refs**: `patches/ps2-native-recomp-sword.patch`, `scripts/port.sh`, issue #9.
- **Estado**: propuesta (2026-11-30).

### audio-spu2-docs-corrected

- **memory_key**: `audio-spu2-docs-corrected`
- **Elección**: actualizar `docs/formats/tyosd.md` y `docs/analysis/04`/`06` para reflejar
  que el runtime sí emula SPU2 (voces, ADSR, ADMA, reverb).
- **Descartado**: dejar la nota vieja "no emula SPU2" y explicar el bug en otro lado.
- **Justificación**: la documentación induce a diagnosticar el problema en la capa
  equivocada y ya contradice el código.
- **Refs**: `docs/formats/tyosd.md:27`, `docs/analysis/04-estrategia-decomp.md:81`,
  `docs/analysis/06-herramientas.md:24`.
- **Estado**: propuesta (2026-11-30).
