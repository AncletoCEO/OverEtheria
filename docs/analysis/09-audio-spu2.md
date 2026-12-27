# Audio del SPU2: efectos que se pierden en el prólogo (issue #16)

> Medición del 2026-11-30 sobre `visual/advance-display-and-main-loop`, runtime pineado en
> `2635083` con el parche del repo aplicado.

## Síntoma

En el prólogo y el tutorial de la primera misión, los **efectos de sonido** (botones,
voces, ataques, pasos) dejan de escucharse. La **música sigue** y queda un **ruido de
fondo** tenue. No ocurre desde el primer frame: aparece después de varios efectos.

## Instrumentación

El runtime ya tenía `PS2_SPU2_COUNT` (promedio de voces por fase), `PS2_TRACE_SPU2`
(escrituras de registros y dump final de voces) y `PS2_DUMP_AUDIO` (WAV del chip). Se
agregó `PS2_SPU2_VOICES=<segundos>` para volcar el estado de las 24 voces de cada core
cada N segundos de tiempo emulado, sin esperar al final de la corrida:

```text
[spu2] voices at 165.000 s
[spu2] core 1 voice 7 phase 4 ssa 0x... lsax 0x... block 0x... flags 7 next 0x... pitch 0x1000 env 4095 end 0
```

El parche vive en `patches/ps2-native-recomp-sword.patch` (commits `af3a48c` y el del
fix); `scripts/spu2-envelope-check.py` reproduce la aritmética de la envolvente.

## Módulos del prólogo y build

### Intento 1: bloqueado por el build

La primera captura headless se detuvo en el frame **4.219**:

```text
[ee] halted: missing code at 0x00154E80 (ra 0x0050F7BC)
[ee] stopped after 4219 frames, 24885290598 cycles
```

Registrar `mission01` como overlay no alcanzó: el código tenía que estar **traducido** en
el build. `generated/sword` sólo contenía unidades de `m_00100000_2CB57FEF` (una imagen
de menú anterior); la imagen `00100000_46030C2F` del árbol actual nunca se había
traducido.

### Identificación de los módulos

Un `PS2_DUMP=work/ram-prologue.bin` en el halt permitió leer las cabeceras `MWo3` en RAM:

| Base | Módulo | text | data | `_static_init` |
|---|---|---|---|---|
| `0x100000` | `prg_player_0.bin` | `0x37FC0` | `0x19000` | `0x151000` (vacío) |
| `0x154000` | `mission01.bin` | `0x2C40` | `0xE900` | `0x165580` (vacío) |

El prólogo **no usa el menú**: carga `prg_player_0` en `0x100000` y `mission01` en
`0x154000`. El código faltante (`0x154E80`) cae dentro del texto de `mission01`.

### Rebuild

```powershell
python scripts\register-overlay.py work\elf\OL.BIN mission01.bin games\sword\overlays
python scripts\register-overlay.py work\elf\OL.BIN prg_player_0.bin games\sword\overlays
# entradas al final de games\sword\entries.txt
tools\ps2-native-recomp\build\tools\eerecomp.exe games\sword\disc\SLES_537.68 `
  --entries games\sword\entries.txt --overlays games\sword\overlays --out generated\sword
