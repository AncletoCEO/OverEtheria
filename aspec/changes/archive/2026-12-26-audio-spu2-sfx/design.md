# Design: Diagnóstico y corrección de las voces del SPU2

## Approach

El cambio separa **medir**, **localizar** y **corregir**. No se toca la emulación hasta
tener una captura que distinga las cuatro hipótesis del proposal. Cada hipótesis tiene un
criterio de confirmación y otro de falsación explícitos, de modo que un resultado negativo
también deja evidencia.

Orden:

1. Captura instrumentada del corte (WAV + estado de voces).
2. Lectura del estado: ¿las voces se agotan, se atascan o nunca arrancan?
3. Fix mínimo sobre la causa confirmada.
4. A/B y regresión de música/menú/cutscene.
5. Documentación y spec.

## Architecture

```text
Juego (EE)                 IOP                        Chip emulado
-----------                ---                        ------------
driver TYOSD  --SIF-->  LIBSD/SDRDRV  --MMIO-->  spu2::write()  (registros de voz)
   |                        |                       |
   |  KON/KOFF              |                       key() -> key_on / release
   |  ADSR/SSA/pitch        |                       render_voice()
   |                        |                         decode_block() ADPCM
   |                        |                         update_envelope() ADSR
   |                        |                         ENDX / ENVX leídos por el driver
   |                        |
   |  DMA canal SPU  ------> dma(to_spu) ------->  RAM del SPU2 (samples)
   |  stream (música) -----> ADMA -------------->  feed_input() -> render_input()
```

Puntos de observación:

| Señal | Dónde | Qué prueba |
|---|---|---|
| `PS2_SPU2_COUNT` | `spu2.cpp:456` | promedio de voces activas por fase (attack/decay/sustain/release) |
| `PS2_TRACE_SPU2` | `spu2.cpp:626`, `791` | escrituras de registros y dump final de voces |
| `PS2_DUMP_AUDIO` | `spu2.cpp:715` | WAV de todo lo que produce el chip (antes del dispositivo) |
| `PS2_AUDIO_DUMP` | `spu2.cpp:715` | WAV de lo que llega al dispositivo |
| `PS2_TRACE_ADMA` | `spu2.cpp:758`, `782` | bloques del stream de música (control) |
| `PS2_SPU2_REVERB=0` | `spu2.cpp:712` | aísla el ruido de la reverb |
| F9 (launcher) | `docs/analysis/07-runtime-nativo.md` | log del runtime + captura en `quick/reports/` |

## Hipótesis y criterios

### H1 — Fuga de voces por release exponencial (principal)

**Mecanismo**: `Envelope::step()` trunca `delta * level / 0x8000` a 0 cuando `level` es
bajo; el release exponencial estaciona en ~4095 y `update_envelope()` nunca pasa a
`kOff`. Cada efecto de un disparo deja una voz ocupada.

**Confirmación**:

- `PS2_SPU2_COUNT` muestra `release` creciendo de forma monótona y `active` acercándose a
  24 mientras los efectos ya no suenan.
- El dump de voces muestra N voces en `phase 4` (release) con `env` bajo pero **no 0**,
  `end=0`, y `SSA` de samples de efectos.
- Al forzar `env.level = 0` en el release (parche de prueba), las voces vuelven a `kOff` y
  los efectos se recuperan.

**Falsación**: si el release llega a 0, las voces quedan en `kOff` y aun así los efectos
no arrancan (o el dump muestra `phase 0` con `key_on` pendiente), H1 se descarta.

### H2 — DMA de samples hacia la RAM del SPU2

**Confirmación**: el dump de la RAM del SPU2 en las direcciones `SSA` de las voces de
efectos contiene ceros o datos que no cambian tras el corte, mientras el stream de música
sigue recibiendo bloques (`PS2_TRACE_ADMA`).

**Falsación**: las regiones `SSA` contienen ADPCM válido y el `dma(to_spu)` copia el
tamaño esperado.

### H3 — `ENDX` / `ENVX` vistos por el driver

**Confirmación**: el driver dispara `KON` a un slot que el runtime considera aún ocupado,
o deja de disparar `KON` mientras `ENDX` no refleja los fines que el hardware marcaría.

**Falsación**: el driver sigue disparando `KON` normalmente y los slots elegidos están
libres (`phase 0`, `end 0`).

### H4 — Ruido del chip

**Confirmación**: el ruido persiste con `PS2_SPU2_REVERB=0` y con las 24 voces en `kOff`;
el WAV del chip lo contiene aunque no haya voz activa.

**Falsación**: con la reverb apagada y las voces libres el WAV queda en silencio.

## Fix propuesto (sujeto a H1)

Mantener el comportamiento actual para valores altos y garantizar el cruce por cero:

1. En `Envelope::step()`, cuando `decrease` es verdadero, asegurar un paso mínimo:
   `delta = std::min(delta, -1)` tras el cálculo exponencial, o bien
   `if (level < threshold) level = 0;` con `threshold` derivado de `delta`.
2. En `update_envelope()`, cerrar la voz cuando el nivel de release llega al piso:
   `if (e.level <= 0) { e.level = 0; v.phase = kOff; }`.
3. No tocar `render_voice()` ni la mezcla; el cambio queda en la envolvente.
4. Añadir un dump periódico de voces (`PS2_SPU2_VOICES=<segundos>`) para que la próxima
   regresión sea observable sin esperar al final de la corrida.

La corrección debe ser numéricamente equivalente al hardware en la zona audible y solo
diferir en el piso: no se cambia la forma de la curva, se garantiza que termine.

## Verificación

- **A/B audible**: WAV del chip antes y después del fix en la misma secuencia
  (menú → cutscene → prólogo → tutorial). La música debe ser idéntica; los efectos deben
  recuperarse.
- **Estado de voces**: `release` deja de crecer sin límite; `active` vuelve a bajar entre
  efectos.
- **Regresión**: menú de video, diálogo de memory card, menú principal, cutscene, NTSC/PAL,
  fps sin caída.
- **Ruido**: con `PS2_SPU2_REVERB=0` y sin voces activas, el WAV queda en silencio.
- **Gate manual**: el reportante reproduce el prólogo completo y confirma que los efectos
  se mantienen; se adjunta el `game.log` nuevo.

## Fuera del diseño

- Reescritura del mezclador o del camino ADMA.
- Emulación exacta ciclo a ciclo del SPU2 (el gate es audible y observable, no byte-match).
- Cambios de la UI del launcher o del dispositivo de audio.
