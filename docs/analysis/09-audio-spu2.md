# Audio del SPU2: efectos que se pierden en el prólogo (issue #16)

> Medición del 2026-11-30 sobre la rama `visual/advance-display-and-main-loop`
> (`af3a48c`) con el runtime pineado en `2635083` y el parche del repo aplicado.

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
[spu2] voices at 60.000 s
[spu2] core 0 voice 0 phase 3 ssa 0x02800 lsax 0x02800 block 0x02800 flags 7 next 0x02800 pitch 0x3FFF env 4095 end 0
```

El volcado reutiliza `dump_voices()`; el parche vive en
`patches/ps2-native-recomp-sword.patch` (commit `af3a48c`).

## Intento de captura

### Comando

Igual al de `scripts/play-sword.ps1` pero sin ventana y con tope de frames:

```powershell
ps2run games/sword/disc/SLES_537.68 --disc games/sword/disc.iso --frames 30000 `
  --press 300:cross:8 --press 600:cross:8 --press 900:cross:8 `
  --press 1400:left:8 --press 1500:cross:8 `
  --press 3000:cross:6 --press 3200:cross:6 --press 3400:cross:6 `
  --press 4000:cross:5 ... --press 19880:cross:5
# los pulsos de cruz van cada 120 frames desde 4000 hasta 19880 (pulsos de 5 frames)
# entorno: PS2_SPU2_VOICES=5 PS2_SPU2_COUNT=1 PS2_TRACE_ADMA=1
#           PS2_DUMP_AUDIO=work/audio-capture.wav
```

### Resultado

- WAV del chip: **82,99 s** (15.935.276 B a 48 kHz estéreo).
- Voces activas: máximo **3** (sustain), ninguna en release; el menú y el arranque de la
  cutscene no ejercitan el camino de efectos.
- La corrida **no llegó al prólogo**: se detuvo en el frame **4.219**.

```text
[ee] halted: missing code at 0x00154E80 (ra 0x0050F7BC)
[ee] stopped after 4219 frames, 24885290598 cycles: missing code at 0x00154E80
```

### Bloqueo: overlay de `0x154000` sin recompilar

- `games/sword/overlays/` tiene imágenes en `0x100000` (menú) y `0x1A1B00`
  (`_static_init`), pero **ninguna en `0x154000`**.
- `entries.txt` tiene 92.283 direcciones y **ninguna** cae en `0x154xxx`.
- La imagen `00100000_46030C2F.bin` (662.400 B = `0xA1B40`) cubre
  `0x100000..0x1A1B40`, así que **incluye** `0x154E80`, pero el código de esa dirección no
  fue traducido: no hay ninguna referencia a `154E80` en el C++ generado.

Es el mismo bloqueo que la Fase 4 del roadmap (misiones sin explorar), no un fallo de
audio. Sin ese overlay la captura local no alcanza el prólogo.

## Análisis estático del release (H1)

`Envelope::step()` (`runtime/src/iop/spu2.cpp:43-52`) calcula el decremento exponencial
como `delta = delta * level / 0x8000` con división entera. Como `delta` base para el
release es `-8`, la división trunca a 0 en cuanto `level < 4096`, y
`update_envelope()` solo cierra la voz con `level <= 0`.

Reproducción exacta de la fórmula (`scripts/spu2-envelope-check.py`):

```powershell
.\tools\python\python.exe -I scripts\spu2-envelope-check.py
```

```text
 adsr2 exp nivel final      pasos
0x00   False           0          2
0x00   True           1     200000
0x0B   False           0       4096
0x0B   True        4095     200000
0x0F   False           0      65536
0x0F   True        4095     200000

release exponencial estancado (tasas 0..15): 16/16
```

**Resultado**: las 16 tasas de release exponencial simuladas se estancan entre 1 y 4095 y
nunca llegan a 0; sin el bit exponencial, todas llegan a 0. Con 24 voces por core, 24
efectos de un disparo con release exponencial agotan el chip.

Esto confirma la **aritmética** de H1, no todavía su ocurrencia en el juego: falta la
captura en el prólogo.

## Estado de las hipótesis

| Hipótesis | Estado | Evidencia |
|---|---|---|
| H1 — fuga por release exponencial | **Mecanismo confirmado** (estático); ocurrencia en juego pendiente | `scripts/spu2-envelope-check.py` |
| H2 — DMA de samples a la RAM del SPU2 | Sin medir | requiere captura en prólogo |
| H3 — `ENDX`/`ENVX` vistos por el driver | Sin medir | requiere captura en prólogo |
| H4 — ruido del chip | Sin medir | requiere captura en prólogo |

## Próximos pasos

1. **Destrabar la captura**: registrar el overlay de `0x154000` (entradas + recompilado)
   o usar el `game.log` y el reporte F9 del reportante, que corren con su contenido ya
   preparado.
2. Con la captura, comparar `phase`/`env` antes y después del corte para confirmar o
   falsar H1 en el juego.
3. Recién entonces aplicar el cruce por cero del release y verificar el A/B.

## Reproducción

```powershell
# build (runtime + juego)
.\tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\runtime-native-3222956117
.\tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\native-sword ps2run

# captura (work/capture-audio.ps1 arma la secuencia completa)
powershell -NoProfile -ExecutionPolicy Bypass -File work\capture-audio.ps1
```

El script de captura queda en `work/` (ignorado) porque depende del contenido extraído;
la secuencia de botones y las variables están en esta página.