ninja -C tools\ps2-native-recomp\build\native-sword ps2run
```

Resultado: **368 unidades**, 5 imágenes de ventana, 5.702 funciones y 206.395
instrucciones de ventana. Con eso la corrida de 16.000 frames llega al tope sin
`missing code`.

## Confirmación de H1 en juego

Captura pre-fix (`PS2_SPU2_VOICES=5`, 16.000 frames ≈ 318 s):

| t | core 0 release | core 1 release | env de las voces en release |
|---|---|---|---|
| 90 s | 0 | 2 | 1260 / 8349 |
| 120 s | 4 | 13 | 4095 |
| 150 s | 7 | 14 | 4095 |
| 165 s | 9 | **23** | **4095** |
| 180 s | 11 | 18 | 4095 |
| 185 s | 0 | 0 | — (reset de voces del juego) |

- Core 1 llega a **23 de 24** voces ocupadas en release a los 165 s.
- El nivel de esas voces es **4095**, exactamente el piso predicho por la truncación
  (`int(-8 * 4095 / 32768) == 0`).
- Promedio de la corrida: **8,8–9,3 voces por batch**, con **5,8–6,4 en release**.

Con el chip sin voces libres, el driver no puede arrancar efectos nuevos: la música
(ADMA) sigue y los efectos no. Encaja con el síntoma y con el ruido residual de las voces
atascadas a 4095.

## Fix

`Envelope::step()`: cuando el paso exponencial trunca a 0, dar un paso mínimo hacia cero.

```cpp
if (exponential && decrease) {
    delta = delta * level / 0x8000;
    if (delta == 0) delta = -1;
}
```

No cambia la curva por encima del piso: sólo garantiza que el release termine. Una voz
atascada a 4095 tarda `4095 × ciclos` muestras en liberarse (≈1,4 s con `ciclos = 16`).

Verificación numérica (`scripts/spu2-envelope-check.py`): **16/16** tasas exponenciales
se estancaban sin el fix; con el fix **0/16** quedan sin llegar a 0.

## A/B en juego

Misma secuencia de botones y mismos 16.000 frames:

| Métrica | Antes | Después |
|---|---|---|
| Máximo de voces en release (un core) | **23** (165 s) | **1** |
| Promedio de voces por batch | 8,8–9,3 | 2,4 |
| Promedio en release | 5,8–6,4 | 0,2 |
| Voces activas máximas (un core) | 23 | 10 |
| `missing code` | 0 | 0 |
| Duración del WAV | 318,6 s | 318,6 s |

El WAV de música se mantiene en el mismo rango (RMS por ventanas de 5 s muy parecido entre
90 y 180 s); las diferencias grandes aparecen después de 185 s, donde antes había 23 voces
atascadas y ahora el chip vuelve a tener slots.

## Trace `PS2_TRACE_SPU2=1` y control `PS2_SPU2_REVERB=0` (2026-12-25)

Ambas corridas usan `scripts/scenarios/audio-prologue.json` (`state-modes.state` 5350 →
10000 frames, sin `--ntsc`/`--pal` explícitos; `PS2_SPU2_VOICES=5`, `PS2_DUMP_AUDIO`,
`PS2_THREADS=1`, timeout 600 s) sobrescribiendo el entorno desde la línea de comandos:

```powershell
tools\python\python.exe scripts\run-scenario.py `
  --scenario scripts\scenarios\audio-prologue.json `
  --env PS2_SPU2_VOICES=5 --env PS2_DUMP_AUDIO=../../work/audio-trace.wav `
  --env PS2_THREADS=1 --env PS2_TRACE_SPU2=1 `
  --log work\audio-trace.log --out work\audio-trace.json --timeout 600
