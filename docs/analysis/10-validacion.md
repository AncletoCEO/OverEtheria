# Validación del runtime y del juego

> Medición del 2026-12-24 sobre Windows 11 (Intel i5-8350U, 16 GB), `ps2-native-recomp` en
> el commit pineado `263508314076fda7837b51434222578331047273` con
> `patches/ps2-native-recomp-sword.patch` aplicado. El clon `tools/ps2-native-recomp` y
> los artefactos de `work/` están ignorados: ningún contenido del juego entra en git.

## Línea base de tests (Fase 0)

Los tests unitarios del runtime se compilaron y ejecutaron desde el build del juego:

```powershell
tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\native-sword `
  ps2vuregtest ps2savetest ps2thbasetest ps2sifcmdtest ps2iopboundstest ps2discinputtest
```

| Test | Resultado | Tiempo | Resumen |
|---|---|---:|---|
| `ps2vuregtest` | 0 fallos | 0,3 s | Total test failures: 0 |
| `ps2savetest` | 0 fallos | 2,9 s | `save files: 39 of 39 checks passed` |
| `ps2thbasetest` | 0 fallos | 0,4 s | `thbase: 84 checks, 0 failed` |
| `ps2sifcmdtest` | 0 fallos | 0,4 s | `SIFCMD completion: 0 failed` |
| `ps2iopboundstest` | 0 fallos | 1,8 s | `iop bounds: 0 of 48 checks failed` |
| `ps2discinputtest` | 0 fallos | 0,4 s | `disc input: 0 failed of 32 checks` |

- `ps2autotests`: `--list` da 55 tests; los 55 están corridos y documentados más abajo
  (**54 PASS, 1 DIFF conocido**, 0 HANG/FAIL; 1325 s).

Checker de memory card (`test_memcard.py --checker-only`, caso 9), sin juego:

```powershell
tools\python\python.exe -I tools\ps2-native-recomp\scripts\test_memcard.py --checker-only
```

Pasan **8/8**: tarjeta formateada vacía, directorio raíz de dos clusters, byte dañado
(ECC), cadena FAT en bucle, cadena hacia un cluster libre, cadena de raíz corta, dos
archivos compartiendo cluster y cadena fuera de la tarjeta.

Suite completa de runtime (`test_memcard.py --game sword`, casos 1–9, incluye los de
ventana/Ctrl+Break/crash): **RESULT: all passed** (2026-12-24). Casos 1–5: la card se
escribe al terminar por `--frames`/halt (no por el timer de 50 frames), se cambia sólo
la página del marcador conservando el resto, si no se puede crear el `.tmp` la card
queda intacta y el timer normal escribe antes del fin; caso 6 cierre de ventana y caso
7 Ctrl+Break escriben la card; caso 8 el crash deja la card normal y escribe la nueva
en `card.crash.ps2`; caso 9 ECC/FAT 8/8. Casos manuales restantes: el guardado real
desde Modo Bonific. y su recarga con `Load Game` (documentados arriba) y el guardado
desde una partida nueva/tutorial (pendiente).

## Tests nuevos del repo (Fase 2)

`patches/ps2-native-recomp-sword.patch` crece con el estado actual: 10 archivos,
+472/−20, y aplica limpio con `git apply --check` sobre el commit pineado (verificado en
un worktree temporal).

### Tests C++ del runtime

```powershell
# build de tests sin GPU ni juego, con el runtime parcheado
tools\cmake\bin\cmake.exe -S tools\ps2-native-recomp -B tools\ps2-native-recomp\build\runtime-tests `
  -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/repos/etheria/tools/llvm-mingw/bin/clang++.exe `
  -DCMAKE_CXX_FLAGS="-mavx2 -ffp-contract=off" `
  -DCMAKE_MAKE_PROGRAM=C:/repos/etheria/tools/ninja/ninja.exe `
  -DPS2_WGPU_DIR=C:/repos/etheria/does-not-exist
tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\runtime-tests ps2spu2test ps2disctest
```

- **`ps2spu2test`** (`tests/spu2_envelope.cpp`, 0 fallos): la `Envelope::step()` vive en
  `runtime/src/iop/spu2_envelope.hpp` y la comparten runtime y test. Verifica:
  las 16 tasas de release exponencial llegan a 0 y terminan; por encima del piso la curva
  es idéntica a la fórmula original; desde 4095 (tasa `low=11`, base −8) el fix avanza
  exactamente un nivel por ciclo (4095 pasos); la fórmula sin fix se estanca en 4095;
  release lineal y ataque conservan su comportamiento; el nivel queda en `[0, 0x7FFF]`.
- **`ps2disctest`** (`tests/disc_folder.cpp`, 0 fallos): carpeta extraída con
  `0empty.bin` (vacío, omitido), `a.bin` (3000 B → sectores 16–17), `b.bin` (100 B →
  18), `sub/d.bin` (2500 B → 19–20): `find` con normalización (`cdrom0:\b.bin;1`),
  lecturas por sector, relleno de ceros tras el final, lectura **que cruza archivos**
  (sectores 17–18 y 19–20), lectura más allá del último sector (`false` + ceros), y
  `open()` fallido que cierra la carpeta (`is_open() == false` y `read()` false).

Dos defectos del modo carpeta quedaron corregidos por estos tests:

1. una lectura de varios sectores que cruzaba el final de un archivo rellenaba el resto
   con ceros en lugar de leer el siguiente archivo (`g_reader` ahora recorre sector a
   sector);
2. `close_folder()` no limpiaba `g_reader`/`g_size`/`g_index`/`g_indexed`, así que un
   `open()` fallido dejaba el estado anterior como si estuviera abierto (ahora lo limpia).

### Tests Python del pipeline

```powershell
tools\python\python.exe -m unittest discover -s tests\python -v
```

**18/18 en ~2,3 s**:

- `tests/python/test_mc_import_psu.py` (6): roundtrip sintético verificado con
  `mcformat.py check`, determinismo con `--date`, archivos de 0/1/1024/1025/5000 B,
  rechazo de PSU truncados/contadores inválidos, CLI que se niega a sobrescribir sin
  `--force`, y `--list` sin efectos.
- `tests/python/test_pipeline_scripts.py` (8): ELF32 sintético para
  `patch-elf-window.py` (PT_LOAD existente → ventana, slot ejecutable vacío reutilizado,
  fallo sin tocar el archivo, no-ELF); `register-overlay.py` sobre un `OL.BIN` sintético
  (imagen completa, tabla `_static_init`, entradas del rango de texto); y
  `make-overlay-entries.py` (cabecera válida y rechazos).
- `tests/python/test_extract_disc.py` (4): ISO 9660 mínimo (PVD, `SYSTEM.CNF`, `OL.BIN`
  en dos sectores, raíz + subdirectorio, `INNER.TXT` en dos sectores): extracción y
  `.extracted` (serial/bytes/archivos), `--progress-base/--progress-end`, skip por
  tamaño + `--force`, `--pick` (case-insensitive) y rechazo de ISO inválido.

### ps2autotests (suite sintética ISC)

`ps2autotests` necesita el Python del sistema (el embebido no agrega el directorio del
script a `sys.path`) y `ninja`, `clang` y `cmake` en el `PATH`:

```powershell
set "PATH=C:\repos\etheria\tools\ninja;C:\repos\etheria\tools\llvm-mingw\bin;C:\repos\etheria\tools\cmake\bin;%PATH%"
python tools\ps2-native-recomp\scripts\autotests.py cpu-ee-alu --jobs 1 --timeout 420
```

Resultado de la corrida base (2026-12-24):

- `cpu/ee/alu`: **PASS**, 787/787 líneas, 56 frames, 64,4 s (disc 1,1 s; explore 61,4 s;
  build 0,6 s); sin syscalls/warnings/iop_missing; `rev 2635083+local`.
- `dma/dmac/cpcond`: **PASS**, 8/8 líneas, 0 frames, 23,1 s (disc 2,3 s; explore 18,1 s;
  build 0,6 s); sin syscalls/warnings/iop_missing; `rev 2635083+local`.
- `cpu/ee/fpu/arithmetic`: **PASS**, 293/293 líneas, 48 frames, 35,0 s (6,3 s en la
  segunda corrida con build cacheado); sin syscalls/warnings/iop_missing.
- `cpu/ee/muldiv`: **PASS**, 498/498 líneas, 53 frames, 30,9 s.
- `dma/dmac/tagintr`: **PASS**, 10/10 líneas, 0 frames, 28,9 s.
- `memory/ee/default`: **PASS**, 13/13 líneas, 0 frames, 26,6 s.
- `kernel/ee/thread/*` (8 suites: `delete` 21/21, `exit` 11/11, `resume` 17/17,
  `sleep` 4/4, `stat` 23/23, `suspend` 18/18, `terminate` 20/20, `wakeup` 18/18):
  **8 PASS**, 0 frames cada una, 187,8 s en total (22,5–24,9 s cada una); sin
  syscalls/warnings/iop_missing. Las APIs básicas de hilos del EE responden bien; no
  explican por sí solas el cuelgue headless single-thread (que necesita frames).
- `vu-*` (7 suites): **6 PASS + 1 DIFF conocido** (218,2 s): `vu/games/triace` 5/5
  (34,4 s), `vu/lower/branch` 4/4 (27,1 s), `vu/lower/fdivdelay` 350/350 (26,7 s),
  `vu/lower/integer` 167/167 (29,0 s), `vu/lower/random` 53/53 (30,5 s),
  `vu/upper/clip` 32/32 (27,0 s); `vu/lower/efu` **DIFF** (43,5 s, 223 líneas, 13
  difieren; primera en línea 98: esperado `ERCPR CVF_GARBAGE2: a03c98eb/-0.00`, obtenido
  `a03c98ea/-0.00`). Es el único test en `KNOWN_DIFF` de `autotests.py` (bits basura de
  EFU); sin syscalls/warnings/iop_missing.
- `cpu/ee_simd/*` (6 suites): **6 PASS** (139,0 s): `arithmetic` 744/744 (23,7 s),
  `compare` 182/182 (20,4 s), `funnel` 46/46 (20,8 s), `logic` 400/400 (22,0 s),
  `muldiv` 770/770 (27,9 s), `shuffle` 626/626 (23,8 s); sin
  syscalls/warnings/iop_missing.
- `cpu/ee_fpu/*` restantes (8 suites nuevas): **8 PASS** (177,6 s): `branch` 26/26
  (18,2 s), `branchdelay` 4/4 (33,6 s), `compare` 170/170 (20,1 s), `convert` 70/70
  (19,4 s), `fcr` 53/53 (19,4 s), `muldiv` 360/360 (26,4 s), `sqrt` 66/66 (19,9 s),
  `transfer` 26/26 (20,6 s); sin syscalls/warnings/iop_missing.
- `cpu/ee` restantes (5 suites): **5 PASS** (102,0 s): `branch` 326/326 (19,6 s),
  `branchdelay` 13/13 (23,7 s), `lsu` 171/171 (19,7 s), `lsudelay` 3/3 (18,8 s) y
  `cop0/performance` 13/13 (20,2 s); sin syscalls/warnings/iop_missing.
- `dma/spr` y `dma/vif` (9 suites nuevas): **9 PASS** (201,2 s): `spr/chain` 25/25
  (21,1 s), `spr/interleave` 629/629 (22,5 s), `spr/normal` 36/36 (21,5 s),
  `vif/basic` 12/12 (21,3 s), `vif/intstall` 18/18 (22,7 s), `vif/mskpath3` 5/5
  (22,1 s), `vif/stcycl` 510/510 (22,3 s), `vif/stmod` 134/134 (24,2 s),
  `vif/unpack` 56/56 (23,5 s); sin syscalls/warnings/iop_missing.
- Restantes 6 suites: **6 PASS** (119,2 s): `cpu/vu0_macro/integer` 118/118 (18,9 s),
  `cpu/vu0_macro/transfer` 36/36 (19,4 s), `gs/label` 4/4 (20,1 s), `gs/signal` 4/4
  (20,9 s), `kernel/ee/interrupt/dmac_order` 9/9 (19,4 s) y
  `kernel/ee/interrupt/intc_order` 10/10 (20,5 s); sin
  syscalls/warnings/iop_missing.
- Resultado final de los **55/55** (`--summary` reconstruido desde los `result.json`):
  **54 PASS, 1 DIFF (conocido, `vu/lower/efu`), 0 HANG, 0 FAIL** (1325 s de suma).
  Todas las suites se corrieron el 2026-12-24 con el mismo comando (`--jobs 1
  --timeout 420`), sin syscalls/warnings/iop_missing. **Decisión (2026-12-25)**:
  se acepta el DIFF de EFU como conocido (`KNOWN_DIFF`), no se corrigen los últimos
  bits. Las 13 líneas difieren en los bits bajos de ERCPR/ERLENG/ERSQRT/ESIN
  (p. ej. `a03c98eb`→`ea`, `3e594cb0`→`af`); el resto 54 suites pasan y 0 HANG/FAIL.
  Replicar esos últimos bits exigiría calcar la LUT/aproximación de hardware del VU sin
  efecto observable en el juego; si aparece un patrón que afecte gameplay se revisa.

## Save al 100 % e importador (Fase 1)

> Métricas de frames (histograma, dHash/aHash, SSIM/RMSE) y línea base de video 4:3/16:9:
> ver `docs/analysis/07-runtime-nativo.md` §Línea base de video.

Fuente local (nunca en git):
`C:\Users\tendo\OneDrive\barkley\sword_of_etheria_pal.zip` → `BESLES-53768OZSAV.psu`.

```powershell
# extraído a work/save (ignorado)
tools\python\python.exe scripts\mc-import-psu.py --list work\save\BESLES-53768OZSAV.psu
tools\python\python.exe scripts\mc-import-psu.py work\save\BESLES-53768OZSAV.psu work\memcard-100.ps2 --force
tools\python\python.exe tools\ps2-native-recomp\scripts\mcformat.py check work\memcard-100.ps2
```

- PSU: 159.232 B, SHA-256
  `a076005cf99270172c360f0385bf9878189a83286f1c3076acd6ca45d54accc1`, 16 entradas
  (`.`, `..`, 14 archivos): `icon.sys` 964 B, `slime1.ico` 62.786 B,
  `BESLES-53768OZSAV` 6.460 B (datos de la partida) y `save0001`…`save0011` 6.460 B
  (placeholders vacíos idénticos).
- Formato verificado: cabecera de 512 B + entrada `.`/`..` + por cada archivo una entrada
  de 512 B seguida de sus datos alineados a 1024 B con `0xFF`.
- Tarjeta generada `work/memcard-100.ps2`: 8.650.752 B, 157/8135 clusters, fecha
  2017-02-10 18:07:28. `mcformat.py check`: **RESULT: fine** — 2 directorios, 14
  archivos, cadena raíz de 2 clusters, 381 páginas con ECC válido, 16003 borradas, 0
  dañadas.

### Load Game en el juego

Con `--memcard work/memcard-100.ps2` el runtime registra `[mc] card in slot 1` y el juego
lista la partida. Secuencia medida con pulsos por frame (headless salvo indicación):

| Frame | Pulsos | Pantalla |
|---|---|---|
| 400/600/1000 | `left`, `cross`, `cross` | prueba NTSC y menú de idioma (inglés; en la corrida de prueba se confirmó Español con `up` + `cross` en 3400/3600) |
| 4800 | `start` | menú principal: `Nueva part` / `Cargar part` (cursor en Cargar part) |
| 4950 | `cross` | lista de partidas: `01/12`, `NO.01 — Desde el principio — 36:02`, `2017.02.10 18:07`, e iconos |
| 5150 | `cross` | menú de modos: `Salir / Guardar / Modo Historia / Modo Bonific. / Aventura de secuaces` |
| 5450 | `cross` | `Modo Historia / Nueva` |
| 5650 | `cross` | logo Konami → `Prólogo` → cutscene con retratos (Almira, Caín, León) |

Savestates de referencia en `work/` (46 MB cada uno; no versionar):

| Archivo | Frame | Estado |
|---|---:|---|
| `state-menu.state` | 4900 | menú principal con la tarjeta presente (cursor en Cargar part) |
| `state-loadlist.state` | 5150 | lista `01/12` con `NO.01` disponible |
| `state-modes.state` | 5350 | menú de modos |
| `state-win.state` | 11950 | prólogo en curso tras la cutscene/escena 3D (con `--window`) |
| `state-play.state` | 19900 | gameplay: combate del Prólogo con HUD (`TIEMPO`, barras), guardado con `--window` |

### Guardado real desde `Modo Bonific.` (copia de la card 100 %)

- Tarjeta de prueba: copia `work\memcard-100.ps2` → `work\memcard-save-test.ps2`
  (`mcformat.py check` antes: `RESULT: fine`, 2 dirs, 14 files, 157 clusters).
- Secuencia headless desde `state-modes.state` (5350): `down` 5450 + `cross` 5700
  entra a Modo Bonific.; `down` 6100/6200/6300/6400 baja hasta **Guardar** y `cross`
  6600 abre la lista (`NO.01 — Desde el principio — 36:02`; frame 7000); `cross` 7200
  abre `¿Desea sobreescribir?`; `left` 7500 selecciona **Sí** (frame 7600) y `cross`
  7700 confirma → frame 8600 **«Guardar completado.»** (`work\save-confirm\`). Corrida
  `work\save-confirm.json`: **PASS** 8800 frames en 25,72 s (134,15 fps), sin halt;
  `card_use`: **1715 page reads, 99 page writes, 9 block erases**. (El primer intento
  sin `left` dejó `No` seleccionado: `work\save-test.json`, 0 page writes.)
- Después: `mcformat.py check` → `RESULT: fine` (2 dirs, 14 files, 157 clusters);
  archivo de 8.650.752 B con SHA-256 `694afd4a026bf94d…` → `dd3c11a97e467b43…` y mtime
  nuevo: la card cambió sin corromper las entradas existentes.
- **Recarga desde el título** (`work\save-load.json`): nuevo proceso con
  `work\memcard-save-test.ps2` y `state-menu.state` (4900) → `cross` 4950 abre la lista
  y `cross` 5150 carga: frame 5100 muestra `NO.01 — Desde el principio` con fecha
  `2026.12.25 13:49` y tiempo **36:03** (antes 36:02), frame 5450 el menú de modos
  (`Salir / Guardar / Modo Historia / Modo Bonific. / Aventura de secuaces`).
  **PASS** 5800 frames en 6,12 s (147,18 fps); `card_use`: 1035 page reads, 0 writes,
  0 erases; capturas en `work\save-load\`.

### Gameplay desde el save 100 %

Continuando con `--window` desde `state-win.state` (11950) y pulsos de `cross` cada 110
frames (12100, 12210, …, 19690), 20000 frames en total:

```powershell
# build/native-sword/ps2run.exe games/sword/disc/SLES_537.68 --disc games/sword/disc.iso
#   --memcard C:\repos\etheria\work\memcard-100.ps2
#   --load-state C:\repos\etheria\work\state-win.state --frames 20000 --window
#   --save-state 19900:C:\repos\etheria\work\state-play.state
#   --frames-dir work\play-win2 --frame-every 0 --frame-at 13000 --frame-at 14500
#   --frame-at 16000 --frame-at 17500 --frame-at 19000 --frame-at 19900
#   --press 12100:cross:5 ... (cada 110 frames hasta 19690)
```

| Frame | Evidencia |
|---|---|
| 14500 | HUD de combate: `TIEMPO 00:00:25`, `x 0`, barras, personaje atacando a enemigos |
| 16000 | `TIEMPO 00:00:50`, magia/efectos y objetivo resaltado |
| 17500 | `TIEMPO 00:01:15`, ataque `Enlac!!`, marcador de enemigo |
| 19900 | `TIEMPO 00:01:52`, combate en curso; `state-play.state` guardado (46.238.672 B) |

La corrida terminó a los 20000 frames (`[ee] stopped after 20000 frames`) sin
`missing code`, y el log registra avisos normales de `[audio] the sound ran dry at frame
…` porque la ejecución va más lenta que tiempo real. Queda recorrido desde el título
(4900) → menús → Prólogo → gameplay en ~9600 frames (~4 minutos con ventana). La
selección de misión/mapa y las misiones posteriores al Prólogo no se exploraron todavía.

**Lección de reproducibilidad**: un savestate guardado en el mismo frame de una
transición (`5750`, durante `cross`) quedó inservible: la corrida que lo cargó avanzó la
cutscene hasta ~6500 y luego giró en falso sin avanzar frames. Se eliminó; los estados
estables se guardan lejos de un pulso (p. ej., 40–50 frames después).

### Input de combate, cámara y replay

Corrida con `--window` desde `state-play.state` (19900), `--record`
`work/gameplay-record.inputs`, 21200 frames:

- `square` en 20050/20120/20190: combo visible (pose de ataque en el frame 20200).
- `lx` 255 en 20300 / 0 en 20500: movimiento lateral del personaje (frame 20400).
- `rx` 255 en 20650 / `ry` 0 en 20850: la cámara gira y encuadra desde otro ángulo
  (frames 20800 y 21000).
- Grabación: `work/gameplay-record.inputs` (2325 B) con su copia de tarjeta
  `gameplay-record.inputs.ps2`; cabecera `start state state-play.state frame 19900`.

Reproducción headless (el gameplay headless no se cuelga; el colgado es de la cutscene):

```bash
python tools/ps2-native-recomp/scripts/replay.py C:\repos\etheria\work\gameplay-record.inputs \
  --state C:\repos\etheria\work\state-play.state --game sword --log C:\repos\etheria\work\replay.log
```

Resultado: `[replay] same to the end: frames 19900 to 21200, 87 checkpoints all equal` →
**RESULT: same to the end** (exit 0). Queda habilitado el gate de regresión por replay.

### Input de combate, movimiento y cámara en Capítulo 1 (PAL)

Desde `state-chapter1.state` (frame 13000) con `--window` y `--memcard
work\memcard-100.ps2`: `square` en 13060/13120/13180, `lx 255` en 13300 (60 frames),
`lx 0` en 13440 (60 frames), `rx 255` en 13600 (60 frames), 13800 frames totales
(`work\chapter1-input.json` **PASS**, 22,42 s, 35,68 fps, 6 capturas):

- `work\chapter1-input\frame_13200.ppm`: pose/ataque tras el combo
  (13050→13200: SSIM 0,45045, RMSE 30,84, dHash 28, aHash 24).
- `frame_13380.ppm`: personaje desplazado por `lx`
  (13200→13380: SSIM 0,35167, RMSE 34,95, dHash 31, aHash 24).
- `frame_13700.ppm`: cámara girada y ataque con efecto púrpura
  (13550→13700: SSIM 0,10365, RMSE 37,29, dHash 26, aHash 32).

### Medición del tick del juego (PAL 50 Hz vs NTSC 60 Hz)

Método: desde `state-chapter1.state` (frame 13000), corrida de 600 frames (hasta
13600) con `--window` y `--memcard work\memcard-100.ps2`, una vez con `--pal` y otra
con `--ntsc`; capturas en 13050 y 13600 (550 frames de intervalo) y lectura de ciclos
en el log. En el runtime, `frame_cycles() = kEeClock / (pal ? 50 : 60)` con
`kEeClock = 294.912.000` (`runtime/src/system.cpp:142`).

| Corrida | HUD 13050 → 13600 | Tick emulado | Δ ciclos totales / 600 | fps reales |
|---|---|---:|---:|---:|
| `--pal` (`work\tick-pal.json`) | `00:00:38` → `00:00:49` (+11 s) | **50 Hz** (550/50 = 11,0 s) | Δ(PAL−NTSC)/600 = 981.402 vs 983.040 teórico (99,83 %) | 34,95 (17,17 s) |
| `--ntsc` (`work\tick-ntsc.json`) | `00:00:38` → `00:00:47` (+9 s) | **60 Hz** (550/60 = 9,17 s) | — | 34,48 (17,40 s) |

Conclusión: el tick lógico emulado sigue exactamente el modo de video (50 Hz PAL /
60 Hz NTSC) y el reloj del HUD lo confirma. El throughput real en ventana rondó
**~35 fps** en ambos (≈70 % de tiempo real a 50 Hz y ≈58 % a 60 Hz). Logs y capturas
en `work\tick-pal.*` y `work\tick-ntsc.*` (imágenes PPM/PNG).

### Menú de modos y selección de etapa (save 100 %)

Desde `state-modes.state` (5350) en headless:

- `down` en 5450 y `cross` en 5700 entra a **Modo Bonific.** (`work/mode-bonus.json`
  **PASS**): submenú `Selecc. etapa / Objetos / Equipo / Opciones / Guardar / Volver`, con
  moneda 6.872.844, 20 objetos y Fiel/Galumn/Almira a Nv. PS 8 / Nv. at. 8 (frame 6300).
- `cross` en 6300 entra a **Selecc. etapa** (`work/stage-select.json` **PASS**): tarjetas
  de capítulos con récord y tiempo (Cap. 1 `Despertar` 0:00:39, Cap. 2
  `Espada de la rebelión` 0:05:00, Cap. 3 `Tierra sagrada` 0:09:36, Cap. 4
  `El líder de los Enviados` 0:08:57, …; frame 7100). Savestate estable
  `work/state-stages.state` en el frame 7300 (`work/stage-state.json` **PASS**).
- `down` en 7500 y `cross` en 7700 sobre Capítulo 2 abre el selector de nivel
  (`Sel. niv.: Fácil / Normal / Difícil`; frames 7800 y 8900, `work\chapter2.json`
  **PASS**). `cross` en 8000 confirma `Normal` y abre la **selección de personaje** en
  dos pasos (`Jugador: Fiel` → `Aliados: Galumn` → `OK`; frames 8200/10000,
  `work\chapter2b.json`/`chapter2c.json` **PASS**, 12000 frames). `cross` en 8800 (Fiel),
  9600 (Galumn) y 10400 (OK) inicia el capítulo (`work\chapter2d.json` **PASS**,
  15500 frames, 26,57 fps promedio con ventana):
  - al frame 10618 el juego pide código en `0x0015E000`; `[ee-live]` traduce y enlaza en
    vivo el módulo nuevo (114 entry points, 3.800 punteros, 76.096 instrucciones,
    33 archivos, 10,1 s) y compila 2 programas VU (`[vu-live]`, 8,2 s) sin `missing code`;
  - al frame 12000 ya está en la **misión del Capítulo 2**: campo abierto, Fiel con
    espada, perro aliado, HUD `TIEMPO 00:00:07`, barras y etiqueta «Misión»;
  - `state-chapter2.state` guardado en el frame 13000 (`work\chapter2-state.json`
    **PASS**, 13100 frames, 32,86 fps) y las ventanas/overlays en vivo quedan cacheados en
    `games/sword/ee-live` y `vu1-live`.
- **Capítulo 1**: desde `state-stages.state` (cursor en Cap. 1), `cross` en 7500/8000
  (selector de nivel) → selección de personaje (Fiel/Galumn; frame 8200), `cross` en
  8800/9600/10400 → misión (`work\chapter1.json` **PASS**, 13500 frames, 31,98 fps):
  al frame 11000 se ve gameplay con HUD `ALMIRA`, `TIEMPO 00:00:04`, etiqueta «Misión»,
  Fiel combatiendo en un pueblo; no hizo falta traducción nueva (9 ventanas cachecadas).
  `state-chapter1.state` guardado en el frame 13000.
- **Capítulo 3 (`Tierra sagrada`, save 100 %)**: desde `state-stages.state`, `down` en
  7500/7600 (Cap. 3), `cross` en 7800 (muestra `Sel. niv.` con `Normal`), 8100, 8900,
  9700, 10500 y 10800 (selección Fiel/Galumn/Almira + `OK`). Primer intento
  `work\chapter3.json` **PASS** (13500 frames, 118,4 s, 52,36 fps): frame 8000 con
  Capítulo 3 seleccionado y `Sel. niv. Normal`, frames 9000/13000 en selección de
  personaje (`Jugador: Fiel`, `Aliados: Galumn/Almira`, `OK`). Segunda corrida
  `work\chapter3d.json` **PASS** (14200 frames, 139,9 s, 49,32 fps, loaded 7300) con
  `cross` 10800 extra entra a la **misión**: frame 12000 con HUD y `TIEMPO 00:00:00`
  (`x 0`), frame 14200 con `TIEMPO 00:00:37`, `x 30`, `+10` tras `square`
  12800/12900/13000, `lx 255` 13100 y `rx 255` 13300; comparaciones de frames en
  `work\chapter3d\`: 12800→13600 SSIM 0,66397/RMSE 32,01, 13600→14200
  SSIM 0,42553/RMSE 41,37.
- **Capítulo 4 (`El líder de los Enviados`, save 100 %)**: `down` en 7500/7600/7700
  selecciona Cap. 4; `cross` en 7900 abre `Sel. niv.` con `Normal` y 8200/9000/9800/
  10600/10900 atraviesan la selección de personaje hasta la misión
  (`work\chapter4.json` **PASS**, 14500 frames, 150,95 s, 47,70 fps, loaded 7300):
  frame 8000 con Capítulo 4 + `Normal`; frames 13000/14500 en la misión con HUD,
  `TIEMPO 00:00:15 → 00:00:40`, `x 0` y contador 12 (`work\chapter4\`, 6 capturas).
- **Capítulo 5 (`Oraciones olvidadas`, save 100 %)**: un `down` más (7500/7600/7700/7800)
  selecciona Cap. 5 y `cross` en 8000/8300/9100/9900/10700/11000 atraviesa nivel Normal
  y selección de personaje (`work\chapter5.json` **PASS**, 14600 frames, 157,14 s,
  46,46 fps, loaded 7300): frame 8100 con Capítulo 5 + `Normal`, frames 8400/9300 con
  Fiel/Galumn, frame 12000 tarjeta `Capítulo 5 / Oraciones olvidadas` y frames
  13000/14600 en la misión con HUD `TIEMPO 00:00:13 → 00:00:40`, `x 0`, objetivo
  `8 Niño(s)` y minimapa (`work\chapter5\`, 6 capturas).
- **Capítulo 6 (`El nuevo OZ`, save 100 %)**: dos `down` más que Cap. 1
  (7500/7600/7700/7800/7900) seleccionan Cap. 6 y `cross` en
  8100/8400/9200/10000/10800/11100 atraviesan Normal y personajes
  (`work\chapter6.json` **PASS**, 14700 frames, 162,37 s, 45,57 fps, loaded 7300):
  frame 8200 con Capítulo 6 + `Normal`, 8500/9400 Fiel/Galumn, 12100 tarjeta
  `Capítulo 6 / El nuevo OZ`, y 13100/14700 en la misión con HUD `TIEMPO 00:00:13 →
  00:00:40`, `x 0`, enemigos y minimapa (`work\chapter6\`, 6 capturas).
- **Capítulo 7 (`Theologia`, save 100 %)**: tres `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000) seleccionan Cap. 7 y `cross` en
  8200/8500/9300/10100/10900/11200 atraviesan Normal y personajes
  (`work\chapter7.json` **PASS**, 14800 frames, 159,14 s, 47,13 fps, loaded 7300):
  frame 8300 con Capítulo 7 + `Normal`, 8600/9500 Fiel/Galumn, 12200 tarjeta
  `Capítulo 7 / Theologia`, y 13200/14800 en la misión con HUD `TIEMPO 00:00:13 →
  00:00:40`, `x 0`, contador 24 y minimapa (`work\chapter7\`, 6 capturas).
- **Capítulo 8 (`Manifestación`, save 100 %)**: cuatro `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000/8100) seleccionan Cap. 8 y `cross` en
  8300/8600/9400/10200/11000/11300 atraviesan Normal y personajes
  (`work\chapter8.json` **PASS**, 14900 frames, 168,51 s, 45,10 fps, loaded 7300):
  frame 8400 con Capítulo 8 + `Normal`, 8700/9600 Fiel/Galumn, 12300 tarjeta
  `Capítulo 8 / Manifestación`, y 13300/14900 en la misión con HUD `TIEMPO 00:00:13 →
  00:00:40`, `x 0`, enemigos y minimapa (`work\chapter8\`, 6 capturas).
- **Capítulo 9 (`Un paseo por el Purgatorio`, save 100 %)**: cinco `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000/8100/8200) seleccionan Cap. 9 y `cross` en
  8400/8700/9500/10300/11100/11400 atraviesan Normal y personajes
  (`work\chapter9.json` **PASS**, 15000 frames, 154,15 s, 49,95 fps, loaded 7300):
  frame 8500 con Capítulo 9 + `Normal`, 8800/9700 Fiel/Galumn, 12400 tarjeta
  `Capítulo 9 / Un paseo por el Purgatorio`, y 13400/15000 en la misión con HUD
  `TIEMPO 00:00:02 → 00:00:45`, `x 0`, etiqueta `Buscar y dest…` y minimapa
  (`work\chapter9\`, 6 capturas).
- **Capítulo 10 (`Experimentos`, save 100 %)**: seis `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000/8100/8200/8300) seleccionan Cap. 10 y `cross` en
  8500/8800/9600/10400/11200/11500 atraviesan Normal y personajes
  (`work\chapter10.json` **PASS**, 15100 frames, 157,66 s, 49,47 fps, loaded 7300):
  frame 8600 con Capítulo 10 + `Normal`, 8900/9800 Fiel/Galumn, 12500 tarjeta
  `Capítulo 10 / Experimentos`, y 13500/15100 en la misión con HUD `TIEMPO 00:00:13 →
  00:00:40`, `x 0` y minimapa (`work\chapter10\`, 6 capturas).
- **Capítulo 11 (`Objetivo confirmado`, save 100 %)**: siete `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000/8100/8200/8300/8400) seleccionan Cap. 11 y `cross`
  en 8600/8900/9700/10500/11300/11600 atraviesan Normal y personajes
  (`work\chapter11.json` **PASS**, 15200 frames, 172,53 s, 45,79 fps, loaded 7300):
  frame 8700 con Capítulo 11 + `Normal`, 9000/9900 Fiel/Galumn, 12600 tarjeta
  `Capítulo 11 / Objetivo confirmado`, y 13600/15200 en la misión con HUD
  `TIEMPO 00:00:14 → 00:00:40`, `x 0`, objetivo `31 unid. Vidas` y minimapa
  (`work\chapter11\`, 6 capturas).
- **Capítulo 12 (`Amigo perdido`, save 100 %)**: ocho `down` más que Cap. 1
  (7500/7600/7700/7800/7900/8000/8100/8200/8300/8400/8500) seleccionan Cap. 12 y
  `cross` en 8700/9000/9800/10600/11400/11700 atraviesan Normal y personajes
  (`work\chapter12.json` **PASS**, 15300 frames, 168,21 s, 47,56 fps, loaded 7300):
  frame 8800 con Capítulo 12 + `Normal`, 9100/10000 Fiel/Galumn, 12700 tarjeta
  `Capítulo 12 / Amigo perdido`, y 13700/15300 en la misión con HUD `TIEMPO 00:00:13 →
  00:00:40`, `x 0` y minimapa (`work\chapter12\`, 6 capturas).
- **Capítulo 13 (`Ilusiones que se desmoronan`, save 100 %)**: nueve `down` más que
  Cap. 1 (7500…8600) seleccionan Cap. 13 (confirmado con sondeo headless
  `work\chapter13-probe.json` PASS 8900 frames) y `cross` en
  8800/9100/9900/10700/11500/11800 atraviesan Normal y personajes
  (`work\chapter13.json` **PASS**, 15400 frames, 171,84 s, 47,14 fps, loaded 7300):
  frame 8900 con Capítulo 13 + `Normal`, 9200/10100 Fiel/Galumn, 12800 tarjeta
  `Capítulo 13 / Ilusiones que se desmoronan`, y 13800/15400 en la misión con HUD
  `TIEMPO 00:00:13 → 00:00:40`, `x 0` y minimapa (`work\chapter13\`, 6 capturas).
- **Capítulo 14 (`Laberinto`, save 100 %)**: diez `down` más que Cap. 1
  (7500…8700) seleccionan Cap. 14 (sondeo headless `work\chapter14-probe.json` PASS 9000
  frames) y `cross` en 8900/9200/10000/10800/11600/11900 atraviesan Normal y personajes
  (`work\chapter14.json` **PASS**, 15500 frames, 190,13 s, 43,13 fps, loaded 7300):
  frame 9000 con Capítulo 14 + `Normal`, 9300/10200 Fiel/Galumn, 12900 tarjeta
  `Capítulo 14 / Laberinto`, y 13900/15500 en la misión con HUD `TIEMPO 00:00:14 →
  00:00:40`, `x 0 → x 50`, contador 8, barra de vida bajando y combate activo
  (`work\chapter14\`, 6 capturas).
- **Capítulo 15 (`Fin de la corriente oscura`, save 100 %)**: once `down` más que Cap. 1
  (7500…8800) seleccionan Cap. 15 (sondeo headless `work\chapter15-probe.json` PASS 9100
  frames) y `cross` en 9000/9300/10100/10900/11700/12000 atraviesan Normal y personajes
  (`work\chapter15.json` **PASS**, 15600 frames, 177,34 s, 46,80 fps, loaded 7300):
  frame 9100 con Capítulo 15 + `Normal`, 9400/10300 Fiel/Galumn, 13000 tarjeta
  `Capítulo 15 / Fin de la corriente oscura`, y 14000/15600 en la misión con HUD
  `TIEMPO 00:00:13 → 00:00:39`, etiqueta `Misión`, `x 0`, combate activo y prompt
  `¡AHORA!` (`work\chapter15\`, 6 capturas).
- **Capítulo 16 (`Venganza y redención`, save 100 %)**: doce `down` más que Cap. 1
  (7500…8900) seleccionan Cap. 16 (sondeo headless `work\chapter16-probe.json` PASS 9200
  frames) y `cross` en 9100/9400/10200/11000/11800/12100 atraviesan Normal y personajes
  (`work\chapter16.json` **PASS**, 15700 frames, 176,23 s, 47,66 fps, loaded 7300):
  frame 9200 con Capítulo 16 + `Normal`, 9500/10400 Fiel/Galumn, 13100 tarjeta
  `Capítulo 16 / Venganza y redención`, y 14100/15700 en la misión con HUD
  `TIEMPO 00:00:12 → 00:00:39`, etiqueta `Misión`, `x 0` y minimapa
  (`work\chapter16\`, 6 capturas).
- **Capítulo 17 (`El ataque de la nada`, save 100 %)**: trece `down` más que Cap. 1
  (7500…9000) seleccionan Cap. 17 (sondeo headless `work\chapter17-probe.json` PASS 9300
  frames) y `cross` en 9200/9500/10300/11100/11900/12200 atraviesan Normal y personajes
  (`work\chapter17.json` **PASS**, 15800 frames, 197,08 s, 43,13 fps, loaded 7300):
  frame 9300 con Capítulo 17 + `Normal`, 9600/10500 Fiel/Galumn, 13200 tarjeta
  `Capítulo 17 / El ataque de la nada`, y 14200/15800 en la misión con HUD
  `TIEMPO 00:00:13 → 00:00:40`, `x 0`, combate activo y minimapa
  (`work\chapter17\`, 6 capturas).
- **Capítulo 18 (`Las ofrendas de los puros`, save 100 %)**: catorce `down` más que
  Cap. 1 (7500…9100) seleccionan Cap. 18 (sondeo headless `work\chapter18-probe.json`
  PASS 9400 frames) y `cross` en 9300/9600/10400/11200/12000/12300 atraviesan Normal y
  personajes (`work\chapter18.json` **PASS**, 15900 frames, 192,32 s, 44,72 fps,
  loaded 7300): frame 9400 con Capítulo 18 + `Normal`, 9700/10600 Fiel/Galumn, 13300
  tarjeta `Capítulo 18 / Las ofrendas de los puros`, y 14300/15900 en la misión con HUD
  `TIEMPO 00:00:13 → 00:00:40`, `x 0`, objetivo `000`, enemigos y minimapa
  (`work\chapter18\`, 6 capturas).
- **Capítulo 19 (`Canción de destrucción`, save 100 %)**: `down` en 7500…9200
  (18 presses) seleccionan Cap. 19 (sondeo headless `work\chapter19-probe.json`
  PASS 9500 frames) y `cross` en
  9400/9700/10500/11300/12100/12400 atraviesan Normal y personajes
  (`work\chapter19.json` **PASS**, 16000 frames, 207,14 s, 42,0 fps, loaded 7300):
  frame 9500 con Capítulo 19 + `Normal`, 9800/10700 Fiel/Galumn, 13400 tarjeta
  `Capítulo 19 / Canción de destrucción`, y 14400/16000 en la misión con HUD
  `DOROTHY`, `TIEMPO 00:00:12 → 00:00:39`, `x 0` y minimapa
  (`work\chapter19\`, 6 capturas).
- **Capítulo 19 (`El último deseo`, save 100 %)**: un `down` más (7500…9300, 19
  presses) selecciona la segunda entrada de Capítulo 19 (sondeo headless
  `work\chapter19b-probe.json` PASS 9700 frames) y `cross` en
  9500/9800/10600/11400/12200/12500 atraviesan Normal y personajes
  (`work\chapter19b.json` **PASS**, 16200 frames, 208,94 s, 42,6 fps, loaded 7300):
  frame 9600 con `Capítulo 19 / El último deseo` + `Normal`, 9900/10800
  Fiel/Galumn, 13500 tarjeta `Capítulo 19 / El último deseo`, y 14500/16200 en la
  misión con HUD `PRAESTIGIATORES`, `TIEMPO 00:00:13 → 00:00:41`, `x 0` y minimapa
  (`work\chapter19b\`, 6 capturas).
- **Capítulo 19 (`Dorothy`, save 100 %)**: dos `down` más que Cap. 19 original
  (7500…9400, 20 presses) seleccionan la tercera entrada de Capítulo 19 (sondeo
  headless `work\chapter19c-probe.json` PASS 9800 frames) y `cross` en
  9600/9900/10700/11500/12300/12600 atraviesan Normal y personajes
  (`work\chapter19c.json` **PASS**, 16300 frames, 202,38 s, 44,47 fps, loaded 7300):
  frame 9700 con `Capítulo 19 / Dorothy` + `Normal`, 10000/10900 Fiel/Galumn, 13600
  tarjeta `Capítulo 19 / Dorothy`, y 14600/16300 en la misión con HUD
  `PRAESTIGIATORES`, `TIEMPO 00:00:13 → 00:00:41`, `x 0`, combate activo y minimapa
  (`work\chapter19c\`, 6 capturas).
- **Capítulo 20 (`Viento de luz`, save 100 %)**: un `down` más (7500…9500, 21
  presses) selecciona Capítulo 20 (sondeo headless `work\chapter20-probe.json` PASS
  9900 frames) y `cross` en 9700/10000/10800/11600/12400/12700 atraviesan Normal y
  personajes (`work\chapter20.json` **PASS**, 16400 frames, 220,57 s, 41,26 fps,
  loaded 7300): frame 9800 con `Capítulo 20 / Viento de luz` + `Normal`, 10100/11000
  Fiel/Galumn, 13700 tarjeta `Capítulo 20 / Viento de luz`, y 14700/16400 en la
  misión con HUD `ATHEUS`, `TIEMPO 00:00:13 → 00:00:41`, `x 0`, prompt `¡AHORA!` y
  minimapa (`work\chapter20\`, 6 capturas).
- **Etapa extra (`Soldados de OZ!`, save 100 %)**: un `down` más que Cap. 20
  (7500…9600, 22 presses) selecciona la primera `Etapa extra` (sondeo headless
  `work\extra-soldados-probe.json` PASS 10000 frames) y `cross` en
  9800/10100/10900/11700/12500/12800 atraviesan Normal y personajes
  (`work\extra-soldados.json` **PASS**, 16500 frames, 188,3 s, 48,86 fps, loaded
  7300): frame 9900 con `Etapa extra / Soldados de OZ!` + `Normal`, 10200/11100
  Fiel/Galumn, 13800 tarjeta `¡Soldados de OZ, el escuadrón asesino!`, y
  14800/16500 en la misión con HUD `TIEMPO 00:00:14 → 00:00:42`, `x 0 → 20`, prompt
  `¡AHORA!`, estrellas, enemigos y minimapa (`work\extra-soldados\`, 6 capturas).
- **Etapa extra (`Caín`, save 100 %)**: un `down` más que la etapa anterior
  (7500…9700, 23 presses) selecciona la última entrada de la lista (sondeo headless
  `work\extra-cain-probe.json` PASS 10100 frames) y `cross` en
  9900/10200/11000/11800/12600/12900 atraviesan Normal y personajes
  (`work\extra-cain.json` **PASS**, 16600 frames, 197,42 s, 47,11 fps, loaded 7300):
  frame 10000 con `Etapa extra / Caín` + `Normal`, 10300/11200 Fiel/Galumn, 13900
  tarjeta `Etapa extra / Caín`, y 14900/16600 en la misión con HUD
  `TIEMPO 00:00:13 → 00:00:41`, `x 0`, combate activo, estrellas y minimapa
  (`work\extra-cain\`, 6 capturas).
- **Final de la lista de etapas**: tras los Capítulos 1–18 hay **tres entradas
  `Capítulo 19`** (`Canción de destrucción`, `El último deseo`, `Dorothy`),
  `Capítulo 20 / Viento de luz` y dos `Etapa extra` (`Soldados de OZ!`, `Caín`):
  24 entradas en total, que envuelven a `Capítulo 1`. Sondeos headless:
  `work\stage-tail-probe.json` PASS 9800 frames (21 `down` → `Viento de luz`),
  `work\stage-wrap-probe.json` PASS 10100 frames (24 `down` → `Capítulo 1`) y
  `work\stage-total-probe.json` PASS 11000 frames (30 `down` → `Capítulo 7`). Las 24
  entradas de la lista quedan validadas.
- `down` en 5450 y 5560 (menú) y `cross` en 5800 selecciona **Aventura de secuaces**.
  Antes fallaba con `missing code at 0x001546C0 (ra 0x0050F7BC)` (frame 6001); un
  `PS2_DUMP=work/ram-aventura.bin` en el halt mostró que en `0x154000` estaba
  **`mission12.bin`** (cabecera `MWo3`, base `0x154000`, text `0x237C0`, data `0x31780`,
  bss `0x100`, `_static_init` `0x1A8F80` vacío), no `mission01`:

  ```powershell
  tools\python\python.exe -I scripts\register-overlay.py work\elf\OL.BIN mission12.bin `
    tools\ps2-native-recomp\games\sword\overlays > work\mission12-entries.txt
  # añadir work\mission12-entries.txt (36336 líneas) a games\sword\entries.txt
  tools\ps2-native-recomp\build\tools\eerecomp.exe games\sword\disc\SLES_537.68 `
    --entries games\sword\entries.txt --overlays games\sword\overlays --out generated\sword
  tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\native-sword -j 8 ps2run
  ```

  `register-overlay.py` creó `00154000_1821BC73.bin` (348.032 B); `eerecomp` generó
  **377 unidades** (5.708 funciones, 79.534 entradas); recompilado `ps2run`, la misma
  corrida da **PASS** (`work\aventura-test.json`, 7000 frames) y al frame 6900 ya se ve
  el modo: Galumn (criatura verde) en la arena orgánica con HUD `TIEMPO 00:00:00`,
  barras y radar. Savestate `work/state-aventura.state` en el frame 6900
  (`work\aventura-state.json` **PASS**). La pantalla de 5700 muestra además
  `Aventura de Dorothy` y `Galerías` (sin explorar).

- **Aventura de Dorothy**: `down` ×3 (5450/5560/5670) y `cross` en 5900 muestra
  `Aventura de Dorothy / Nueva` (frame 6900, `work\mode-dorothy.json` **PASS**);
  `cross` en 6400 inicia el modo (`work\dorothy-entry.json` **PASS**, 10500 frames,
  34,34 fps, con ventana):
  - al frame 6591 pide código en `0x0015B090`; `[ee-live]` traduce y enlaza en vivo el
    módulo nuevo (107 entry points, 1.924 punteros, 69.572 instrucciones, 27 archivos,
    9,5 s) y compila 5 programas VU (`[vu-live]`), sin `missing code`;
  - al frame 8000 ya se ve gameplay de **Almira**: HUD `ALMIRA`, `TIEMPO 00:00:09`,
    `x 0`, barras y combate con un enemigo en un pueblo.
- **Galerías**: `down` ×4 (5450/5560/5670/5780) y `cross` en 6000 abre el menú de
  galerías (`Gráficos de personajes`, `Galería de capítulos`, `Galería de videos`,
  `Galería de sonidos`; frame 6500, `work\mode-gallery.json` **PASS**, con vistas
  previas de personajes). `down` ×2 (6350/6500) y `cross` en 6800 abre **Galería de
  videos** (frame 7700: lista `Películas` con miniaturas); `cross` en 7900 reproduce la
  primera película (`work\gallery-movie.json` **PASS**, 11500 frames, 56,96 fps con
  ventana; frame 9000 con subtítulos; capturas 4:3/16:9 del FMV en
  `07-runtime-nativo.md`).

Pendiente: recorrer las opciones restantes de Galerías; los módulos
`MWo` no registrados siguen el mismo método (dump `MWo3` → `register-overlay.py` →
`eerecomp` → ninja).

### Pausa y reanudación

Desde `state-play.state` (19900) en headless:

```powershell
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-play.state --frames 20200 --press 20050:start:8 `
  --frame-at 20100 --frame-at 20180 --frames-dir work\pause-test --frame-every 0 `
  --log work\pause-test.log --out work\pause-test.json
```

- `start` en 20050: aparece el menú **PAUSA** (`Volver al juego` seleccionado,
  `Reintentar toda la etapa`, `Volver pant. título`; capturas 20100/20180, **PASS**).
- `start` en 20050 y `cross` en 20200 (`--frames 20400`, `work\pause-resume.json`,
  **PASS**): al frame 20350 vuelve al combate con HUD.
- Reloj: `TIEMPO` pasa de `00:01:52` (19900) a `00:01:57` (20350): 450 frames a 50 Hz
  = 9 s emulados, de los cuales ~150 frames estuvieron en pausa (~3 s); el avance de 5 s
  es coherente con el tick de 50 Hz y el reloj congelado durante la pausa. La medición
  directa del tick está en `docs/analysis/07-runtime-nativo.md` (50/60 Hz, 981.402 vs
  983.040 ciclos).
- Estado de pausa en el log: con `PS2_TRACK=00A27CF4,4` (variable de estado que pasa a
  1 al pausar), la misma secuencia `start` 20050 / `cross` 20200
  (`work\pause-state.json`, **PASS** 20400 frames, 38,53 s) registra
  `[track] frame 20052 00A27CF4 00000001` y
  `[track] frame 20230 00A27CF4 00000000`: la bandera se invierte con el menú PAUSA y
  vuelve a 0 al reanudar (`work\pause-state.log`; las regex se verifican con `--require`).

### Colisiones

- **Verificadas en Capítulo 2** desde `state-chapter2.state` (13000, ventana) en el
  campo/puente. `ly=255` 2900 frames recorre el puente y el campo
  (`work\collision-ch2.json` **PASS** 16000 frames, 68,59 s, 43,74 fps). Con `lx=255`
  1900 frames (`work\collision-ch2-rail.json` **PASS** 14000 frames, 23,91 s, 41,82 fps)
  el personaje queda contra el talud del límite del campo y no lo atraviesa durante
  13200→14000: animación de caminar con polvo en el lugar y SSIM 0,89321/0,91921/
  0,84093/0,86956 entre capturas 200–400 frames aparte
  (`work\collision-ch2-rail\frame_13200..14000.png`); el enemigo aparece en 13800 y la
  posición contra el talud se mantiene en 14000.
- Intentos previos sin muro inequívoco (se conservan como medición):
  `state-aventura.state` (6900) con `ly=255` 1200/4000 frames (`work\collision-arena.json`
  PASS 8100 frames, 48,9 s, 24,54 fps; `work\collision-arena2.json` PASS 11000 frames,
  189,48 s, 21,64 fps; SSIM 0,46–0,58, movimiento/combate en arena);
  `state-play.state` (19900) con `ly=255` 3400 frames (`work\collision-play.json` PASS
  23400, 106,5 s, 32,86 fps) y `ly=0` 2400 frames (`work\collision-play-back.json` PASS
  22400, 69,58 s, 35,93 fps) llegan al disparador de diálogo con León (~21900; capturas
  21900/22900/23400 con SSIM 0,999 por la escena detenida en el diálogo), no a un muro;
  `state-chapter1.state` (13000) con `ly=255` 500/900/1450 frames (`work\collision-test*.json`
  PASS 13500/14000/14500, 31,19/38,38/40,47 fps) y `lx=0` 2400 frames
  (`work\collision-ch1-left.json` PASS 15500 frames, 68,75 s, 36,36 fps, SSIM 0,54–0,69)
  cruzan/rotan sin choque inequívoco; la corrida larga headless desde
  `state-chapter1.state` falla en el frame 13001 por `missing code at 0x0015A400`
  (`work\collision-long.json` FAIL): ese savestate depende de la ventana/caché en vivo,
  así que las pruebas con él usan `--window`.

### Métricas de audio (`wavcheck.py`)

El Python del sistema tiene numpy (`2.5.5`); el embebido no. Con los WAV locales de
`audio-spu2-sfx` (en `work/`):

```powershell
python tools\ps2-native-recomp\scripts\wavcheck.py work\audio-capture.wav --json > work\audio-capture-wavcheck.json
python tools\ps2-native-recomp\scripts\wavcheck.py work\audio-fixed.wav --to 83 --json > work\audio-fixed-83-wavcheck.json
python tools\ps2-native-recomp\scripts\wavcheck.py work\audio-fixed.wav --json > work\audio-fixed-wavcheck.json
```

| Medida | `audio-capture.wav` (pre-fix, 83,0 s) | `audio-fixed.wav` 0–83 s | `audio-fixed.wav` completo (318,6 s) |
|---|---:|---:|---:|
| RMS L / R (dBFS) | −18,32 / −19,12 | −18,33 / −19,13 | −18,99 / −19,51 |
| Pico L / R (dBFS) | 0,0 / 0,0 | 0,0 / 0,0 | 0,0 / 0,0 |
| Muestras clippeadas L / R | 13 / 2 | 13 / 2 | 521 / 560 |
| `silent_share` | 0,398 | 0,398 | 0,115 |
| Bandas 20-60 / 60-250 / 250-2k / 2-6k / 6-20k | 0,0774 / 0,2216 / 0,5960 / 0,0885 / 0,0136 | 0,0774 / 0,2217 / 0,5962 / 0,0882 / 0,0136 | 0,1313 / 0,2036 / 0,5485 / 0,0937 / 0,0210 |
| `gaps` / `clicks` | 0 / 0 | 0 / 0 | 0 / 0 |

El tramo comparable (primeros 83 s) coincide dentro de **0,01 dB de RMS** y **0,0004**
de cuota por banda: el cambio en la envolvente no altera la música ni el nivel general,
como pide el gate de `audio-spu2-sfx`. (El `audio-capture.wav` pre-fix se detuvo a los
4219 frames por `missing code` antes de registrar el overlay; el tramo completo de
318,6 s es el `audio-fixed.wav` de 16000 frames.)

Umbrales propuestos para regresiones de audio (A/B con el mismo tramo):
RMS por canal ±0,5 dB; cuota por banda ±0,02; `silent_share` ±0,02; **0**
`gaps`/`clicks` nuevos; pico ≤ 0 dBFS.

### Audio (Fase 4 de `runtime-validation`)

Métricas listas para el gate de `audio-spu2-sfx`: los scripts
`spu2-envelope-check.py` (16/16→0/16) y `ps2spu2test` cubren el fix; `wavcheck.py`
cubre el A/B espectral y de nivel (umbrales arriba).

## Hallazgo: meseta lenta en headless single-thread durante la cutscene (no es deadlock)

La misma partida desde `state-modes.state`:

- **sin ventana** (headless por defecto, **un solo hilo**): observación inicial: parecía
  quedarse en el frame 8000 (diálogo `??? / ¡Se…`), girando en un core (CPU acumulada,
  `work/playthrough.err` sin líneas nuevas, sin capturas nuevas ni `clang++` hijo) sin
  `missing code` ni `[ee] halted`; los tiempos de espera cortos (75/90 s) cortaban la
  corrida.
- **con `--window`** (D3D12 + audio): siguió avanzando por los mismos frames
  (8000, 9000, 10000, 11000, 11900) hasta el tope de 12000, con avisos normales de audio
  `the sound ran dry at frame …` porque la corrida va más lenta que tiempo real.
- **headless con `PS2_THREADS=1`** (los tres hilos del camino de ventana: emulación, VU
  y render): **PASS** con el escenario `state-modes → 10000` frames y los mismos pulsos:
  10000 frames en 319,23 s (14,57 fps), sin `missing code` ni halt inesperado
  (`work/headless-threads.json`). Comando equivalente:

  ```powershell
  tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
    --load-state work\state-modes.state --frames 10000 --env PS2_THREADS=1 `
    --press 5600:cross:8 --press 7000:cross:5 ... (cada 140 frames) `
    --log work\headless-threads.log --out work\headless-threads.json
  ```

**Re-diagnóstico (2026-12-24): no hay deadlock** — la meseta es de rendimiento y el
timeout corto la hacía parecer un cuelgue:

- Con instrumentación temporal en `preempt()` (muestreo de frame/PC/hilo cada 3 s;
  revertida y runtime normal reconstruido) sobre el mismo escenario y pulsos:
  los frames **nunca se congelan**: f5989 → 6551 → 7055 → 7315 → 7424 → 7438 → 7465 →
  7526 → … → 8038 → 8098 → 8126; el ritmo pasa de ~235 fps (f5350–6771) a **~9 fps
  estables** desde ~f7450 (27 frames por muestra de 3 s).
- El PC muestreado cae casi siempre en `0x0050B8B0` (`ra=0x0050B8B0`, hilo 1), dentro
  del bucle de `sub_0050b7e0` (`0x50B7E0–0x50B8F4` en `generated/sword/unit_0012.cpp`):
  itera una lista `[r18+4]`, llama funciones virtuales `[vtable+88]`/`[vtable+256]` y
  compara punteros `[sp+80]`/`[sp+92]`; también aparecen muestras en `0x6E4D98`,
  `0x7435BC`, `0x5AEAE4` y `0x7432FC`.
- Con **timeout 140 s** el escenario a 8150 frames da **PASS** (98,73 s, 28,36 fps
  promedio, sin halt ni `missing code`; `work/hang-diag4.json`). Con timeout 75–90 s se
  cortaba antes de llegar a 8150 (a 90 s iba por ~8038): de ahí la apariencia de cuelgue.
- `--trace-threads` muestra cambios normales entre los hilos 1/3
  (`SleepThread`/`WakeupThread`); `--trace-syscalls` filtrado (`32,33,44`) muestra
  `WaitSema(7)` ~36 veces/frame, sin bucle anómalo de syscalls. El bucle pesado es código
  de juego (`sub_0050b7e0`), no un deadlock del scheduler.

Conclusión: single-thread es funcional; el workaround `PS2_THREADS=1`/`--window` no es
necesario para avanzar, y para escenarios largos hay que dar timeout suficiente
(≥150 s para 8150 frames) en vez de interpretar la falta de log como cuelgue. Queda
pendiente entender por qué `sub_0050b7e0` consume tanto en esa meseta (¿espera/lista
demasiado grande o diferencia con consola?) y optimizarla si aplica.

## Escenarios deterministas y runner

`scripts/run-scenario.py` ejecuta `ps2run` (headless por defecto; `--window` o
`"window": true`), valida el log y escribe JSON:

```powershell
tools\python\python.exe scripts\run-scenario.py --game sword `
  --memcard work\memcard-100.ps2 --load-state work\state-menu.state `
  --frames 5170 --press 4950:cross:8 --log work\scenario-menu.log `
  --out work\scenario-menu.json --require "\[mc\] card in slot 1" --forbid "missing code"
```

Resultado: **PASS**, 5170 frames, `loaded_frame` 4900, 270 frames en 8,41 s (~32 fps),
`card_use: 1035 page reads, 0 page writes`, sin `missing code`. Rechaza códigos de salida
distintos de 0, `missing code`, halts inesperados, frames no alcanzados y patrones
`require`/`forbid`; calcula fps desde el frame cargado. Pendiente: usar
`--record`/`replay.py` para el gate de regresión.

### Utilidades manuales (`play-sword.ps1`, `capture-window.ps1`)

Son wrappers manuales, no gates deterministas (usan `Start-Sleep`); los gates usan
`run-scenario.py`/`replay.py`. Documentados en `07-runtime-nativo.md` §Reproducción de
la corrida y §Línea base de video:

- `scripts/play-sword.ps1 [-Seconds 120] [-Cutscene Fast|Skip] [-Shot work/shot.png]`:
  lanza `ps2run` con la secuencia medida de botones (video PAL → memory card → menú
  → Story Mode), opcionalmente avanza el diálogo con pulsos cortos (`Fast`) o corta
  con `start` (`Skip`) y captura la ventana con `capture-window.ps1` si se pasa `-Shot`.
- `scripts/capture-window.ps1 -Out work\shot.png [-ProcessName ps2run]`: captura la
  ventana real del proceso con `PrintWindow` (usado en `movie43/169.png`,
  `window169.png`, `window169-normal-b.png`); imprime `printwindow=True -> <ruta>`.
  Requiere ventana visible; para frames deterministas usar `run-scenario --frames-dir`.

### Métricas conectadas a los gates (Fase 4)

No hay mediciones duplicadas entre changes:

- **Gráficos** (`graphics-upscale-widescreen`): `scripts/video-metrics.py` (histograma
  luma, dHash/aHash, SSIM/RMSE, bbox amarillo, píxeles no negros) y sus JSON se
  documentan en `07-runtime-nativo.md` §Línea base de video; las tareas de Fase 0/1/2
  citan esos valores (p. ej. SSIM 0,87110/RMSE 13,11; 0,83521/RMSE 26,68;
  `window-metrics-b.json`).
- **Audio** (`audio-spu2-sfx`): `wavcheck.py` (RMS/pico, bandas, `silent_share`,
  gaps/clicks) con mediciones en `09-audio-spu2.md` y umbrales A/B en la sección
  `Métricas de audio (wavcheck.py)` de este documento (RMS ±0,5 dB, cuota ±0,02,
  `silent_share` ±0,02, 0 gaps/clicks nuevos, pico ≤ 0 dBFS).
- **Runtime**: `ps2spu2test`/`spu2-envelope-check.py` cubren el fix de envolvente; el
  A/B de audio usa los mismos umbrales sin recalcularlos.

### Escenarios opt-in versionados (`scripts/scenarios/`)

Cuatro JSON para `run-scenario.py --scenario <archivo>`; requieren los estados/save
locales en `work/` (no corren en CI) y se lanzan desde la raíz del repo. Los `env`
con archivos se resuelven desde el `cwd` del clon (`tools/ps2-native-recomp`), por eso
el WAV usa `../../work/...`:

```powershell
tools\python\python.exe scripts\run-scenario.py --scenario scripts\scenarios\video-43.json --out work\scenario-video-43.json
```

| Escenario | Qué prueba | Resultado local |
|---|---|---|
| `video-43.json` | `state-play` 19900→20100, captura 20100 sin widescreen | **PASS** 20100 frames, 12,20 s, 16,40 fps, 1 captura |
| `video-169.json` | igual con `widescreen: true` | **PASS** 20100 frames, 12,25 s, 16,33 fps, 1 captura |
| `stage-select.json` | `state-stages` 7300→8000 con ventana: `down` 7500/7600 + `cross` 7800 (`Sel. niv. Normal` de Cap. 3); captura 8000 | **PASS** 8000 frames, 15,69 s, 44,62 fps, 1 captura |
| `audio-prologue.json` | `state-modes` 5350→10000 con pulsos de diálogo y `env`: `PS2_SPU2_VOICES=5`, `PS2_DUMP_AUDIO=../../work/scenario-audio.wav`, `PS2_THREADS=1` | smoke a 5700 frames: **PASS** 3,3 s, 106,22 fps, 2 volcados `[spu2] voices`, WAV `work\scenario-audio.wav` 1.120.044 B; corrida completa = 10000 frames opt-in |

`tests/python/test_pipeline_scripts.py` valida que los 4 JSON cargan, tienen `frames`/
`log` bajo `work/` y no contienen rutas absolutas (suite 22/22).

## CI

`.github/workflows/runtime.yml` (nuevo) corre en `ubuntu-latest`: clona el commit pineado
y aplica el parche, configura `build/runtime-tests` sin GPU, compila y ejecuta los ocho
tests unitarios, corre los tests Python con `MCFORMAT` apuntando al `mcformat.py` del
clon, ejecuta `mcformat.py --selftest` y `test_memcard.py --checker-only`, y valida la
sintaxis de `scripts/prepare-game.sh`. No descarga ni usa contenido del juego; los
escenarios con ISO/save quedan como opt-in local documentados acá.

## Paquete del launcher en carpeta limpia (`launcher-polish` Fase 2)

- Launcher reconstruido en `work/launcher-build` con el `ninja` local; `i18n_test.exe`
  (con `tools/llvm-mingw/bin` en `PATH`) da `i18n catalog ok (105 keys)`, exit 0.
- `scripts/package-windows.ps1 -Build work/launcher-build -Out work/dist -Version
  0.1.11-test` genera `OverEtheria-0.1.11-test-windows-x86_64.zip`; extraído limpio en
  `work/clean-package`: entradas `docs`, `LAUNCHER.md`, `LICENSE`,
  `overetheria-launcher.exe`, `patches`, `README.md`, `scripts`, `SDL2.dll`; **0**
  archivos de contenido del juego (`.iso/.bin/.elf/.psu/.ps2/.pss/.irx`).
- Smoke con `Start-Process -RedirectStandardOutput/Error` desde la carpeta limpia:
  - `--version` → `OverEtheria launcher 0.1.0` (exit 0)
  - `--data-dir` → `<carpeta limpia>\data` (exit 0)
  - `--print-paths` → `game=… | exe=…ps2run.exe | elf=…SLES_537.68 | assets=…data\game\disc | memcard=…data\memcard.ps2` (exit 0)
  - `--check-iso "Sword of Etheria.iso"` → `ok Sword of Etheria (PAL) recognized.` (exit 0)

Bug corregido en `launcher/src/main.cpp`: en el build GUI (sin `OE_CONSOLE`) el programa
llamaba a `AttachConsole` + `freopen("CONOUT$")` aunque stdout/stderr ya estuvieran
redirigidos, así que `--version`/`--data-dir`/`--print-paths` salían vacíos en scripts y
CI; ahora sólo se reengancha si `GetFileType(stdout) == FILE_TYPE_UNKNOWN`.

Versión: `kVersion` estaba fijo en `0.1.0`; ahora sale de `OE_VERSION` (CMake, default
`0.1.14`) que `release.yml` fija desde el tag (`v*` → versión sin la `v`; otros →
`dev`). Verificado: `-DOE_VERSION=0.1.11-test` imprime
`OverEtheria launcher 0.1.11-test`. El default con dígitos mantiene el regex del smoke de
`launcher.yml`.

**Flujo de instalación limpia (`launcher-polish` Fase 2, 2026-12-25)**

Zip `work/dist/OverEtheria-0.1.11-test-windows-x86_64.zip` extraído a
`work\clean-install` (**0** archivos de contenido del juego) y ejecutado con el clon
pineado local (`--game C:\repos\etheria\tools\ps2-native-recomp`) y el toolchain de
`tools\` en `PATH`:

- `--check-iso "C:\repos\etheria\Sword of Etheria.iso"` → `ok Sword of Etheria (PAL)
  reconocido.` (exit 0).
- `--prepare "…iso" --game …` → `work\clean-install\data\prepare.log` con
  `[progress]` de 2 a **100 ready to play**: pin del runtime (`26350831…`), parche,
  `377 units written`, build nativo, exploración (`[5/6]`–`[6/6]`) y extracción de
  **87 archivos / 4,5 GB** en `data\game\disc` (`.extracted` presente); cierra con
  `[prepare] done: …build\native-sword\ps2run.exe`.
- `--play` → `juego iniciado`; `work\clean-install\data\game.log` registra el arranque
  real (`SetGsCrt interlace 1 mode 0x3`, carga de IRX `SDRDRV`/`LIBSMF2`/`SDSTR3`/
  `SD_CALL`, búsqueda de `OL.BIN`/`CHARA.BIN`/`BG.BIN`…) y `ps2run` se detuvo tras 8 s.
- Smoke del harness (`runtime-validation`) con el DISC extraído y el memcard de la copia
  limpia: `work\clean-install-smoke.json` **PASS** 1200 frames, 8,29 s, 144,75 fps;
  `work\clean-install\smoke.log` muestra `[disc] folder …: 88 files`, `SetGsCrt` y sin
  `missing code`.
- Alcance: se reutilizó el clon pineado local (`--game`) y el toolchain existente; no se
  repitió la descarga inicial de GitHub. El paquete, `prepare-game.ps1`, la extracción y
  el lanzamiento quedan cubiertos de punta a punta; la interacción visual de la GUI se
  mantiene como prueba manual aparte.

**AppImage en Linux limpio (WSL Ubuntu 24.04)**

- Bug corregido en `launcher/CMakeLists.txt`: el SDL2 de
  `tools/ps2-native-recomp/third_party/sdl2` (binarios Windows) se añadía siempre a
  `CMAKE_PREFIX_PATH`, así que en Linux el enlazado pedía `-ldinput8`/`-luser32`; ahora
  sólo se añade `if(WIN32)`. En Linux se usa SDL2 del sistema o FetchContent
  (`SDL2 2.32.10`, porque la imagen no tiene `libsdl2-dev`).
- `cmake -S launcher -B /home/linux/oe-build2 -G Ninja -DCMAKE_BUILD_TYPE=Release
  -DOE_VERSION=0.1.11-test`, build y `scripts/package-linux.sh ... 0.1.11-test`
  producen `OverEtheria-0.1.11-test-linux-x86_64.AppImage` (2.247.160 B; AppDir con
  `usr/bin/overetheria-launcher`, README/LAUNCHER, `libSDL2-2.0.so.0`, scripts y
  patches; **0** archivos de contenido del juego).
- Copiado a una carpeta limpia y ejecutado con `APPIMAGE_EXTRACT_AND_RUN=1`:
  - `--version` → `OverEtheria launcher 0.1.11-test`
  - `--data-dir` → `…/usr/bin/data` (directorio temporal escribible de la extracción)
  - `--print-paths` → `game`, `exe`, `elf`, `assets` y `memcard` bajo ese data dir
  - `--check-iso "Sword of Etheria.iso"` → `ok Sword of Etheria (PAL) recognized.`
- Caso de **solo lectura**: AppImage extraído (`--appimage-extract`), AppDir con
  `chmod -R a-w`, ejecutado con `HOME=/home/linux/oe-ro-home`:
  `--data-dir` → `/home/linux/oe-ro-home/.local/share/OverEtheria` (no escribe en el
  montaje) y `--version` sigue siendo `0.1.11-test`. Scripts de prueba en
  `work/check-appimage*.sh` (ignorados).

**Paquete, notas de release y `[progress]` en vivo (`launcher-polish` Fase 2)**

- El zip local `work/dist/OverEtheria-0.1.0-windows-x86_64.zip` incluye `README.md`,
  `LAUNCHER.md` y `LICENSE` (además del exe); `.github/workflows/release.yml` publica
  un `body` con los requisitos: ISO propio PAL `SLES_537.68`, undub o japonés
  `SLPM_660.33`, y toolchain para prepararlo desde el launcher (primer arranque pide
  ISO, construye y extrae; después el ISO ya no hace falta).
- Prueba de progreso en vivo sin construir ni copiar el juego (clon falso con
  `port.sh` que emite `== [N/6]` con pausas de 0,25 s, `git.exe` falso que sale 0,
  `eerecomp` ausente para pasar por `setup.sh`, overlay registrado y
  `data/game/disc/.extracted` presente; todo en `work/`, ignorado):
  - `scripts/prepare-game.ps1` (Windows, `live_run.py` con timestamps): líneas
    `[progress] 2` → `6 engine ready` → `12 building the game` → pasos `1..6/6`
    (`12→52`) → `60` → `99` → `100 ready to play`; llegaron entre 0,56 s y 2,63 s
    (antes de terminar), exit 0.
  - `scripts/prepare-game.sh` (WSL Ubuntu 24.04, mismo clon falso): `[progress] 2` →
    `6` (setup fake) → `12` → pasos `1..6/6` → `60` → `99` → `100`; entre 0,07 s y
    1,66 s en vivo, exit 0.
- La escritura en el log es la misma que se muestra en consola (`tee -a` en `.sh`,
  `Add-Content` en `.ps1`).
- **Errores con la línea exacta (Fase 3)**: `launcher/src/main.cpp` agrega
  `last_error_line()`: al fallar la preparación (código ≠ 0) busca la última línea del
  log que contenga un indicador de error (`error`, `failed`, `could not`, `missing`,
  `halted`, `fatal`, `refused`, `not found`, `exception`) o, si no hay, la última no
  vacía (truncada a 240 caracteres), y la agrega como segunda línea a
  `PrepareFailedFmt`. El progreso ya se refresca por frame con `read_progress()` (último
  `[progress] %` del log) y el panel muestra las últimas 200 líneas (`tail`).
  Verificado: build `work/launcher-build` con `tools\ninja` + `tools\llvm-mingw`;
  `work\launcher-build\bin\overetheria-launcher.exe --last-progress
  work\sample-prep.log` → `100 ready to play` (exit 0); `i18n_test.exe` →
  `i18n catalog ok (105 keys)` (exit 0). La prueba visual de una preparación fallida
  desde la GUI queda pendiente (el flujo CLI ya imprimía las últimas 40 líneas).
- **Selector de ISO propio en Linux (Fase 3)**: `launcher/src/main.cpp` abre un modal
  ImGui (`picker_list`): muestra el directorio actual, `..`, subdirectorios y archivos
  `*.iso`; navega con clic y selecciona el ISO en `config.iso`, con botón Cancel. En
  Windows se mantiene `GetOpenFileNameW`; `platform.cpp::pick_file()` no usa `zenity`
  (ramo no-Windows devuelve vacío). Compilado en Windows (`work\launcher-build`) y en
  Linux/WSL (`/home/linux/oe-build2`): `overetheria-launcher --version` →
  `OverEtheria launcher 0.1.11-test`, `i18n_test` → `i18n catalog ok (105 keys)`.
  La interacción visual del modal queda pendiente de prueba manual.

- **Persistencia y smoke tests de CLI (Fase 3)**: `launcher/src/config.cpp` ahora expone
  `load_config_file`/`save_config_file` (usados por `load_config`/`save_config`) y
  `launcher/tests/config_test.cpp` prueba archivo ausente, roundtrip completo (rutas con
  espacios, serial, idioma, escala, fullscreen/widescreen/NTSC y todas las bindings),
  bindings default con espacios (`Left Shift`, `Keypad Enter`), INI manual con BOM,
  comentarios, claves mayúsculas, `scale=9` clamp a 3, `video=NTSC`, `bind.*` con
  comas/espacios, y fallos de escritura/lectura. Resultado: `config_test ok` (26 PASS);
  `ctest` **2/2** (`i18n_catalog`, `config_roundtrip`) en Windows (con
  `tools\llvm-mingw\bin` en `PATH`) y Linux/WSL (`/home/linux/oe-build2`, 0,02 s).
  - **Bug corregido**: `split()` descartaba todo espacio, así que al recargar
    `launcher.ini`/`keys.ini` `Left Shift` se volvía `LeftShift` y `Keypad Enter` →
    `KeypadEnter`; ahora separa sólo por comas y hace `trim` de cada tecla conservando
    los espacios internos.
  - `.github/workflows/launcher.yml` suma a los smoke tests sin interacción:
    carga de `launcher.ini` vía `--print-paths`, `--last-progress` con log válido
    (`100 ready to play`, exit 0) e inválido/ausente (exit 1), y `--check-iso` con ISO
    ausente (exit 1). Verificado localmente con `Start-Process`/redirección en Windows
    (`work\launcher-build`, `0.1.11-test`, todos exit 0/1 esperados) y en WSL contra
    `/home/linux/oe-build2/bin/overetheria-launcher` (`LINUX_SMOKE_OK`, incluye
    `--print-paths` con `exe=.../ps2run`). El workflow de GitHub queda por ver cuando
    se haga push (no se hizo).

## Widescreen Hor+ / HUD 4:3 / FMV / MD5 (2026-12-25)

Cierre de `graphics-upscale-widescreen` Fases 2–6 y de la validación MD5 de
`native-recomp-port` Fase 6. Detalle de implementación y comandos completos en
`07-runtime-nativo.md` §Widescreen Hor+ y capa 2D 4:3 y §Release y validación MD5
del ISO; capturas en `work\horplus\` y métricas en `work\horplus-metrics.json`.

- **Hor+**: `scripts/patch-horplus.py` (test `tests/python/test_patch_horplus.py`
  2/2) + `widescreen_horplus()` (`--widescreen`); desde `state-stages` frames
  11000/11500 (`work\horplus\fresh-43`, `fresh-169`): centro 4:3 SSIM **0,86475**,
  más campo lateral y HUD en área segura (recorte HUD SSIM **0,89955**), sin
  pop-in (bandas laterales al 100 % no negras). 21:9 no se expone.
- **HUD 4:3 / pillarbox**: squeeze ×0,75 de la capa 2D por q uniforme; overlays
  2D sobre 3D excluidos; cobertura por frame (16×14, ≥140 celdas) + sin 3D →
  `hud_pillarbox()` en blit de ventana (`blit.wgsl` bit 8), GPU readback y raster
  CPU. Medido 4:3 vs `--widescreen`:
  - menú principal (`state-menu`, 4920): SSIM **0,97437**, bandas negras (máx. 0);
  - `Selecc. etapa` (`state-stages`, 7340): SSIM **0,96890**, bandas negras;
  - FMV `.PSS` (`state-movie`, 8860, ventana): SSIM **0,98276**, bandas negras;
  - diálogo dos retratos (`state-modes`→9000/10000, ventana): SSIM
    **0,95308/0,95345**, bandas laterales con la escena 3D;
  - gameplay+HUD (`state-chapter1`, 13080, ventana): HUD en área segura, 3D a
    ancho completo; `--hud-wide` (`horplus-ch1s-169wide.json`) **PASS** 13120.
- **Launcher**: `hud = safe|wide` en pestaña Video, ES/EN, `launcher.ini`, y
  `spawn_game` pasa `--hud-wide`; `i18n catalog ok (114 keys)`, `config_test` 26
  PASS, `ctest` 2/2.
- **Escalado 1×–6×**: `work\scale-N` (512×447→3072×2682) y tabla de fps; half-pixel
  cerrado con las mediciones ya citadas en `07-runtime-nativo.md` §Multiplicadores
  internos 1×–6× (baseline sin costuras a 3×; alternativas peores y revertidas).
- **MD5 del ISO**: `scripts/check-iso-md5.py` (PAL `b9c5115b77b7f05fbf14a67df8d3f99d`,
  JP `fdb3934e53d775eaacfcd7e0bff3629c`, UNDUB `8bc55963222fcddc01734ba00ce9fee1`);
  `prepare-game.ps1`/`.sh` lo llaman antes de pin/compilar; `release.yml` job
  `verify` + tabla en notas de release; `tests/python/test_iso_md5.py` 6/6.

## Pendiente

- Investigar por qué `sub_0050b7e0` (`0x50B8B0`) domina la meseta de ~9 fps en headless
  single-thread (~f7450–8100): el supuesto cuelgue era timeout corto, no deadlock
  (8150 frames en PASS con timeout 140 s; ver §Hallazgo).
- Selección de etapa desbloqueada (Modo Bonific. → `Selecc. etapa`, `state-stages.state`);
  probado Capítulos 1, 2, 3 (`Tierra sagrada`), 4 (`El líder de los Enviados`),
  5 (`Oraciones olvidadas`), 6 (`El nuevo OZ`), 7 (`Theologia`), 8
  (`Manifestación`), 9 (`Un paseo por el Purgatorio`), 10 (`Experimentos`), 11
  (`Objetivo confirmado`), 12 (`Amigo perdido`), 13
  (`Ilusiones que se desmoronan`), 14 (`Laberinto`), 15 (`Fin de la corriente oscura`),
  16 (`Venganza y redención`), 17 (`El ataque de la nada`), 18 (`Las ofrendas de los
  puros`), 19 (`Canción de destrucción`, `El último deseo`, `Dorothy`) y
  20 (`Viento de luz`) hasta la misión (`state-chapter1.state`,
  `state-chapter2.state`, `work\chapter3d.json`, `work\chapter4.json`,
  `work\chapter5.json`, `work\chapter6.json`, `work\chapter7.json`, `work\chapter8.json`,
  `work\chapter9.json`, `work\chapter10.json`, `work\chapter11.json`,
  `work\chapter12.json`, `work\chapter13.json`, `work\chapter14.json`,
  `work\chapter15.json`, `work\chapter16.json`, `work\chapter17.json`,
  `work\chapter18.json`, `work\chapter19.json`, `work\chapter19b.json`,
  `work\chapter19c.json`, `work\chapter20.json`, `work\extra-soldados.json`,
  `work\extra-cain.json`), las 24 entradas de `Selecc. etapa` validadas, Aventura de
  secuaces tras registrar `mission12` (`state-aventura.state`), Aventura de Dorothy
  (traducción en vivo de `0x15B090`) y Galerías; quedan recorrer las galerías
  restantes.
- EFU (`vu/lower/efu`, 13/223 líneas): **aceptado como DIFF conocido** en
  `KNOWN_DIFF`; son bits bajos de aproximaciones ERCPR/ERLENG/ERSQRT/ESIN y no se
  persiguen (ver §Autotests); el resto completo (**55/55** ejecutados: 54 PASS,
  1 DIFF conocido, 0 HANG/FAIL; 1325 s).
- Sincronizar/archivar el spec `runtime-testing` y el resto de changes abiertos cuando
  sus gates cierren.
- Revisar en CI el workflow `runtime.yml` una vez subido.