# control: cambiar el nombre del WAV y --env PS2_SPU2_REVERB=0 (sin PS2_TRACE_SPU2)
```

| Corrida | Resultado | Tiempo | WAV / log |
|---|---|---:|---|
| `PS2_TRACE_SPU2=1` (`work\audio-trace.json`) | **PASS** 10000 frames | 285,30 s (16,30 fps) | `work\audio-trace.wav` 14.880.044 B (3.720.000 muestras = 77,50 s, 48 kHz/16-bit/2ch, SHA-256 `18251475…`); `work\audio-trace.log` 2124 líneas, 16 volcados `voices at` (último 75,000 s) y dump final de voces |
| `PS2_SPU2_REVERB=0` (`work\audio-noreverb.json`) | **PASS** 10000 frames | 285,56 s (16,28 fps) | `work\audio-noreverb.wav` 14.880.044 B (3.720.000 muestras = 77,50 s, SHA-256 `307c3455…`, difiere del trace: el reverb está apagado); `work\audio-noreverb.log` 946 líneas, 16 volcados `voices at` |

El dump final del trace muestra todas las voces en `env 0`, `end 1` (p. ej. core 1
voces 21/22 con `flags 2` y el resto `flags 7`/`kOff`, `env 0`, `end 1`); el log también
guarda el `[spu2] core X master volume ...` y las escrituras de registros. Un primer
intento de trace con timeout 180 s se cortó a los 61,6 s emulados: con trace y
`PS2_THREADS=1` el recorrido completo ronda los 285 s.

## Verificación de la Fase 3 (2026-12-26)

- **Escenas de arranque (capturas deterministas)** — `work\audio-spu2\boot\` y `boot2\`,
  corridas headless sin `--memcard` con los pulsos de `scripts\play-sword.ps1`
  (`300/600/900:cross`, `1400:left`+`1500:cross`, `3000/3200/3400:cross`, y `cross` cada 120
  desde 4000 para la cutscene): `boot.json` **PASS** 4000 frames (35,06 s, 114,1 fps) y
  `boot2.json` **PASS** 6000 frames (151,51 s, 39,6 fps). Capturas: menú de vídeo
  (`Select video format … NTSC(60Hz)/PAL(50Hz)`, frames 240/270/295), diálogo de memory
  card (`No memory card (8MB) … Do you wish to begin anyway? Yes/No`, frames 1000–1500),
  menú principal (`THE SWORD OF ETHERIA / New Game / Load Game`, frame 3100) y cutscene
  inicial (`Prologo` y diálogos con retratos, frames 4400–5800).
- **PAL y NTSC (Windows)** — `work\audio-spu2\prologue-pal.json` **PASS** 10000 frames
  23,35 fps (199,18 s; con `PS2_SPU2_VOICES=5` y `PS2_TEST_KEYS=9500:report`) y
  `prologue-ntsc.json` **PASS** 10000 frames 22,89 fps (203,11 s; `--ntsc`). Volcados de
  voces idénticos en ambos: release máximo 1 por core entre 65–75 s, `env` máximo 10759
  (decayendo, sin 4095), voces activas máximo 2 por core.
- **Linux (WSL Ubuntu 24.04)** — build CPU con clang 18 (`cmake -S . -B build/linux-sword
  -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=/usr/bin/clang++
  -DCMAKE_CXX_FLAGS="-mavx2 -ffp-contract=off" -DPS2_GENERATED=$PWD/generated/sword
  -DPS2_NO_GPU=ON`, `ninja -C build/linux-sword -j 4 ps2run`):
  `work\audio-spu2\prologue-linux-pal.log` y `prologue-linux-ntsc.log`, 10000 frames hasta
  `frame limit reached`, sin `missing code`, y los mismos volcados `[spu2] voices` (release
  1 por core, `env` 10759). Rasterizador CPU: ~17m40s por corrida (4,4 fps).
- **fps antes/después** — mismo scenario `audio-prologue` con `PS2_SPU2_VOICES=5`,
  retirando el fix sólo en `runtime/src/iop/spu2_envelope.hpp` y reconstruyendo el runtime
  compartido (`ninja -C build/runtime-native-3222956117 ps2runtime` + `ps2run`): **antes**
  (sin fix) `prologue-before.json` **PASS** 10000 frames **22,59 fps** (205,81 s) y
  reproduce la fuga (release core 1: 1→16 voces, `env 4095` desde 40 s); **después**
  `prologue-after.json` **PASS** **23,59 fps** (197,09 s): +4,4 %, sin regresión (menos
  voces atascadas que procesar).
- **Reporte F9** — `work\reports\2026-12-26_23-16-37_f009500\` (corrida con ventana,
  `PS2_TEST_KEYS=9500:report`, `prologue-win-f9.json` **PASS** 23,61 fps): `info.txt`,
  `log.txt` (65 líneas del runtime capturadas en memoria), `picture.png`, `report.state`,
  `report.state.ps2` y `recording.state.inputs`. El log completo de la corrida es
  `work\audio-spu2\prologue-win-f9.log`; el reporte headless previo
  (`2026-12-26_21-54-35_f009500`) dejó `log.txt` vacío por correr sin ventana.
- **Reportante #16** — el issue está cerrado y el reportante no respondió (último
  comentario 2026-12-03); no hay `game.log` que recoger.

Comandos reproducibles:

```powershell
# escenas de arranque (pulsos de scripts\play-sword.ps1; sin --memcard; añadir los cross
# cada 120 desde 4000 para la cutscene y --frames 6000)
tools\python\python.exe scripts\run-scenario.py --game sword --frames 4000 --frame-at 200 ... `
  --press 300:cross:8 --press 600:cross:8 --press 900:cross:8 --press 1400:left:8 --press 1500:cross:8 `
  --press 3000:cross:6 --press 3200:cross:6 --press 3400:cross:6 `
  --frames-dir work\audio-spu2\boot --frame-every 0 --out work\audio-spu2\boot.json
# PAL/NTSC con contador de voces; --ntsc para NTSC; --window + --env PS2_TEST_KEYS=9500:report para el F9
tools\python\python.exe scripts\run-scenario.py --scenario scripts\scenarios\audio-prologue.json `
  --env PS2_SPU2_VOICES=5 --out work\audio-spu2\prologue-pal.json
# Linux (WSL): build CPU y corrida directa
#   cmake ... -DPS2_NO_GPU=ON; ninja -C build/linux-sword -j 4 ps2run
#   PS2_SPU2_VOICES=5 ./build/linux-sword/ps2run games/sword/disc/SLES_537.68 --disc ... --frames 10000 [--ntsc]
```

## Estado de las hipótesis

| Hipótesis | Estado |
|---|---|
| H1 — fuga por release exponencial | **Confirmada en juego y corregida** |
| H2 — DMA de samples a la RAM del SPU2 | No implicada: las voces atacan y suenan hasta llenar los slots |
| H3 — `ENDX`/`ENVX` vistos por el driver | No implicada: el driver sigue disparando `KON` mientras haya slots |
| H4 — ruido del chip | Falsada en escucha humana (2026-12-26): con `PS2_SPU2_REVERB=0` y las voces liberadas no queda ruido de fondo |

## Pendiente

Sin pendientes abiertos. El fix (`runtime/src/iop/spu2_envelope.hpp` y `spu2.cpp`, código
genérico de `exoteric33/ps2-native-recomp`) no se reporta al upstream por decisión del
usuario (2026-12-26, no hacer nada en repos externos); vive en
`patches/ps2-native-recomp-sword.patch` de este repo.
