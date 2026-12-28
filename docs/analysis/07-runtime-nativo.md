# Runtime nativo: `ps2-native-recomp`

Este documento registra el cambio de herramienta y el primer arranque jugable
medido. Reemplaza como estado vigente a `recomp/baseline.md`, que describe el
intento con PS2Recomp.

## Herramienta

- **Base**: [`exoteric33/ps2-native-recomp`](https://github.com/exoteric33/ps2-native-recomp)
  (MIT, derivado de `ps2-web-recomp`).
- **Por qué**: traduce el código que descubre mientras juega (`[ee-live]`), captura
  y registra overlays, compila VU1 al vuelo y ya corría 19 juegos. Con PS2Recomp el
  juego llevaba un mes sin imagen; con esta herramienta el menú se ve en la primera
  sesión.
- **Estado**: clon local en `tools/ps2-native-recomp` (ignorado). Los parches propios
  viven en `patches/ps2-native-recomp-sword.patch`.

## Build

```bash
# toolchain en tools/: llvm-mingw UCRT 20261020 (clang 23), Ninja, CMake, Python
export PATH="/c/repos/etheria/tools/llvm-mingw/bin:$PATH"   # + ninja, cmake, python

cd tools/ps2-native-recomp
bash scripts/setup.sh --native-only          # eerecomp, vurecomp y runtime
bash scripts/port.sh sword isos/sword.iso --native-only
build/native-sword/ps2run games/sword/disc/SLES_537.68 --disc games/sword/disc.iso --window
```

`isos/sword.iso` es un hardlink local al ISO del usuario (nunca se versiona).

## Parches propios

`patches/ps2-native-recomp-sword.patch` se aplica sobre el clon:

```bash
git -C tools/ps2-native-recomp apply ../../patches/ps2-native-recomp-sword.patch
```

1. **`scripts/patch-elf-window.py`** (invocado desde `port.sh` tras extraer el ELF):
   convierte el `PT_LOAD` de `0x100000` en una **ventana de código**
   (`filesz=0 memsz=0xA1B40`). Sin eso el tool no pasa `--overlays` y el menú
   (que se carga en runtime) no existe para el traductor. La ruta se resuelve
   relativa al clon; `PS2_ELF_WINDOW_PATCH` la sobreescribe.
2. **Cabecera `MWo3` en `recomp/main.cpp`**: la imagen del overlay se carga *verbatim*
   en su base, cabecera incluida. El parche lee `base` (`+0x08`) y `text` (`+0x0C`) y
   marca como ejecutable sólo el rango de texto; el resto (data, tablas de punteros)
   queda legible pero no ejecutable.
3. **Prólogos como semillas** (`recomp/main.cpp`): las funciones que el juego llama
   por tablas construidas en runtime no aparecen en ninguna palabra ni en ningún
   `jal`. Cada `addiu sp,sp,-N` del rango de texto se siembra como entrada.
4. **`Image::raw(..., executable_size)`** (`recomp/elf.cpp`, `recomp/elf.hpp`):
   soporte del punto 2 (los bytes siguen legibles; `Image::executable` corta en texto).
5. **Modo carpeta en `runtime/src/disc.cpp`**: leer el disco extraído sin ISO.

El clon del runtime queda **fijado** al commit
`263508314076fda7837b51434222578331047273` (ver `tools.lock.toml`): el parche se genera
contra ese commit y `prepare-game` lo restaura antes de aplicarlo, así un clon viejo o
con un parche anterior no rompe la preparación.

La lista completa de entradas del menú se regenera con
`scripts/make-overlay-entries.py` y se guarda en `games/sword/entries.txt`
(92.256 líneas: programa principal + todo el texto del menú + `_static_init`).

## Medición

Rama `visual/advance-display-and-main-loop`, 2026-11-03:

| Hito | Evidencia |
|---|---|
| Menú de selección de video | `Select video format / NTSC / PAL`, ~50 fps |
| Diálogo de memory card | texto del juego, cursor y opciones Yes/No |
| Menú principal | `THE SWORD OF ETHERIA — Story Mode / Start New`, ~50 fps |
| Cutscene inicial | escena 3D, retrato y diálogo, ~33 fps (compilando VU en vivo) |
| Diálogo con varios personajes | el texto avanza con cruz y cambia de retrato, ~36 fps |
| Diálogo a dos voces | dos retratos simultáneos (Almira y Cain) con caja superior e inferior, ~39 fps |
| Gameplay (inicio de misión) | escena 3D de combate con tutorial `Tap ⬜ for combo attack`, ~48 fps |
| 60 Hz (NTSC) | `SetGsCrt mode 0x2` y 60.0 fps en la ventana |
| 50 Hz (PAL) | `SetGsCrt mode 0x3` y ~50 fps |
| Idiomas | English, Français, Deutsch, Italiano y Español renderizan su texto y acentos |
| Memory card | el runtime emula la tarjeta de 8 MB (`--memcard`); el juego la detecta y ofrece `Load Game` |

El log de la corrida muestra `[ee-live] switched in the library of window
0x00100000` y `[vu-live] N new vector programs compiled`, es decir el runtime
traduce y compila lo que falta mientras el juego corre, sin `missing code`.

La corrida de 8 minutos (480 s, pulsos de cruz cada ~3 s) atravesó la cutscene
completa y entró al gameplay sin una sola detención por `missing code`; la ventana
quedó entre 36 y 50 fps (VU compilando al vuelo al principio de cada escena).

## Estados guardados

`ps2run` acepta `--save-state <frame>:<archivo>` y `--load-state <archivo>|newest`:

```powershell
# guardar durante la corrida
ps2run ... --save-state 16000:work\state-gameplay.state
# retomar directo en gameplay (sin repetir la cutscene)
ps2run games/sword/disc/SLES_537.68 --disc games/sword/disc.iso --window `
  --load-state work\state-gameplay.state
```

Esto es la vía para iterar misiones: un estado por escena, y las corridas siguientes
arrancan ahí.

## Reproducción de la corrida

Un comando, con la secuencia de botones ya medida:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/play-sword.ps1 `
  -Seconds 120 -Cutscene Fast -Shot work/shot.png
```

Equivale a lanzar `ps2run` con estos `--press`:

```powershell
$exe = 'tools\ps2-native-recomp\build\native-sword\ps2run.exe'
$presses = @(
  '300:cross:8','600:cross:8','900:cross:8',      # video PAL -> menú
  '1400:left:8','1500:cross:8',                   # "No memory card": Yes
  '3000:cross:6','3200:cross:6','3400:cross:6'    # Story Mode -> Start New
)
& $exe games/sword/disc/SLES_537.68 --disc games/sword/disc.iso --window `
  @($presses | ForEach-Object { '--press', $_ })
```

La ventana se captura con `PrintWindow` (`scripts/capture-window.ps1`) porque el
`play.py` del tool necesita Pillow, que el Python embebido no trae. Si la política de
ejecución bloquea el script:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\capture-window.ps1 -Out work\shot.png
```

### Input medido

- El menú de video se elige en horizontal: **izquierda = NTSC (60 Hz)**, derecha =
  PAL (50 Hz); cruz confirma. Después viene el menú de idioma (English, Français,
  Deutsch, Italiano, Español) y sólo entonces el attract con «PRESS START».
- `cross` avanza el diálogo. **Mantenerlo pulsado sólo acelera el texto**: para pasar
  de línea hacen falta pulsaciones cortas y repetidas (~cada 2 s).
- `start` sostenido (**Skip**) corta la cutscene y vuelve al menú principal.
- El diálogo se dibuja con retratos intercambiables y texto con efecto de máquina de
  escribir; no hubo `missing code` en ninguna de las corridas.

## Versiones del juego

| Disco | Serial | Estado medido |
|---|---|---|
| PAL (`Sword of Etheria, The (Europe)`) | `SLES_537.68` | completo: menú, memory card, menú principal, cutscene y gameplay |
| PAL *undub* v1.0 | `SLES_537.68` | mismo ELF que PAL (SHA-256 idéntico): usa el mismo build; re-verificado 2026-12-24 con `The Sword of Etheria (E) UNDUB v1.0.iso` (ventana + `--pal` + `work\memcard-undub.ps2` vacía): **PASS** 3600 frames (74,63 s, 48,24 fps, sin `missing code`), frame 3600 (`work\undub-boot\`) en `Select video format… PAL (50Hz)`; `cross` en 1300 avanza al **menú de idioma** (`Choose the language for audio and text…`, English seleccionado, Français/Deutsch/Italiano/Español; frames 1500–5000, `work\undub-menu\`, **PASS** 5000 frames en 101,38 s, 49,32 fps); `cross` en 1650 confirma English y llega al **attract** `PRESS START BUTTON / THE SWORD OF ETHERIA` (frame 2600) y a la demo jugable (frames 3600–5400; `work\undub-afterlang\`, **PASS** 5500 frames en 111,35 s, 49,39 fps); `start` en 3000 abre el **menú principal** (`THE SWORD OF ETHERIA` / `New Game` / `Load Game`; frames 3200–4000, `work\undub-main\`, **PASS** 5000 frames en 101,88 s, 49,08 fps), frame 4800 vuelve a la demo/attract; misión y voces/audio aún sin probar |
| Japón (`Oz`) | `SLPM_660.33` | arranque/attract re-verificado 2026-12-24 con `Oz (Japan).iso`: build actual de **291 unidades** con 3 overlays (`menu`, `mission01`, `prg_player_0`), ventana + `--ntsc` + `work\memcard-oz.ps2` vacía → **PASS** 2400 frames (42,17 s, 56,91 fps, 0 `missing code`), frames 1200/2400 con «PRESS START BUTTON / OZ Over Zenith» |

Notas de la versión japonesa:

- Su ELF no trae `PT_LOAD` en `0x100000`: `scripts/patch-elf-window.py` reutiliza una
  entrada ejecutable vacía para crear la ventana.
- Los overlays están en las mismas bases (`0x100000` y `0x154000`), pero su
  `menu.bin` mide `0x55640` de texto y no tiene `_static_init` (rango vacío).
- **Necesita `--memcard`**: sin tarjeta la pantalla queda negra (el launcher siempre
  pasa una). Re-verificado: con `work\memcard-oz.ps2` (vacía, `mcformat.py --force`),
  `--window --ntsc`, `SLPM_660.33` y `--frames 2400` → **PASS** (56,91 fps, sin
  `missing code`); frames 1200/2400 (`work\oz-boot-card/`) muestran «PRESS START
  BUTTON» y el logo «OZ Over Zenith». El log registra el reboot de IOP con
  `rom0:UDNL cdrom0:\IOP\IOPRP300.IMG` y `LOADFILE ... reports 3000`.
- **Headless JP resuelto (2026-12-25)**: con el build actual y los overlays JP
  registrados ya no hace falta `ee-live` ni `--window`. Causa inicial: el build JP
  viejo (223 unidades) no tenía las entradas actuales; `games/oz/entries.txt` ya
  incluía `7f2dd8`/`7f76c0`, pero `ps2run.exe` de `native-oz` era anterior. Recompilado
  `native-oz` (CMAKE/glob de 277 unidades), arranque headless:
  - `work\oz-headless-test.json`: 400 frames **PASS** en 3,5 s (114,31 fps), sin
    `missing code` ni `ee-live`.
  - `work\oz-headless-flow.json`: 3000 frames headless con `--ntsc` +
    `work\memcard-oz.ps2` y `start` en 2800: **PASS** en 22,4 s (133,9 fps), capturas
    1200/2400/3000 (`work\oz-headless-flow\`: frame 2400 «PRESS START BUTTON / OZ
    Over Zenith», frame 3000 menú `New Game` / `Load Game`).
  - Gameplay headless desde `oz-gameplay.state` (10400): primer fallo
    `missing code at 0x00154530 (ra 0x005541D4)`; `PS2_DUMP=work\oz-ram-play.bin`
    mostró en `0x154000` a **`mission01.bin`** (`MWo3`, base `0x154000`, text `0x2bc0`,
    data `0x4900`). `register-overlay.py work\oz-ol.bin mission01.bin
    tools\ps2-native-recomp\games\oz\overlays` escribió
    `00154000_CD9FC54C.bin` (29.952 B, text `0x2bc0`, data `0x4900`) y 2800 entradas;
    tras `eerecomp` (277 unidades) apareció `missing code at 0x00136BC0 (ra
    0x004F078C)`; el dump mostró en `0x100000` a **`prg_player_0.bin`** (`MWo3`, text
    `0x37dc0`, data `0x19000`). Registrado:
    `00100000_27F9F503.bin` (331.264 B, text `0x37dc0`, data `0x19000`) + 57.200
    entradas (total **147.503** en `entries.txt`, incluido `menu` `E0A97327`).
    `eerecomp` final: **291 unidades**, 3 overlays, 147.440 instrucciones de overlay;
    `ninja` reconstruyó `native-oz`.
  - Resultado: `work\oz-headless-play.json` **PASS** 10800 frames desde
    `oz-gameplay.state` (10400→10800; `square` 10500/10600/10700), 28,74 s (13,92 fps),
    capturas 10600/10800 con efectos de combo (`work\oz-headless-play\`; dHash
    `692a3e36…`→`6d2b3a2e…`), sin `missing code` ni `ee-live`. Comandos:
    `register-overlay.py` + append de entradas + `eerecomp.exe games\oz\disc\SLPM_660.33
    --entries games\oz\entries.txt --overlays games\oz\overlays --out generated\oz` +
    `cmake --build build\native-oz --target ps2run`.
- **Menú japonés re-verificado (2026-12-24)**, todo con ventana + `--ntsc` +
  `work\memcard-oz.ps2` vacía, sin `missing code`:
  - `start` en 2800 → menú título con `New Game` / `Load Game` (frames 3000/4000,
    `work\oz-menu\`; con tarjeta vacía `Load Game` se atenúa). En JP **confirmar es
    `circle`**: `cross` en 3900 cancela y vuelve al attract demo (frame 5000,
    `work\oz-newgame\`: HUD de demo `TIME 00:01:30`, `x 202`, `のこり 6 人` y overlay
    `PRESS START BUTTON / OZ Over Zenith`).
  - `start` 2800 + `up` 3300 + `circle` 3900 → menú de modo (frames 4200–6000,
    `work\oz-newgame3\`): `ストーリーモード` (seleccionado), `セーブ`, `ゲーム終了` y dos
    opciones bloqueadas `??????????`.
  - `circle` en 4500 → submenú de Story Mode (frames 5000–7200, `work\oz-story\`):
    `ストーリーモード` → `新しく始める` (seleccionado). Corrida **PASS** 7200 frames en
    121,74 s (59,14 fps).
  - `circle` en 5200 → pantalla de carga (frame 5600, casi negra) y **prólogo JP**
    (frames 6000/7000, `work\oz-startgame\`): retrato, texto `???` / `凄いな…` y
    prompts `△ 早送り` / `START スキップ`; sin `missing code`. La corrida de 9000
    frames agotó el timeout de 200 s tras el frame 7000; se generó el savestate
    `work\oz-prologue.state` (frame 7800, 46.238.548 B) cargando desde ahí los pasos
    siguientes.
  - Desde `oz-prologue.state`: `start` en el diálogo avanza la escena (frame 8000
    `work\oz-skip3\`: plano 3D de enemigos); `start` durante una escena 3D abre el
    **menú PAUSA** (frame 9200, `work\oz-advance\`: `ゲームに戻る`,
    `ステージ最初からリトライ`, `タイトル画面へ`).
  - Varios `start` (7900/8150/8400/8650) llevan a la **escena jugable JP**: frame 10000
    (`work\oz-mission\`) con tutorial `□ 連打で連続攻撃` sobre el combate 3D.
  - Con `square` pulsado cada ~150 frames (9300–10200; `work\oz-input\`): **responde a
    input** — frames 9800/10200/10800 con golpes/efectos (estrellas amarillas en 10200,
    ataque púrpura en 10800); corrida **PASS** 10800 frames en 87,21 s (34,40 fps),
    sin `missing code`, y savestate `work\oz-gameplay.state` (frame 10400). Las capturas
    del tutorial/combate JP son en la escena cueva y aún no muestran HUD/etiqueta de
    misión; queda pendiente confirmar HUD/etiqueta y finalización de misión. Diferencias
    PAL/JA documentadas abajo.
- **Hor+ JP validado (2026-12-24)**: `pnach.py fetch` obtuvo
  `SLPM-66033_22031DAA.pnach`; aplicado a una copia del ELF JP con ventana
  (`work\wide-oz\patched\SLPM_660.33`, 4 palabras en `0x4F6F20/24` y `0x4F72F0/F4`),
  `eerecomp` regeneró 276 unidades (incluye overlay `00100000_E0A97327`) y `ninja`
  compiló 277 objetos. En `generated/oz/unit_0015.cpp`, `L_004F6F10`/`L_004F72E0`
  quedaron con `mul.s f2,f0,f1` y store de f2 (`+0x58`/`+0x68`). Corrida desde
  `oz-prologue.state` con ventana + `--ntsc` + `--widescreen`, pulsos `start`
  7900/8150/8400/8650: **PASS** 10000 frames en 90,76 s (24,24 fps), sin
  `missing code`. Frames 9200/10000 (misma escena estática con tutorial) normal vs
  parcheado: SSIM **0,54709**, RMSE **27,86**, dHash 16, aHash 11, luma 49,1 vs 49,5;
  HUD/tutorial idénticos, geometría 3D con FOV ampliado y compresión X interna. Con
  presentación 16:9 simulada (795×447): SSIM 0,54235/RMSE 28,00; la figura recupera
  proporciones y entra más campo lateral, mientras HUD/tutorial siguen estirados
  (Fase 3). **Capturas reales de ventana 16:9** (1296×759, misma escena estática,
  `work\wide-oz\`): parcheado `window169.png` (barra: 55,0 fps, CPU 170 %, GPU 0 %,
  RAM 578 MB, audio 89 ms) vs normal `window169-normal-b.png` (39,7 fps, CPU 120 %,
  GPU 0 %, RAM 583 MB, audio 73 ms, barra `stretched x1.5`); SSIM **0,83521**, RMSE
  **26,68**, dHash 19, aHash 4 (`window-metrics-b.json`). En la ventana normal la
  figura se ve ensanchada; en la parcheada tiene proporción natural y se ve más campo
  lateral, con el HUD/tutorial igual de estirado en ambas. La corrida normal también
  llegó a 10000 frames sin `missing code`. El runner JP parcheado quedó en
  `work\wide-oz\ps2run-oz-wide.exe`; se restauró el `ps2run.exe` JP normal (hash igual
  al respaldo) y `generated/oz` normal.
- El registro del menú se automatiza con `scripts/register-overlay.py`, que saca
  `menu.bin` de `OL.BIN`, escribe la imagen completa y una imagen por cada dirección de
  `_static_init`, y emite las entradas del rango de texto. `_static_init` es una **tabla
  de punteros** (en PAL, `0x1A1B20` apunta a `0x1A1B00`): el script crea la imagen en la
  dirección apuntada, que es donde está el código.

## Contenido extraído: jugar sin ISO

Igual que en Yakumo, el ISO se usa **una sola vez**: la preparación extrae todo su
contenido a una carpeta y después el juego lee de ahí.

- Extractor: `scripts/extract-disc.py` (ISO 9660, capas simples y dobles). Escribe el
  árbol de archivos sin el `;1` y un marcador `.extracted` con serial y tamaño.
- Runtime: `patches/ps2-native-recomp-sword.patch` agrega el modo carpeta a
  `runtime/src/disc.cpp`. Cada archivo ocupa un rango de sectores virtuales y un
  `read(lba, count)` se sirve del archivo que lo contiene; el juego pide sectores y no
  nota la diferencia. Lo que pasa el final de un archivo se rellena con ceros, como el
  relleno del disco.
- Uso: `ps2run ... --disc <carpeta>` (el launcher lo hace solo si `.extracted` existe).

Tamaño medido: 87 archivos, 4,5 GB en `work/game/disc`; el ISO se puede borrar después.

## Memory card

El runtime trae la emulación de tarjeta PS2 en `runtime/src/iop/sio2.cpp`; sólo hay que
pasar `--memcard <archivo>`. Sin el archivo el juego muestra el warning de «No memory
card»; con el archivo (aunque falte, se crea al guardar) el warning desaparece, el
menú principal ofrece `Load Game` y el guardado escribe en esa tarjeta.

Una tarjeta ya formateada se puede crear con el propio tool:

```bash
python scripts/mcformat.py games/sword/memcard.ps2   # 8 MB formateada
```

El juego **no permite guardar hasta terminar el tutorial**, que es largo. Medido desde
el save 100 % (`gameplay-validation` Fases 1–2): en **Modo Bonific. → Guardar** sobre una
copia de la tarjeta, el guardado real escribió **99 páginas** y borró **9 bloques**
(`mcformat.py check` → `RESULT: fine`, misma longitud, SHA-256 y mtime nuevos); al
reiniciar y cargar desde `Load Game`, `NO.01 — Desde el principio` pasó a tiempo
**36:03** y cargó hasta el menú de modos (`work\save-confirm.json`,
`work\save-load.json`, detalles en `docs\analysis\10-validacion.md`). Siguen pendientes
la partida nueva/tutorial y el guardado JP en tarjeta.

## Launcher

`launcher/` es una aplicación propia (MIT, C++20 + SDL2 + ImGui) que prepara y lanza el
juego sin editar archivos a mano:

```bash
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/launcher
build/launcher/bin/overetheria-launcher
```

- **Primer arranque**: pide el ISO, lo valida (`SYSTEM.CNF` con `SLES_537.68`) y
  ejecuta `scripts/prepare-game.ps1` (Windows) o `.sh` (Linux), con registro visible.
- **Video**: escala interna 1×–6×, pantalla completa, 16:9 y PAL/NTSC.
- **Controles**: tabla de 26 acciones; «Cambiar» captura la tecla o el botón del mouse
  y escribe `keys.ini` en la carpeta quick del runtime.
- **Guardado**: ruta de la memory card, abrir carpeta y restablecer.
- **Jugar/Detener** y CLI para CI: `--version`, `--data-dir`, `--check-iso`,
  `--prepare`, `--play`.

Los datos (configuración, tarjeta, `keys.ini`, savestates) viven en `data/` junto al
ejecutable o, si no se puede escribir, en `%APPDATA%/OverEtheria`. Ver
[`launcher/README.md`](../../launcher/README.md) y el change
`aspec/changes/native-launcher/`.

### Progreso de la preparación

Los scripts `prepare-game.ps1`/`.sh` escriben `[progress] <0-100> <texto>` en su
registro al empezar y terminar cada fase; el launcher lee la última línea y muestra una
barra con el porcentaje y el paso actual. Dentro de la copia del contenido,
`extract-disc.py --progress-base/--progress-end` traduce los MB copiados a porcentaje
real. El registro se escribe en vivo (streaming), no al final.

El nombre del ejecutable también depende de la plataforma (`ps2run.exe` en Windows,
`ps2run` en Linux/macOS); `--print-paths` lo imprime y `--last-progress <log>` permite
ver qué porcentaje entiende el launcher (útil para diagnóstico y CI).

## Receta para el próximo overlay

`OL.BIN` carga módulos en `0x100000` y `0x154000`, ambas dentro de la ventana
`0x100000..0x1A1B40` que declara el ELF. Para registrar la primera misión:

1. correr el juego hasta que cargue el overlay de misión con
   `PS2_DUMP=... explore_ram.bin` (o `--misses`) y localizar su base;
2. guardar la imagen de RAM desde esa base como
   `games/sword/overlays/<base>_<crc>.bin` (la cabecera `MWo3` ya trae su rango de
   texto);
3. si el juego se detiene con `missing code`, agregar la dirección a
   `entries.txt` (o sembrar el texto con `scripts/make-overlay-entries.py`);
4. reconstruir con `port.sh ... --no-explore` y repetir.

El límite conocido es `windows.py`/`ee_live`: captura 16 KiB por ventana y corta en
`0x40000`; un overlay de misión más grande que eso hay que cargarlo a mano como en el
paso 2.

## Estado publicado (dashboard)

El estado del port se mantiene en `docs/status/` y se publica como dashboard estático en
GitHub Pages: <https://ancletoceo.github.io/OverEtheria/>. La fuente editable es
`docs/status/port_status.json` y `docs/status/milestones.json`; los SVG del README y
`modules_tree.json` se regeneran con un comando y `--check` falla si no coinciden:

```bash
python scripts/generate-status.py           # regenera
python scripts/generate-status.py --check   # verifica (CI: job verify de pages.yml)
```

Reporte técnico: [`docs/STATUS.md`](../STATUS.md).

## Línea base de video (issue #21, 2026-12-24)

Medición desde `work/state-play.state` (frame 19900, combate del Prólogo con HUD) para
`graphics-upscale-widescreen` Fase 0.

**Cómo aplica hoy el launcher y el runtime**

- `launcher/src/platform.cpp` pasa `PS2_SCALE=<scale>` (1–3, `config.cpp` lo acota) y
  `--widescreen` si está marcado; la UI indica «For now widescreen stretches the image;
  Hor+ is planned».
- `host/window.cpp`: crea ventana de 960×720 (4:3) o 1280×720 (16:9) y fija
  `SDL_RenderSetLogicalSize(w, w*3/4)` o `w*9/16`; `runtime/src/gs/gpu/gpu.cpp` usa
  `aspect = 16/9` o `4/3`; `runtime/src/kernel.cpp` avisa al juego 16:9 vía OSD config.
- En captura headless (`--frames-dir`) los frames son **idénticos** con y sin
  `--widescreen`: `frame_19980`, `frame_20100` y `frame_20180` dan 512×447, `nonblack=1.000`
  y la misma media RGB en `work/video-43/` y `work/video-169/`. El framebuffer del juego
  no cambia (píxeles PS2 no cuadrados; 512×448); no hay FOV nuevo, sólo estiramiento en
  la presentación.

**Capturas de ventana** (`--load-state state-play --frames 21500 --window` [±
`--widescreen`], `scripts/capture-window.ps1` a los 14 s; imágenes en `work/video-win/`,
no versionadas):

| | 4:3 (`win43.png`) | 16:9 (`win169.png`) |
|---|---|---|
| Captura (con título/bordes) | 976×759 | 1296×759 |
| Cliente | 960×720 (1,333) | 1280×720 (1,778) |
| Título: fps / CPU / GPU / RAM | 39,3 fps / 117 % / 1 % / 585 MB | 38,8 fps / 98 % / 0 % / 604 MB |
| Audio | 55 ms, stretched ×1,8 | 76 ms, stretched ×1,6 |
| Icono circular del HUD (`x 0`) | 27×18 px, proporción 1,50 | 35×18 px, proporción 1,94 |

El icono de la moneda gana **+29,6 % de ancho con la misma altura** (35/27; la ventana
gana 1,333): el HUD se estira con la escena.

Métricas perceptuales (`scripts/video-metrics.py` con histograma de 16 bins, dHash/aHash
de 64 bits, SSIM global sobre grilla de 128×128 y RMSE):

| Comparación | SSIM | RMSE | dHash dist | aHash dist | Mismo tamaño |
|---|---:|---:|---:|---:|---|
| `frame_20100.ppm` 4:3 vs 16:9 (headless) | 1,00000 | 0,00 | 0 | 0 | sí (512×447) |
| `win43.png` vs `win169.png` (momentos distintos) | 0,97694 | 9,86 | 6 | 6 | no (976×759 vs 1296×759) |

Los frames headless de la misma escena son **idénticos píxel a píxel** con/sin
`--widescreen`; la diferencia visible está sólo en la ventana presentada.

**A/B de fps controlado 4:3 vs 16:9 (Fase 2)**: mismo `work\wide\ps2run-wide.exe` +
`work\wide\patched\SLES_537.68`, `state-chapter1.state` (13000→13600, 600 frames),
`--axis 13050:rx:200:550` (misma cámara), `--window`, card 100 %:

| Run | Resultado | Tiempo | fps |
|---|---|---:|---:|
| 4:3 (`work\fps-43.json`) | PASS, 2 capturas | 17,68 s | 33,94 |
| 16:9 (`--widescreen`, `work\fps-169.json`) | PASS, 2 capturas | 17,38 s | 34,52 |

Diferencia +1,7 % (dentro del ruido), sin regresión. Las capturas internas
`frame_13200.ppm`/`frame_13600.ppm` son **idénticas byte a byte** en ambos modos
(512×447, SHA-256 `8a253f3ca9cea3a3…`): `--widescreen` sólo afecta la presentación.
Para correr el runner copiado se copiaron `SDL2.dll`, `dxcompiler.dll` y `dxil.dll` a
`work\wide\` y se pasaron rutas absolutas.

## Widescreen Hor+ y capa 2D 4:3 (Fases 2–5, 2026-12-25)

**Implementación**

- **Hor+ en el C++ generado**: `scripts/patch-horplus.py` (idempotente; test
  `tests/python/test_patch_horplus.py` 2/2) reescribe los sitios de proyección del
  C++ generado (`0x3FAAAAAB` + `div.s`, equivalentes a los parches PAL/JP) para que,
  cuando `widescreen_horplus()` (`runtime/src/system.cpp`, `--widescreen`) es
  verdadero, el store del FOV reciba `f0·4/3` (`mul.s`) en vez de `f0`. Se engancha
  en `scripts/prepare-game.ps1`/`prepare-game.sh` con `PS2_HORPLUS_PATCH` y también
  en `port.sh`, sin tocar el ELF extraído. En 4:3 queda intacto. 21:9 no se ofrece
  (la spec lo permite como opción deshabilitada).
- **Frustum/culling**: no hay planos laterales fijos al 4:3 en el ELF; las pruebas
  con cámara girada y misiones muestran los objetos nuevos de los bordes sin
  pop-in (`fresh-169` vs `fresh-43`: bandas laterales no negras al 100 %).
- **Capa 2D en área segura**: `runtime/src/gs/gs.cpp` clasifica la capa 2D por q
  uniforme (`is_2d_layer`, q ≥ 0,9; en este juego llega por VU1 path 1) y la
  comprime ×0,75 alrededor de x=256. Los overlays 2D a pantalla completa sobre una
  escena 3D (`is_fullscreen_2d` + `is_scene_3d`) no se comprimen; en frames puros
  2D (menús, FMV) el fondo también entra al squeeze. Una cobertura por frame
  (grilla 16×14, umbral 140 celdas, `mark_2d_coverage`/`hud_frame_advance`) sin
  escena 3D activa `hud_pillarbox()`, que pinta las bandas laterales negras en el
  blit de ventana (`blit.wgsl` bit 3 del campo `options`), en las lecturas GPU
  (`gpu::display`/`display_async`) y en el rasterizador CPU (`gs::display`).
  `--hud-wide` desactiva el área segura (modo extendido).
- **Launcher**: pestaña Video con `hud = safe|wide` (`Config.hud`, radios y textos
  ES/EN; `config_test` roundtrip/alias; 114 keys de i18n), persistido en
  `launcher.ini`, y `spawn_game` pasa `--hud-wide` cuando corresponde.

**Mediciones** (capturas en `work\horplus\`, métricas `work\horplus-metrics.json`;
todas con `--frame-at` determinista y `--frame-every 0`):

| Caso | Corrida | SSIM área 4:3 | Bandas laterales |
|---|---|---:|---|
| Menú principal (`state-menu`, 4920) | 4:3 vs `--widescreen`, headless | **0,97437** | negras (máx. 0) |
| `Selecc. etapa` (`state-stages`, 7340) | 4:3 vs `--widescreen`, headless | **0,96890** | negras (máx. 0) |
| FMV `.PSS` (`state-movie`, 8860, ventana) | 4:3 vs `--widescreen` | **0,98276** | negras (máx. 0) |
| Diálogo 2 retratos (`state-modes`, 9000/10000) | 4:3 vs `--widescreen` | **0,95308/0,95345** | escena 3D, no negras |
| Gameplay con HUD (`state-stages`→11000, ventana) | 4:3 vs `--widescreen` | **0,86475** | escena 3D, no negras |
| HUD superior izquierdo (mismo frame 11000) | recorte 4:3 vs 16:9 | **0,89955** | — |

Ejemplos reproducibles:

```powershell
# menú / selección de etapa
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-menu.state --frames 4930 --frame-at 4920 `
  --frames-dir work\horplus\menu-s3-169 --frame-every 0 --widescreen `
  --log work\horplus-menu-s3-169.log --out work\horplus-menu-s3-169.json
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-stages.state --frames 7350 --frame-at 7340 `
  --frames-dir work\horplus\stages3-169 --frame-every 0 --widescreen `
  --log work\horplus-stages3-169.log --out work\horplus-stages3-169.json
# FMV desde el savestate del video (ventana)
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-movie.state --frames 8860 --frame-at 8860 `
  --frames-dir work\horplus\movie-state3-169 --frame-every 0 --window --widescreen `
  --log work\horplus-movie-state3-169.log --out work\horplus-movie-state3-169.json
# diálogo de dos retratos (Prólogo, pulsos documentados de state-modes)
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-modes.state --frames 10000 --frame-at 9000 --frame-at 10000 `
  --frames-dir work\horplus\dialog-169 --frame-every 0 --window --widescreen `
  --press 5600:cross:8 --press 7000:cross:5 --press 7140:cross:5 `
  --press 7280:cross:5 --press 7420:cross:5 --press 7560:cross:5 `
  --press 7700:cross:5 --press 7840:cross:5 --press 7980:cross:5 `
  --press 8120:cross:5 --press 8260:cross:5 --press 8400:cross:5 `
  --press 8540:cross:5 --press 8680:cross:5 --press 8820:cross:5 `
  --press 8960:cross:5 --press 9100:cross:5 --press 9240:cross:5 `
  --press 9380:cross:5 --press 9520:cross:5 --press 9660:cross:5 `
  --press 9800:cross:5 --press 9940:cross:5 `
  --log work\horplus-dialog-169.log --out work\horplus-dialog-169.json
```

La medición de `--hud-wide` (`work\horplus-ch1s-169wide.json`, PASS 13120 frames)
confirmó el modo extendido sin squeeze; el testimonio de HUD/2D en gameplay es
`work\horplus\fresh-169\` y `work\horplus\play-169\frame_13080.png`.

**Multiplicadores internos 1×–6× (Fase 4)**: ampliado el límite de `PS2_SCALE` de 3 a 6
en `runtime/src/gs/gpu/gpu.cpp` (`g_scale`), `host/keymap.cpp`/`window.cpp`/quickmenu
(parseo 1–6 y ciclo del menú) y `launcher` (`Config.scale` 1–6, radios 1x–6x en la
pestaña Video y textos ES/EN; `config_test` actualizado a 6). `patches/
ps2-native-recomp-sword.patch` regenerado (24 archivos; incluye Hor+, HUD 4:3/pillarbox y
`--hud-wide`) y aplica limpio sobre el commit
pineado (`git apply --check`). Medición desde `state-chapter1.state` (13000→13200, 200
frames con `--window`, `--env PS2_SCALE=N`, `--frame-at 13200`, misma escena):

| `PS2_SCALE` | Captura (fuente × N) | Tiempo | fps |
|---|---|---:|---:|
| 1× (`work\scale-1.json`) | 512×447 | 8,48 s | 23,58 |
| 2× (`work\scale-2.json`) | 1024×894 | 12,23 s | 16,36 |
| 3× (`work\scale-3.json`) | 1536×1341 | 21,44 s | 9,33 |
| 4× (`work\scale-4.json`) | 2048×1788 | 34,38 s | 5,82 |
| 5× (`work\scale-5.json`) | 2560×2235 | 49,54 s | 4,04 |
| 6× (`work\scale-6.json`) | 3072×2682 | 65,44 s | 3,06 |

Los seis **PASS** sin `missing code`; capturas en `work\scale-N\frame_13200.ppm` y logs
`work\scale-N.log`. `ctest` 2/2 (`i18n_catalog`, `config_roundtrip` con escala 6) en
Windows y WSL Linux tras recompilar launcher. En la Intel UHD 620 de esta máquina 3× ya
cae a 9,33 fps: la guía práctica es 1×/2× en iGPU, 3× como objetivo en GPU dedicada a
1080p, y 4×–6× quedan soportados pero solo tienen sentido en GPUs potentes (a 6× son
~144 MB de VRAM escalada por buffer y ~3 fps acá). Alineación medida con box-downsample
de las capturas 2×/3×/6× contra la referencia 1× (`work\scale-down-*.json`): SSIM
0,98719/0,98708/0,98188 y RMSE 3,98/3,99/4,73 (dHash 1). **Half-pixel (cerrado
2026-12-25)**: centrar los subpíxeles (`(sub+0.5)/SCALE-0.5`, 1× intacto) dio 3×
SSIM 0,99009/RMSE 3,57 pero 2× peor 0,98536/4,36; redondear además el muestreo
nearest a `floor(u+0.5)` empeoró ambos (2× 0,97630/5,47; 3× 0,97930/5,07); se
revirtió `gs.wgsl` al baseline. La alineación actual reproduce 1× sin costuras
visibles en `work\scale-3\frame_13200.ppm` (recorte 600×600 en
`work\scale-3-crop.png`), el clamp de coordenadas ya está en `wrap_coord` y no hay
una escena de rejilla adicional en el juego; se acepta el baseline como la
alineación sin offset (las alternativas introducen una desviación de medio píxel o
pérdida de SSIM). Evidencia: `work\scale-center*.json`, `work\scale-down-*.json`.

**Filtro de presentación (Fase 4)**: el runtime ya traía el filtro de blit en
`runtime/src/gs/gpu/blit.wgsl` (`PS2_LOOK`/`look` en `keys.ini`): **0 = crisp** (entero,
píxeles duros con mezcla sólo junto al borde), **2 = soft** (bilineal), **5 =
sharp_edges** (Catmull-Rom + *contrast-adaptive sharpening* + suavizado de bordes; 4 es
el mismo sin edge AA y 1/3 añaden edge AA a los otros). Se expuso en el launcher como
`filter = integer|bilinear|cas` (default `cas`, también acepta alias `crisp`/`soft`/
`sharp_edges`) persistido en `launcher.ini`, con radios en la pestaña Video, textos
ES/EN (`Presentación`, `Entero`, `Bilineal`, `CAS`) y mapeo en `apply_environment`:
`integer`→`PS2_LOOK=0`, `bilinear`→`2`, `cas`→`5`. `config_test` cubre roundtrip,
default y alias (`i18n_test`: 110 keys; `ctest` 2/2 en Windows y WSL). Evidencia visual
desde `state-menu.state` (ventana, `PS2_LOOK=N`, captura `scripts\capture-window.ps1`):
`work\filter-integer.png`, `filter-bilinear.png`, `filter-cas.png` (976×759); luma
76,69/77,08/76,95 y dHash distintos (`…17`, `…0f`, `…1f`; `work\filter-metrics.json`),
con corridas `work\filter-integer2.json`/`filter-bilinear.json`/`filter-cas.json`
**PASS** (5300–5600 frames, 42–48 fps).

**FMV `.PSS` (Galería de videos)**

Desde `state-modes` → Galerías → `Galería de videos` (frame 7700: lista `Películas` con
miniaturas), `cross` en 7900 reproduce la primera película (`work\gallery-movie.json`
**PASS**, 11500 frames, 56,96 fps con ventana; frame 9000 con subtítulos, PPM 512×447).
Capturas de ventana a los 72 s (`scripts/capture-window.ps1`; `work\movie-win/`):

| | 4:3 (`movie43.png`) | 16:9 (`movie169.png`) |
|---|---|---|
| Captura / cliente | 976×759 / 960×720 | 1296×759 / 1280×720 |
| Fps / CPU / GPU / RAM | 61,9 / 100 % / 0 % / 577 MB | 58,8 / 107 % / 0 % / 577 MB |
| Audio | 90 ms | 56 ms |
| Métricas vs la otra | SSIM 0,89727, RMSE 29,02, dHash/aHash dist 4 | — |

El orbe circular del FMV se ve como elipse y la figura se ensancha en 16:9 (mismo
fichero que el panel de gameplay: el estiramiento se aplica a toda la presentación).

`scripts/video-metrics.py` reproduce las medidas:

```powershell
tools\python\python.exe scripts\video-metrics.py work\video-win\win43.png work\video-win\win169.png `
  --yellow-bbox 30,140,220,240 --compare --json work\video-win\metrics.json
tools\python\python.exe scripts\video-metrics.py work\video-43\frame_20100.ppm work\video-169\frame_20100.ppm --compare
tools\python\python.exe scripts\video-metrics.py work\movie-win\movie43.png work\movie-win\movie169.png --compare
```

Pendiente de la línea base: cubierto por §Widescreen Hor+ y capa 2D 4:3 (par
determinista 4:3/16:9 del FMV en `work\horplus\movie-state-43` vs
`movie-state3-169`; objetos laterales y círculos en las capturas de misión).

### Costuras en la malla del FMV al escalar (2026-12-26)

`work\barkley-crops\fmv_zoom.png` y `lines in streched fmv.png` (16:9 a ancho completo)
mostraban líneas diagonales punteadas sobre el video. Medido desde
`work\state-movie.state` (frame 8860, headless, `--widescreen --hud-wide`): en
`work\barkley-repro\scale3-movie\frame_08860.ppm` (1536×1341, `PS2_SCALE=3`) hay 85
píxeles exactamente 0 sobre el fondo brillante, todos en los subpíxeles (1,2)/(2,1) de su
píxel lógico y con `(x+y) mod 192 = 189`; a 6× hay 382; a 1×/2×/4× ninguno. El `DISPFB2`
que se presenta tiene `DBY=1` (`disp-movie.log`), así que esos puntos caen en
`x_fb + y_fb = 64·k`, la diagonal compartida de los 112 triángulos de 64×64 del `.PSS`
(`PS2_TRACE_DRAWS=8860`: prim 5 `#206–317`, textura 512×512; vértices en
`work\barkley-repro\trace-movie.log` y `trace-movie-v.log`).

Causa: con Direct3D 12 + DXC (`EXPLICIT_FMA=true`) `cross2(a,b,c,d) = fma(a,b,-(c*d))` no
es antisimétrico entre los dos triángulos que comparten una arista; en una escala que no
es potencia de dos (3, 5, 6) las coordenadas subpíxel no son binarias exactas y un punto
sobre la arista puede quedar fuera de ambos (hueco, 0) o dentro de ambos (doble mezcla).
Una simulación en `f32`/FMA de la malla da un error máximo `|w| = 2,46e-7`. El rasterizador
CPU no aplica `PS2_SCALE`: con `PS2_GS=cpu` y `PS2_SCALE=3` la captura sigue siendo 512×447
(`work\barkley-repro\cpu-scale3-movie\`), así que la ruta escalada es sólo GPU.

Fix en `runtime/src/gs/gpu/gs.wgsl` (`edge_in`): en escalas que no son potencia de dos la
arista propietaria (`inclusive`) acepta `w >= -1e-6` y la otra exige `w > 1e-6`; en
1×/2×/4× queda la regla top-left original y el CPU no cambia.
`patches/ps2-native-recomp-sword.patch` regenerado (27 archivos; añade `gs.wgsl`, `git apply
--check` OK sobre el commit pineado `2635083`).

Medido tras el fix (scans y capturas en `work\barkley-repro\fix4-movie-s*`, JSON del
scenario en `work\barkley-repro\`):

| Caso | Antes | Después |
|---|---:|---:|
| FMV ancho completo 3×, píxeles 0 en diagonales | 85 | **0** |
| FMV ancho completo 6×, píxeles 0 en diagonales | 382 | **0** |
| FMV ancho completo 1×/2×/4×/5×, píxeles 0 | 0 / 0 / 0 / — | **0** en todos |
| FMV 4:3 (squeeze ×0,75) 3×, vs shader original | — | **0 px** de diferencia |
| Menú principal 3×, vs shader original | — | **0 px** de diferencia |
| Menú, stage select y gameplay 1×, vs shader original | — | **idénticos** (SHA-256) |
| Diálogo de dos retratos 1×, vs shader original | — | **idéntico** (SHA-256 `A0598392…`) |
| Gameplay con HUD 3×, vs shader original | — | 18 px de 2,06 M (SSIM 1.00000, RMSE 0.00) |
| FMV ancho completo 3×, vs shader original | — | 758 px de frontera, SSIM 0.99997, RMSE 0.51 |
| Ventana 16:9 ancho completo 3×, CAS (`winfix3.png`) | líneas diagonales | sin líneas |
| FMV 3× headless, fps (62 frames) | 17,39 | 18,6 (sin regresión) |

Comandos reproducibles:

```powershell
# matriz de escalas ([[--hud-wide]] para ancho completo)
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-movie.state --frames 8862 --frame-at 8860 `
  --frames-dir work\barkley-repro\fix4-movie-s3 --frame-every 0 --widescreen --hud-wide `
  --env PS2_SCALE=3 --log work\barkley-repro\fix4-movie-s3.log --out work\barkley-repro\fix4-movie-s3.json
# traza de la malla del FMV
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-movie.state --frames 8862 --frame-at 8860 --widescreen --hud-wide `
  --env PS2_TRACE_DRAWS=8860 --env PS2_TRACE_VERTS=206,317 `
  --log work\barkley-repro\trace-movie-v.log --out work\barkley-repro\trace-movie-v.json
# A/B contra el shader original (work\barkley-repro\orig-gs.wgsl extraído de git HEAD)
... --env PS2_GS_SHADER=C:\repos\etheria\work\barkley-repro\orig-gs.wgsl
```

### Líneas del diálogo 2D en 16:9 (2026-12-26)

`line in textbox when 16＞9 wuth 4＞3 hud.png` mostraba una línea vertical en el centro del
cuadro de texto y una horizontal sobre el borde de un panel. Medido desde `state-modes`
(frames 9000/10000, pulsos documentados) en las cuatro combinaciones 4:3/16:9 ×
headless/ventana:

- `work\horplus\dialog-43` (4:3 headless) y `work\barkley-repro\dialog-43-win` (4:3 ventana,
  idéntico byte a byte) muestran **las mismas dos líneas** que 16:9
  (`work\barkley-repro\dialog-169-hl` headless, `work\horplus\dialog-169` ventana): banda
  vertical en x=255–265 (luma media 78,4 vs flancos 64,8/71,8) y fila 286 con desviación
  +91,6 (4:3) / +84,9 (16:9). El área 2D 4:3 comprimida ×0,75 contra el área segura 16:9
  difiere 2,33/255 de media (1.448 px >30 de 130.560, remuestreo/texto); métricas en
  `work\barkley-repro\dialog-seam-metrics.json`.
- Traza del frame 10000 (`PS2_TRACE_DRAWS=9999,3`, `work\barkley-repro\trace-dialog.log`,
  vértices y textura en `trace-dialog2.log` / `panel_*`): los paneles son 60 quads de 64 px
  (`#14362–14481` y `#14531–14650`, `prim 4`, path 1/VU1, `q=1`, TBP 3700 PSMT8 64×64) con
  `u` 0→1 en cada mitad de 256 px y reset en x≈256,5; la línea horizontal es una tira de
  1 px del propio juego (`#14663–14671`, 9 prims, bbox −5,286 a 409,287, misma textura, alfa
  degradada 0x3F→0x00); la vertical es el haz de luz 3D `#7599–13807` (path 1, bbox 234,−32
  a 312,259, núcleo en x 255–263, ya visible sobre el panel en la escena) visto a través del
  panel translúcido (alfa 0x65). Las copias de framebuffer (`#14060–14083`, TBP `E00` CT32
  512×512) ya las excluye del squeeze el guard `reads_framebuffer`.

Causa descartada como costura del widescreen: las dos líneas son contenido del juego
presentes en 4:3 y el `squeeze_2d` las reproduce fielmente (los vértices 256,438/256,5 sólo
pasan a 256,33/256,375 px, sin grieta). Sin cambios en `runtime/src/gs/` ni en
`patches/ps2-native-recomp-sword.patch`. Queda abierta la comparación con PCSX2 y el
diálogo de un retrato de Fiel (línea subpíxel ~0,6 px en el borde de tile), que no está en
`state-modes` y necesita un savestate reproducible; decisión `dialogue-seam-game-content` y
change `fix-dialogue-textbox-seams`.

Comandos reproducibles:

```powershell
# matriz 4:3/16:9 x headless/ventana: añadir --widescreen (16:9) o --window según el caso;
# pulsos: --press 5600:cross:8 y --press 7000:cross:5 cada 140 frames hasta 9940
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-modes.state --frames 10000 --frame-at 9000 --frame-at 10000 `
  --frames-dir work\horplus\dialog-43 --frame-every 0 `
  --log work\horplus\dialog-43.log --out work\horplus\dialog-43.json
# traza (vértices y textura en trace-dialog2.log; PS2_DUMP_TEXAT con ruta absoluta)
... --env PS2_TRACE_DRAWS=9999,3 --env PS2_TRACE_VERTS=14531,14650 `
  --env PS2_DUMP_TEXAT=14362,C:\repos\etheria\work\barkley-repro\panel
```

### HUD 2D duplicado en 16:9 con área segura 4:3 (2026-12-27)

`hud 2d duplicate when 4：3 hub in 16：9 windows.png` y `hud dupluicated in 16＞9 with 4＞3 hud.png`
mostraban el HUD de gameplay dos veces: la copia nítida en el área segura 4:3 y un fantasma
en `x·0,5625`. Reproducido en headless (env `PS2_EE_LIVE=1 PS2_VU_LIVE=1`) desde
`state-chapter1` (13080), `state-aventura` (6905, ver transitorio) y `state-chapter2`
(13060): 4:3, `--widescreen` y `--hud-wide`, GPU y CPU; capturas y JSON en
`work\hudfix\{before,after}\`.

**Traza** (`PS2_TRACE_DRAWS=13079,2`, `work\hudfix\trace-ch1-169.log`, con
`PS2_TRACE_DISPLAY=1`): DISPFB1/2 alternan `0x1000`/`0x1070` → campo FBP 0/`0x70` → TBP
0/`E00`. El frame 13079 tiene 245 grupos de dibujo; los únicos muestreos `PSMCT32` 512×512
son:

- `#20166–20181` (16 prims, box 0,0–384,458) y `#20182–20189` (8 prims, box
  256,0–512,458): prim 5, path 1, `q=2`, `TEX0 tbp 0` (DISPFB), destino `fbp E00`, blend
  aditivo — copia a pantalla completa del framebuffer de display (frame anterior, HUD ya
  comprimido ×0,75). `is_2d_layer` los clasifica como 2D (`q` uniforme) y `squeeze_2d` los
  comprime otra vez → HUD a `x·0,5625` y bandas laterales vacías.
- `#84–85` y `#20194–20219` (`TEX0 tbp E00`, `q=2/1000`): reducción 128×128 del frame
  actual al buffer de brillo `3F00`, que `#20380–20403` vuelve a dibujar a pantalla
  completa; también lecturas de framebuffer.

El mismo patrón aparece en `state-aventura` (`#26636–26669`), `state-chapter2`
(`#18878–18901`) y en el diálogo (`#14060–14083`, ya documentado arriba). En menú y
selección de etapa no hay ninguna textura CT32 ≥512×512; en el FMV la única CT32 512×512
es la del vídeo (`tbp 3200`), que no es DISPFB → sin falsos positivos.

**Guard** (`runtime/src/gs/gs.cpp`, `reads_framebuffer(s)`): dentro de
`ps2::hud_safe_area()`, un pase `is_2d_layer` que muestrea el framebuffer no se comprime y
se queda en coordenadas de pantalla. Criterio: atributo efectivo (PRIM o PRMODE según
PRMODECONT) con TME, `TEX0.PSM = PSMCT32`, `TW/TH >= 512` y `TBP` igual al campo FBP de
DISPFB1 o DISPFB2 (`(dispfb & 0x1FF) * 32`), cubriendo los dos circuitos de display.

**Métrica del fantasma** (`scripts/hud-ghost-metrics.py`): NCC de magnitudes de borde
entre el frame y la referencia 4:3 comprimida `hud_scale·0,75` alrededor de x=256 sobre el
footprint del fantasma (fuera de la máscara nítida dilatada), en dos recortes de HUD
(filas 8–130 y 356–446); umbral 0,20 sobre el máximo:

| Caso (JSON) | Recorte | 16:9 antes | 16:9 después | 4:3 / `--hud-wide` |
|---|---|---:|---:|---:|
| Chapter 1 13080 (`ghost-ch1-gpu.json`, `-cpu.json`) | top / bottom | 0,3592 / 0,3038 | −0,1038 / −0,0095 | −0,2036 / −0,0511 |
| Chapter 2 13060 (`ghost-ch2-gpu.json`, `-cpu.json`) | top / bottom | 0,0180 / 0,5509 | 0,0276 / 0,1235 | 0,0322 / −0,0072 |
| Arena 6920 (`ghost-av-gpu.json`, `-cpu.json`) | top / bottom | 0,5361 / 0,2465 | 0,0815 / −0,0152 | 0,0055 / −0,1059 |
| Diálogo 10000 (`ghost-dialog-gpu.json`, recorte `dialog` 40,55–460,380) | dialog | 0,1692 | 0,0647 | 0,0624 |

En el diálogo los paneles ocupan casi todo el ancho, así que el fantasma se solapa con la
capa nítida y su puntaje queda por debajo del umbral de gameplay (0,20); aun así baja 2,6×
y el diff antes/después del frame 10000 (4,66 de media, 14,4 % de píxeles >10) muestra las
copias fantasma de «Cain», los textos, los retratos y «Avance rápido» eliminadas, sin
costuras nuevas.

`work\horplus\play-169\frame_13080.png`, `gpu-ch1.png` y `cpu-ch1.png` dan el mismo 0,3592
que el build sin guard; `play-43` y `wide-ch1.png` dan −0,0511 (sin fantasma). En
`state-aventura` frame 6905 el savestate se cargó en 4:3 y sus framebuffers alimentan la
copia de pantalla durante los primeros frames: con el guard el HUD del estado queda a
escala 1,0 y se desvanece (media en la máscara del escudo 163,0 → 60,0 → 42,5 → 39,4 →
38,7 → 38,6 en 6901–6912; `ghost-av-6905-gpu.json` 0,0396/0,0547 sin fantasma 0,5625 en
ninguno); desde ~6910 el frame es estable y el fantasma 0,5625 aparece sin el guard (0,5361
a 6920).

**Regresión** (`work\hudfix\regression-metrics.json`): capítulo 1, arena y capítulo 2 en
4:3 y `--hud-wide` son idénticos byte a byte antes/después (SHA-256) en GPU y CPU; menú,
selección de etapa y FMV en 16:9 también son idénticos byte a byte antes/después (el guard
no cambia esos frames), conservan bandas negras (máx. 0, fracción no negra 0,0) y SSIM del
área 4:3 0,99979 / 0,99316 / 0,99901–0,99902 contra el 4:3 comprimido ×0,75 (GPU y CPU);
diálogo de dos retratos (10000) SSIM 0,95056 GPU / 0,95063 CPU; gameplay con bandas
laterales al 100 % no negras (escena 3D). Las barras/emblema del HUD mantienen la escala
exacta: runs de tinta 4:3 `[24..155]` → 16:9 `[82..180]` (×0,75). fps antes/después
(mismos escenarios, headless) dentro del ruido: ch1 16:9 GPU 12,33 → 11,81, ch2 16:9 GPU
10,95 → 11,27, arena 6920 GPU 5,68 → 5,36.

**Parche y tests**: `patches/ps2-native-recomp-sword.patch` regenerado desde el commit
pineado `2635083` en un worktree limpio (27 archivos; `git apply --check` exit 0). Tests del
runtime de CI compilados desde el parche y en verde: `ps2spu2test`, `ps2disctest`,
`ps2vuregtest`, `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`, `ps2iopboundstest`,
`ps2discinputtest`. `scripts/port.sh sword games/sword/disc.iso --native-only --no-explore`
corrió completo (exit 0, `work\hudfix\port-verify.log`) y el `ps2run.exe` reconstruido
produce un frame 13080 idéntico byte a byte al build previo (métrica −0,0095).

Comandos reproducibles:

```powershell
# captura determinista (--env PS2_GS=cpu para CPU; PS2_EE_LIVE=1 y PS2_VU_LIVE=1 en headless)
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-chapter1.state --frames 13085 --frame-at 13080 `
  --frames-dir work\hudfix\after\ch1-169-gpu --frame-every 0 --widescreen `
  --env PS2_EE_LIVE=1 --env PS2_VU_LIVE=1 `
  --log work\hudfix\after\ch1-169-gpu.log --out work\hudfix\after\ch1-169-gpu.json
# traza de primitivas y registros de display
... --frames 13081 --env PS2_TRACE_DRAWS=13079,2 --env PS2_TRACE_DISPLAY=1
# métrica del fantasma (--hud-scale 1.0 para 4:3 y --hud-wide)
tools\python\python.exe scripts\hud-ghost-metrics.py --reference work\horplus\play-43\frame_13080.png `
  --case before=work\hudfix\before\ch1-169-gpu\frame_13080.ppm:0.75 `
  --case after=work\hudfix\after\ch1-169-gpu\frame_13080.ppm:0.75 --json work\hudfix\ghost-ch1-gpu.json
```

### HUD a ancho completo: blur 2D en batch (2026-12-27)

Con `--hud-wide` los fps caen y la música se hace más lenta al pasar de gameplay a un
diálogo: el `SoundPipe` sigue la velocidad real del juego (`tempo` en `host/stretch.hpp`),
así que cada frame que baja del tiempo real baja el tempo.

**Causa** (`work/barkley-repro/trace-dialog.log`, frame 9999): el juego dibuja un
blur/glow en un buffer offscreen 128×128 CT32 (`0x3F00`) con 6 pasadas de 24 triángulos
(`#14130–14273`, prim 5, path 1, `q=2`, `FRAME fbp 3F00 fbw 2 psm 00`, `TEX0 tbp 3F00
tbw 2 psm 00 128x128`, `ALPHA a0 b2 c2 d1 fix 80`): 12 tiles de ~31×42 px, cada uno dos
triángulos complementarios, con copias `q=0.1` `3E00`→`3F00` entre pasadas. Cada tile
muestrea el buffer entero que escribe (`rect 0,0-127,127`), así que `gpu::draw` lo cerraba
con `emit_all()` por `drawn-under`: un `raster` y un `snapshot` por triángulo (144 shapes
por frame). En safe el squeeze 2D mueve y recorta esos quads (x 65–127, 23–24 px) y deja 92
shapes; en wide se dibujan enteros.

**Fix** (`runtime/src/gs/gpu/gpu.cpp`, bit 16 de `Setup.flags` = `kFlagFeedback`): se marca
el pase texturado que muestrea su propio framebuffer offscreen chico (TME, `TBP=FBP`,
`TBW=FBW`, `PSM` igual, `FBW ≤ 2`, `TW/TH ≤ 128`). En `gpu::draw`:

- la pasada queda en un solo batch con un solo `snapshot` de pre-pasada (`snapshot_batch`
  ya copia la intersección leída/escrita y `gs.wgsl` sirve de `scratch` las lecturas en
  `[snapshot_lo, snapshot_hi)`) en vez de un corte por triángulo; el `drawn_under` de esos
  pases no dispara;
- la pasada siguiente abre batch nuevo: `paints_under` compara triángulos con un test de eje
  separador (los dos triángulos de un tile comparten caja pero no píxeles) y corta si una
  shape pinta píxeles que otra del batch ya pintó, así cada pasada lee lo que escribió la
  anterior (juntar las 6 pasadas en un batch cambia la imagen: 8161 px, máx 35, PSNR 44,8;
  por pasada: 301 px, máx ±2, PSNR 80,5);
- un batch marcado no se mezcla con draws no marcados (`kWhyFeedback` en `PS2_BATCH_LOG=1`),
  `drawn_under` y el resto del batcher no cambian y con el bit apagado el comportamiento es
  idéntico.

Barrido del predicado sobre las trazas (`work/hudfix/trace-*.log`): sólo los grupos
`fbp 3F00 fbw 2 psm 00 128x128 tbp 3F00` — diálogo 36/3 frames, ch1 12/2, aventura 24/3,
ch2 12/3 — y 0 en menú, selección de etapa y FMV.

**Medición** (diálogo desde `work\reports\2026-12-26_21-54-35_f009500\report.state`, 9500 →
9997, headless GPU D3D12 Intel UHD 620; `work\feedback-batch\`):

Chip del frame 9996 (`PS2_GPU_BENCH=497,2`):

| Métrica | safe antes | safe después | wide antes | wide después |
|---|---:|---:|---:|---:|
| comandos | 264 | 182 | 402 | 182 |
| `raster` | 97 | 56 | 166 | 56 |
| `snapshot` | 48 | 7 | 117 | 7 |
| `snapshot only` (ms) | 1,10–1,15 | 1,03 | 1,49–1,71 | 0,94 |
| `everything` (ms) | 17,25–17,53 | 17,31 | 18,93–20,07 | 17,65 |

Batch log (`PS2_BATCH_LOG=1`, frame 9997 y gameplay 13080):

| Frame | modo | antes | después |
|---|---|---|---|
| diálogo 9997 | safe | 97 runs (`drawn-under` 47, 104 shapes) | 56 runs (`feedback` 6, 92 shapes) |
| diálogo 9997 | wide | 166 runs (`drawn-under` 116, 145 shapes) | 56 runs (`feedback` 6, 122 shapes) |
| gameplay 13080 | safe | 84 runs (`drawn-under` 47, 104 shapes) | 43 runs (`feedback` 6, 92 shapes) |
| gameplay 13080 | wide | 153 runs (`drawn-under` 116, 145 shapes) | 43 runs (`feedback` 6, 122 shapes) |

fps de pared A/B en la misma sesión (497 frames, safe vs wide): 1× 37,79/36,60 →
35,99/36,30 s; 2× 40,83/42,49 → 41,69/41,67 s (brecha 4,1 % → 0 %); 3× 68,15/72,79 →
66,22/72,06 s (la brecha de 3× no se mueve fuera de ±2–3 %: el +25 % de fill 2D, ~8 ms a
3×, pesa más que los despachos eliminados); gameplay 3× 11,45/12,28 → 12,05/12,30 s.
`everything` a 3× en corridas únicas: brecha wide−safe 14,4 → 4,0 ms. La iGPU da ±5–10 %
entre corridas de bench; los recuentos de comandos y batches son deterministas.

**Imagen y regresión** (`work\feedback-batch\captures-compare.txt`, 5 escenas × 4:3 / safe /
wide): diálogo 10000, gameplay 13080, menú 4920, selección de etapa 7340 y FMV 8860; todo
byte a byte igual al build previo salvo el glow del diálogo en 4:3 y wide (301 px, máx
±2 LSB). `PS2_GS=cpu` sin cambios (el parche conserva la misma sección de `gs.cpp`). Tests
del runtime de CI 8/8 en verde y `scripts/port.sh sword ... --native-only --no-explore`
exit 0 (`work\feedback-batch\port-sh.log`).

Comandos reproducibles:

```powershell
# chip y batches del frame 9996/9997
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\reports\2026-12-26_21-54-35_f009500\report.state.ps2 `
  --load-state work\reports\2026-12-26_21-54-35_f009500\report.state `
  --press 9520:cross:5 --press 9660:cross:5 --press 9800:cross:5 --press 9940:cross:5 `
  --frames 9998 --widescreen --hud-wide --env PS2_EE_LIVE=1 --env PS2_GPU_BENCH=497,2 `
  --log work\feedback-batch\after\bench-dialog-wide.log --out work\feedback-batch\after\bench-dialog-wide.json
# batch log (--frames 9997, --env PS2_BATCH_LOG=1) y fps (--frames 9997, --env PS2_SCALE=2|3)
```

**Seguimiento** (fuera de este cambio): el squeeze 4:3 también mueve y recorta los quads
`0x3F00` en safe (decisión `hud-wide-offscreen-squeeze`); el fill 2D del ancho completo
(+25 % de píxeles) no se toca aquí.

### Patrón de cuadros del tutorial a PS2_SCALE > 1 (2026-12-27)

La captura `Checkered pattern in transparency effect.png` (brillo rojo del tutorial con
Caín) resultó ser un artefacto del **muestreo de texturas GPU con `PS2_SCALE > 1`**, no del
16:9 ni del blend: con el `report.state` F9 del usuario
(`C:\Users\tendo\OneDrive\barkley\quick\reports\2026-12-27_15-52-13_f004552\`, frame
4552; copia en `work\transparency\user4552\`) el frame a `PS2_SCALE=1` es liso y
`--widescreen --hud-wide` es idéntico a 4:3 byte a byte; a `PS2_SCALE=6` (el `launcher.ini`
del usuario: `scale = 6, filter = cas`) aparece una rejilla de puntos rojos de período
`SCALE` subpíxeles (1 píxel de juego) — en 4:3 y 16:9, con `DTHE=0`, `SCANMSK=0`,
`PABE=0` (`work\transparency\user4552\trace-4553.log`) y también en las capturas de
ventana presentada (`presentado16x9/` del usuario: a 1× y en CPU no). Aparece a 2–5×
(amplitud de fase 73,8 a 2× → 134,3 a 6× en la región del glow, `PS2_GS=cpu` no).

**Causa**: la traza del tutorial muestra el brillo como pipeline de texturas renderizadas
a escala: el ala a `3F00` (128×128 CT32), blur ping-pong `3F00`/`3E00` (`q=0.1`, bilineal),
6 pasadas de 24 tiles de self-feedback `3F00→3F00` (`q=2`, `a0 b2 c2 d1`) y composición
aditiva sobre `E00` (`#32024–32047`). En `gs.wgsl`, `sample()` leía las 4 muestras
bilineales con la capa `k` del subpíxel **de destino** (`k = (sy % SCALE) * SCALE + sx %
SCALE`). En un buffer renderizado a `SCALE > 1` cada capa del texel es un subpíxel real;
indexar por `k` suma un subpíxel del origen a la posición que ya da la coordenada de
textura → sierra de período 1 píxel de juego (bloque de 66→220 en un área que a 1× vale
~68), amplificada por las pasadas de blur con feedback.

**Fix** (`runtime/src/gs/gpu/gs.wgsl`): `sample()` lee las texturas de la capa de subpíxel
0 (la muestra del texel en su posición de resolución de juego); las lecturas de destino
(blend y z, `read_frame`/`load_at`) siguen usando `k`. `raster.cpp` no cambia (el CPU
ignora `PS2_SCALE`). Descartadas: muestrear la rejilla fina de subpíxeles (residuo de fase
y peor contra la referencia 1×: glow 20,0 vs 5,9) y la capa central fija (glow 108,4 vs
68,5).

**Medición** (`work\transparency\user4552\`, tutorial frame 4556; amplitud de fase por
subpíxel en una ventana de 60 subpíxeles del glow y diferencia media del glow contra la
captura 1× del mismo estado):

| `PS2_SCALE` | amplitud antes | amplitud después | glow vs 1× antes | glow vs 1× después |
|---:|---:|---:|---:|---:|
| 1 | 0,0 | 0,0 | 0,0 | 0,0 (mismo md5) |
| 2 | 73,8 | 2,25 | 3,1 | 1,0 |
| 3 | 88,0 | 2,24 | 4,0 | 1,1 |
| 4 | 108,7 | 2,74 | 6,6 | 1,4 |
| 5 | 111,6 | 2,33 | 7,4 | 1,4 |
| 6 | 134,3 | 1,94 | 11,1 | 1,4 |

**Regresión** (`work\transparency\user4552\regress\`): a `PS2_SCALE=1` byte a byte igual
antes/después en tutorial (4556), ch1 (13080), menú (4920), selección de etapa (7340), FMV
(8860) y diálogo (10000); a `PS2_SCALE=6` menú, stages y FMV son además idénticos a 6×
(no muestrean texturas renderizadas), y tutorial y ch1 se acercan a la captura 1× (MAD
6,52 → 5,44 y 5,42 → 4,79). fps a 6× dentro del ruido (mismos taps; `fps_fix.py`: 6,29/4,49
y 4,50/4,59 antes/después en dos pares de corridas).

Comandos reproducibles:

```powershell
# línea base y después (agregar --env PS2_SCALE=6; sin él queda 1×)
tools\python\python.exe scripts\run-scenario.py --game sword `
  --memcard work\transparency\user4552\report.state.ps2 --load-state work\transparency\user4552\report.state `
  --frames 4558 --frame-at 4554 --frame-at 4556 --frames-dir work\transparency\user4552\built-s6 `
  --frame-every 0 --ntsc --widescreen --hud-wide --env PS2_EE_LIVE=1 --env PS2_SCALE=6 `
  --log work\transparency\user4552\built-s6.log --out work\transparency\user4552\built-s6.json
```

**Parche y tests**: `patches\ps2-native-recomp-sword.patch` regenerado (sólo cambia
`runtime/src/gs/gpu/gs.wgsl` respecto del parche anterior; `git apply --check` exit 0 en
`2635083`); los 8 tests del runtime de CI en verde. El clon quedó alineado con el parche
(se quitó el volcado `_alpha.pgm` de `dump_texture`, que no se lleva al parche).

## Hor+ (Fase 1): parche widescreen de PCSX2 validado en PAL

Referencia externa: `patches/SLES-53768_88E95888.pnach` del repo
`PCSX2/pcsx2_patches`, sección `[Widescreen 16:9]` (autor `nemesis2000`, 4 líneas
usables, `gsaspectratio=16:9`). Se obtiene en local con `pnach.py fetch` (CRC
`88E95888`, 1235 B); **no se versiona** porque el repo de patches no trae licencia
propia y el guardrail impide copiar material GPLv3 al código MIT. El flujo del runtime
ya sabe aplicar `.pnach` (`pnach.py apply` → `--patches`/`--toggles`; `port.sh` añade
`--widescreen` solo si la sección es 16:9).

**Sitios e instrucciones (PAL `SLES_537.68`)**

| Sitio | Dirección | Original | Parche |
|---|---|---|---|
| gameplay | `0x5161C0` | `00000000` (nop) | `46010082` (`mul.s f2, f0, f1`) |
| gameplay | `0x5161C4` | `E7A00058` (`swc1 f0, 0x58(sp)`) | `E7A20058` (`swc1 f2, 0x58(sp)`) |
| cutscenes | `0x516590` | `00000000` (nop) | `46010082` (`mul.s f2, f0, f1`) |
| cutscenes | `0x516594` | `E7A00068` (`swc1 f0, 0x68(sp)`) | `E7A20068` (`swc1 f2, 0x68(sp)`) |

Contexto de la función: en `0x5161B0` (y `0x516580`) carga `0x3FAAAAAB` (4/3) con
`lui r2,0x3FAA` + `ori r2,0xAAAB` → `mtc1 f1`; el original en `0x5161C8`/`0x516598`
hace `div.s f0,f0,f1` (0,75·f0) y guarda en `+0x5C`/`+0x6C`; además guarda f0 en
`+0x58`/`+0x68`. El parche inserta `f2 = f0·4/3` y guarda f2 en `+0x58`/`+0x68`,
dejando la estructura de dos valores que `r5 = sp+0x58` pasa a `sub_006D4BE8`
(`jal` en `0x5161D4`). El de gameplay es el que afecta a la escena de misión; el de
cutscenes es el equivalente para cinemáticas.

**Prueba A/B (solo cambia `unit_0015.cpp`)**

```powershell
# pnach local y ELF parcheado (copia; el ELF normal del build queda intacto)
tools\python\python.exe -I tools\ps2-native-recomp\scripts\pnach.py fetch work\elf\SLES_537.68 --out work\elf\fetched --json
tools\python\python.exe -I tools\ps2-native-recomp\scripts\pnach.py apply work\wide\SLES_537.68.winpatched `
  work\wide\patched\SLES_537.68 work\wide\patched\patches.txt --section "Widescreen 16:9" `
  work\elf\fetched\SLES-53768_88E95888.pnach
tools\ps2-native-recomp\build\tools\eerecomp.exe work\wide\patched\SLES_537.68 `
  --entries tools\ps2-native-recomp\games\sword\entries.txt `
  --overlays tools\ps2-native-recomp\games\sword\overlays --out tools\ps2-native-recomp\generated\sword
# sólo unit_0015.cpp cambia de 379 archivos; ninja recompila ese .obj y enlaza ps2run:
set PATH=%CD%\tools\ninja;%CD%\tools\llvm-mingw\bin;%CD%\tools\cmake\bin;%PATH%
tools\ninja\ninja.exe -C tools\ps2-native-recomp\build\native-sword ps2run
# A/B desde el mismo savestate/inputs (ventana; ver más abajo el caveat headless)
tools\python\python.exe scripts\run-scenario.py --game sword `
  --program C:\repos\etheria\work\wide\patched\SLES_537.68 --patches C:\repos\etheria\work\wide\patched\patches.txt `
  --memcard work\memcard-100.ps2 --load-state work\state-stages.state --frames 13500 --window `
  --press 7500:cross:8 --press 8000:cross:8 --press 8800:cross:8 --press 9600:cross:8 --press 10400:cross:8 `
  --frame-at 9000 --frame-at 11000 --frame-at 12800 --frame-every 0 `
  --frames-dir work\wide\chapter1-43 --log work\wide\chapter1-43.log --out work\wide\chapter1-43.json
```

- `--patches`/`--toggles` se añadieron a `scripts/run-scenario.py` (con test sintético
  en `tests/python/test_pipeline_scripts.py`).
- Frame **11000**, mismo HUD `00:00:04` en normal y parcheado (4:3 interno):
  SSIM **0,87110**, RMSE **13,11**, dHash 19, aHash 3; luminancia 73,1 vs 74,6; el HUD
  queda idéntico y sólo cambia la geometría 3D (se comprime en X ×0,75 y entra más
  mundo a los lados). Primitivas dibujadas: 71.335.553 vs 66.339.610 (+7,5 %).
- Frame **12800**: SSIM 0,54058, RMSE 25,37 (tiempo de juego 34 vs 33 s; sólo
  ilustrativo, no es el mismo instante).
- Presentación 16:9 simulada (estirado ×4/3 de 512×447 → 795×447, lo mismo que hace
  la ventana `--widescreen`): normal vs parcheado SSIM 0,87056/RMSE 13,14; el normal
  engorda figura y HUD; con parche la figura recupera la proporción del 4:3 y se ve más
  campo lateral, mientras el **HUD sigue estirado** (Fase 3). Frames de trabajo:
  `work\wide\patched11000-wide.ppm`, `normal11000-wide.ppm`.
- **Caveat**: el parche sólo debe aplicarse con presentación 16:9 (en 4:3 interno la
  geometría queda comprimida; `port.sh` lo automatiza con `gsaspectratio=16:9`). El
  headless desde `state-stages` falló antes de la misión por `missing code at
  0x0015B090` (9787 frames); la validación anterior es con ventana. Fps de una sola
  corrida: 22,75 vs 31,98 (no controlado; no concluir regresión, Fase 2).
- El build normal se restauró al terminar (hash de `ps2run.exe` igual al respaldo;
  `unit_0015.cpp` normal de vuelta).

**Versión japonesa (`SLPM_660.33`) y UNDUB**

ISOs locales añadidos en la raíz del repo (ignorados por git, nunca versionados):

| ISO local | `SYSTEM.CNF` | ELF | Tamaño / CRC |
|---|---|---|---|
| `Oz (Japan).iso` (3.670.179.840 B) | `SLPM_660.33`, `VER=1.02`, `VMODE=NTSC` | `work/extra/jp/SLPM_660.33` | 5.203.948 B / `22031DAA` |
| `The Sword of Etheria (E) UNDUB v1.0.iso` (4.091.645.952 B) | `SLES_537.68`, `VER=1.01`, `VMODE=PAL` | `work/extra/undub/SLES_537.68` | 6.457.864 B / `88E95888` |

- El ELF del **UNDUB es idéntico byte a byte** al PAL original (SHA-256
  `9db4b7bd49e87c0c…`); le aplican las mismas direcciones/parche PAL, cambia sólo el
  contenido de audio/voces del disco.
- `pnach.py fetch work\extra\jp\SLPM_660.33` obtiene
  `SLPM-66033_22031DAA.pnach` (`Oz [NTSC-J]`, sección `[Widescreen 16:9]`, autor
  `nemesis2000`, 4 líneas, `gsaspectratio=16:9`). Direcciones verificadas en el ELF JP:
  - gameplay `0x4F6F20` (nop → `46010082` `mul.s f2,f0,f1`) y `0x4F6F24`
    (`E7A00058` `swc1 f0,0x58(sp)` → `E7A20058` `swc1 f2,0x58(sp)`).
  - cutscenes `0x4F72F0` (nop → `46010082`) y `0x4F72F4` (`E7A00068` →
    `E7A20068`).
  - Contexto idéntico al PAL: en `0x4F6F10`/`0x4F72E0` carga `0x3FAA` + `0xAAAB`
    (`0x3FAAAAAB` = 4/3) → `mtc1 f1`, `addiu r5,sp,0x58/0x68`; `div.s` original en
    `0x4F6F28`/`0x4F72F8`, stores `+0x5C`/`+0x6C`.
- JP y UNDUB ya se ejecutaron con ventana (`ee-live`) según lo documentado arriba;
  `work\oz-headless-flow.json` y `work\oz-headless-play.json` validan JP headless sin
  `ee-live` tras registrar `mission01`/`prg_player_0` y rebuild de `native-oz`.

**Diferencias PAL vs JP (observado)**

| Aspecto | PAL (`SLES_537.68`) | JP (`SLPM_660.33`, `Oz`) |
|---|---|---|
| Título / copyright | `THE SWORD OF ETHERIA`, ©2006 KONAMI, boots con selector NTSC/PAL y menú de 5 idiomas (English, Français, Deutsch, Italiano, Español) | `OZ Over Zenith` / logo `OZ`, ©2005 KONAMI, arranca directo a `PRESS START BUTTON`; sin selector de idioma |
| Texto de menús | Menú principal `Nueva part` / `Cargar part`; modos `Salir / Guardar / Modo Historia / Modo Bonific. / Aventura de secuaces`; Story `Modo Historia / Nueva` (capturas `state-menu`, frame 5450) | Menú principal en inglés `New Game` / `Load Game` (frame 4000, `oz-menu/`); modos `ストーリーモード`, `セーブ`, `ゲーム終了` y dos filas `??????????` con card vacía (frame 4200, `oz-newgame3/`); Story `ストーリーモード` / `新しく始める` (frame 5000, `oz-story/`) |
| Texto en juego | UI PAL en español/inglés: HUD `ALMIRA`, `TIEMPO`, `x 0`, `Misión`; nombres de selección `Fiel` / `Galumn` / `Almira` | Tutorial `□ 連打で連続攻撃` (frame 10000, `oz-mission/`); diálogo `???` / `凄いな…`; pausa `ゲームに戻る / ステージ最初からリトライ / タイトル画面へ`; avance `△ 早送り / START スキップ` (frames `oz-advance/`, `oz-input/`) |
| Confirmación / entrada | `cross` confirma (y avanza diálogos/escenas); `start` pausa/salta | `circle` confirma; `cross` cancela (vuelve al attract); `start` pausa/salta; `--ntsc` y `--memcard`; ventana y headless (sin `ee-live` tras registrar `mission01`/`prg_player_0`) |
| Frecuencia / audio | `VMODE=PAL`, 50 Hz por defecto | `VMODE=NTSC`, 60 Hz (`--ntsc`); JP usa texto japonés en el diálogo y es ISO NTSC-J; UNDUB tiene ELF PAL idéntico y reemplaza el contenido de audio/voces del disco por el japonés (escucha A/B formal de audio JP/UNDUB todavía pendiente) |
| Guardado | `BESLES-53768OZSAV` (strings del ELF); card importada con 14 archivos y 157 clusters | `BISLPM-66033OZSAV` (strings `work/oz-jp.elf`, p. ej. `/BISLPM-66033OZSAV` y `BISLPM-66033OZSAV`); ambos ELF comparten `savedata%02d.bin`/`save00`. Con card vacía JP muestra `Load Game` atenuado; `mcformat.py check work\memcard-oz.ps2`: 1 dir, 0 files (no se probó guardado JP en card todavía) |

Evidencia de guardado: búsqueda de strings en `work/oz-jp.elf` (JP:
`/BISLPM-66033OZSAV`, `BISLPM-66033OZSAV`) y `work/sword-undub.elf` (PAL:
`/BESLES-53768OZSAV`, `BESLES-53768OZSAV`); capturas/JSON citadas arriba y en
`10-validacion.md`.

## Release y validación MD5 del ISO (Fase 6, 2026-12-25)

`scripts/check-iso-md5.py` valida el MD5 en streaming del ISO del usuario contra los
tres discos soportados (y los publica con `--list`/`--json`):

| Disco | MD5 |
|---|---|
| PAL `Sword of Etheria (Europe)` | `b9c5115b77b7f05fbf14a67df8d3f99d` |
| JP `Oz (Japan)` | `fdb3934e53d775eaacfcd7e0bff3629c` |
| PAL UNDUB v1.0 | `8bc55963222fcddc01734ba00ce9fee1` |

`scripts/prepare-game.ps1` y `scripts/prepare-game.sh` lo ejecutan **antes** de
clonar/pinear/compilar y abortan con el digest y la lista de discos si no coincide;
`tests/python/test_iso_md5.py` (6 tests) cubre tabla, `--list`, fallo de hash/archivo
y que ambos preparadores lo llamen antes del build. `release.yml` añade el job
`verify` (ejecuta `check-iso-md5.py --list` y `test_iso_md5.py`) del que depende
`publish`, y las notas del release publican la tabla MD5. `python scripts/check-iso-md5.py
--list` reproduce la tabla.

## Upscale opt-in de FMV y HUD 2D en ejecución (2026-12-27)

Change `graphics-upscale-fmv-hud`. El runtime añade un modo **opt-in** para resamplear con
un filtro de mayor orden las texturas de la capa 2D (FMV `.PSS`, subtítulos, HUD, diálogos
y menús) a la resolución interna, sin archivos nuevos ni assets: se reconstruye en el
shader. Apagado (default) la salida es **byte-idéntica** a la línea base; a `PS2_SCALE=1`
o con `PS2_GS=cpu` es un **no-op documentado**. No cambia `scale`, `filter`, `hud` ni
`widescreen`, ni la escena 3D (sigue con `PS2_SCALE` + filtro de presentación), y el
`.PSS` sigue siendo 512×448 (reconstruye y realza, no inventa detalle).

**Contrato del toggle**

| Superficie | Valor |
|---|---|
| `launcher.ini` | `upscale2d = 0\|1` (default `0`; alias `true`/`on`/`yes`) |
| Runtime | `PS2_UPSCALE2D=1` (`apply_environment` exporta `1` al activarlo y `0` apagado) |
| Launcher (pestaña Video) | casilla «Upscale FMV y HUD» (ES) / «Upscale FMV & HUD» (EN) + ayuda EN/ES |
| `PS2_SCALE=1` | no-op: `gpu.cpp` avisa y no fija el flag de setup |
| `PS2_GS=cpu` | no-op: no hay ruta GPU (`gpu::draw` no se llama; `raster.cpp` no cambia) |
| Combinación | independiente de resolución, filtro de presentación, 16:9 y modo de HUD |

**Clasificación por primitiva** (`PS2_TRACE_DRAWS`, 1×; `work/upscale2d/trace-*.log`:
`trace-fmv.log`, `trace-hud.log`, `trace-menu.log`, `trace-stages.log`, `trace-tutorial.log`)

| Primitivas | q | Textura / `TEX1` | Tratamiento |
|---|---|---|---|
| Malla del FMV (`#206–317`, 112 tris 64×64; `state-movie` 8860) | q=1 uniforme | CT32 512×512 (tbp 3200), nearest | upscale |
| Overlays/subtítulos del FMV (`PSMT8` 512×512/128×128, `PSMT4` 128×128) | q=1 | paleta, nearest/bilineal | upscale (CLUT expandida) |
| HUD, diálogo y menús (`PSMT8`/`PSMT4` 64–256 px, CT32 128×128) | q=1/2 | asset, nearest/bilineal | upscale |
| Copias del framebuffer de display (CT32 512×512, `TBP = DISPFB`) | q=2 | — | **excluidas** (`reads_framebuffer`) |
| Buffers offscreen de glow/blur `0x3F00`/`0x3E00` (self-feedback `3F00→3F00`, blur `q=0.1`, composición `3F00→E00`) | q=2 / 0.1 | render target escrito en el frame | **excluidas** (`samples_frame_target`) |
| Sprites de fundido `prim 6` (`q=0`/`q=1` no uniforme) | 0 | sin `TME` | **excluidos** (no texturan) |
| Escena 3D (geometría VU1) | q≈0,02 uniforme o variable | — | **no se toca** |

Las primitivas 2D con `q=0`/discretas de las trazas son sprites `prim 6` de fundido sin
`TME` (no muestrean textura): se excluyen. Los buffers de glow/blur escritos en el mismo
frame se excluyen para no re-muestrear y mantener el efecto de transparencia/glow (y su
coste: en gameplay evita un fullscreen de 16 taps adicional). En el tutorial del usuario
(`transparency/user4552`, frame 4556 a 3×) la región del ala/glow difiere ≤3 LSB entre
on y off (solo por la capa 2D de tinte a pantalla completa `2E20`), el damero corregido en
`fix-transparency-checker-pattern` no reaparece y los pases `0x3F00`/`0x3E00` quedan
exactamente en la ruta bilineal apagada.

**Implementación**

- `runtime/src/gs/gs.cpp` (`kick()`): `is_2d_layer` (q uniforme 0.9–4096), `textured`,
  `!reads_framebuffer` y `!samples_frame_target` (bases `(FBP & 0x1FF)*32` dibujadas en el
  frame) deciden el booleano que se pasa a `gpu::draw`; el squeeze 4:3, la cobertura 2D y
  `hud_pillarbox` no cambian.
- `runtime/src/gs/gpu/gpu.cpp`: `PS2_UPSCALE2D` se lee junto a `PS2_SCALE` en `init()` (con
  `PS2_SCALE=1` registra que es no-op); bit 17 de `Setup.flags` (`kFlagUpscale2D`) en
  `make_setup`; `g_setup_cache` invalida por el flag (`cache.upscale`). La clave de batch
  (`cache.key`) **no** incluye el flag: texturados y no texturados 2D alternan en el frame y
  meterlo en la clave de batch multiplicaba `raster` 1→6, añadía snapshots y cambiaba
  píxeles de borde; el setup ya es por primitiva (`b.setups`).
- `runtime/src/gs/gpu/gs.wgsl`: `F_UPSCALE2D` (`1u << 17`) → `sample_upscale()`: Catmull-Rom
  bicúbico 4×4 sobre centros de texel (`u - 0.5`, la alineación del muestreo bilineal);
  cada tap usa `fetch()` (wrap/clamp, `convert()` expande CLUT PSMT4/PSMT8 y aplica
  TEXA/alfa) y el resultado se clampa al min/max de los cuatro texeles más cercanos
  (anti-ringing). Solo se usa con `SCALE > 1`.
- `launcher/`: `Config.upscale2d`, `config.cpp` (load/save + alias), `platform.cpp`
  (`PS2_UPSCALE2D=1|0`), checkbox en Video y claves `UpscaleFmvHud`/`UpscaleFmvHudHint`
  EN/ES (`i18n_test` 126 claves; `config_test` 39 PASS; `ctest` 3/3).
- `patches/ps2-native-recomp-sword.patch` regenerado (28 archivos; añade
  `runtime/src/gs/gpu/gpu.hpp`), `git apply --check` OK sobre `2635083`. Tests del runtime
  8/8 (`ps2spu2test`, `ps2disctest`, `ps2vuregtest`, `ps2savetest`, `ps2thbasetest`,
  `ps2sifcmdtest`, `ps2iopboundstest`, `ps2discinputtest`) en build CPU-only.
- `scripts/upscale-metrics.py`: energía de bordes (magnitud de gradiente), energía
  laplaciana, bloqueo MPEG en la grilla de juego (diferencia en bordes de bloque 8×8 /
  interior, downsample de `scale×scale`), SSIM/RMSE (`video-metrics.py`) y grietas
  diagonales del FMV (`--seams`: píxeles 0 en `(x+y) mod (64·scale) = 64·scale-3`, sin las
  bandas de pillarbox).

**Línea base (opción apagada, build previo; capturas en `work/upscale2d/baseline/`)**

Matrix 1×/2×/3× (`--frames-dir`, `--frame-every 0`, `--frame-at`; dialog con el savestate
F9 `report.state` a 9500 y pulsos `9520/9660/9800/9940:cross:5`; hud con
`PS2_EE_LIVE=1 PS2_VU_LIVE=1`; todos PASS):

| Escena | 1× fps | 2× fps | 3× fps | captura 3× sha256 (16) |
|---|---:|---:|---:|---|
| FMV 4:3 (`state-movie` 8860) | 29,80 | 27,03 | 17,31 | `19a72b4dc294eb68` |
| FMV `--widescreen --hud-wide` | 29,76 | 27,27 | 18,04 | `19a72b4dc294eb68` |
| Diálogo 2 retratos (`state-modes`→10000) | 14,01 | 13,08 | 7,09 | `1e4f08a13609281f` |
| Menú principal (`state-menu` 4920) | 20,02 | 17,47 | 14,39 | `3dbe071ea1c45d13` |
| Selección de etapa (`state-stages` 7340) | 25,96 | 22,51 | 18,91 | `4aa8c6004e01833d` |
| HUD de gameplay (`state-aventura` 6905, 6 frames) | — | — | — | `e2ed0cd4e44ee65e` |

El HUD de arena 6905 carga en 6900 y solo corre 6 frames (fps de arranque, no
significativo); para el coste de gameplay con HUD se usa `state-chapter1` 13000→13080.
`work/upscale2d/state-dialog9939.state` (guardado desde `report.state` con los pulsos
9520/9660/9800 y reanudado con 9940) reproduce el frame 10000 idéntico byte a byte
(`781b1aca1cb737ca` a 1×, `1e4f08a13609281f` a 3×) y acelera la matrix del diálogo.

Comandos reproducibles (loop de escalas/preconfigs en `work/upscale2d/run-matrix.ps1`):

```powershell
# FMV 4:3 (añadir --widescreen / [--widescreen --hud-wide] para 16:9 seguro / ancho)
tools\python\python.exe scripts\run-scenario.py --game sword --memcard work\memcard-100.ps2 `
  --load-state work\state-movie.state --frames 8862 --frame-at 8860 `
  --frames-dir work\upscale2d\matrix\on\fmv-43-s3 --frame-every 0 `
  --env PS2_SCALE=3 --env PS2_UPSCALE2D=1 `
  --log work\upscale2d\matrix\on\fmv-43-s3.log --out work\upscale2d\matrix\on\fmv-43-s3.json
# HUD de gameplay (arena 6905): --load-state work\state-aventura.state --frames 6906 --frame-at 6905
#   --env PS2_EE_LIVE=1 --env PS2_VU_LIVE=1
# diálogo rápido: --load-state work\upscale2d\state-dialog9939.state --frames 10000 --frame-at 10000
#   --press 9940:cross:5 --env PS2_EE_LIVE=1 (+ --memcard report.state.ps2)
# menú 4920 / etapas 7340 / gameplay 3D ch1 13080 (PS2_EE_LIVE=1 PS2_VU_LIVE=1)
tools\python\python.exe scripts\upscale-metrics.py work\upscale2d\matrix\on\fmv-43-s3\frame_08860.ppm `
  --compare work\upscale2d\matrix\off\fmv-43-s3\frame_08860.ppm --scale 3 --seams `
  --json work\upscale2d\metrics-fmv-s3.json
```

**Variantes del filtro medidas** (FMV 4:3 3×, `work/upscale2d/variant-table.json`; 16
taps salvo las de realce, 5 taps; «subtítulo» = recorte 800×140 de los subtítulos en la
captura 1536×1341; SSIM/RMSE contra la línea base):

| Variante | borde | Laplaciano | bloqueo | SSIM / RMSE | subtítulo borde / lap | subtítulo SSIM / RMSE | fps 2× / 3× |
|---|---:|---:|---:|---:|---:|---:|---:|
| línea base (nearest/bilineal) | 2,171 | 3,021 | 1,352 | 1 / 0 | 16,39 / 13,48 | 1 / 0 | 27,03 / 17,31 |
| Catmull-Rom 4×4 | 2,308 | 2,072 | 1,220 | 0,99993 / 0,80 | 19,06 / 16,24 | 0,99350 / 5,91 | 13,14 / 7,49 |
| **Catmull-Rom + clamp anti-ring** | 2,272 | 2,047 | 1,224 | 0,99992 / 0,82 | 18,67 / 16,05 | 0,99441 / 5,48 | 12,42 / 6,99 |
| Lanczos2 4×4 | 2,274 | 2,046 | 1,225 | 0,99992 / 0,83 | 18,65 / 15,72 | 0,99450 / 5,44 | 11,43 / 7,06 |
| bilinear + realce nearest (k=0,5) | 2,246 | 3,248 | 1,242 | 0,99996 / 0,62 | 18,43 / 27,69 | 0,98605 / 8,57 | 19,13 / 12,80 |
| bilinear + realce medio (k=0,5) | 2,303 | 2,846 | 1,233 | 0,99994 / 0,73 | 19,13 / 22,05 | 0,99065 / 7,02 | 12,24 / — |
| bilinear + realce nearest (k=0,3) | 2,167 | 2,550 | 1,220 | 0,99996 / 0,59 | 17,49 / 21,06 | 0,99487 / 5,14 | 11,86 / — |
| Catmull-Rom + `tap32` | igual píxel a píxel a Catmull | | | | | | — / 5,51 (sin mejora) |

Elegido **Catmull-Rom 4×4 + clamp anti-ringing**: energía de bordes en el frame FMV
2,171→2,272 (+4,6% a 3×; 3,051→3,202, +4,9% a 2×), subtítulos 16,39→18,67 (+14%) y
Laplaciano 13,48→16,05 (+16%), SSIM 0,99992 / RMSE 0,82, bloqueo MPEG 1,352→1,224
(−9,5%). Lanczos2 empata en nitidez (2,274; 18,65/15,72) con el mismo coste de 16 taps:
se elige Catmull-Rom por su Laplaciano de subtítulos ligeramente mayor y por usar el
mismo polinomio que `blit.wgsl`. Las variantes bilineal+realce son más baratas (1,4× vs
2,2× el tiempo; 5 taps) pero a 5× de zoom muestran bordes duros/en escalera en el texto
(artefacto visible) y un Laplaciano de subtítulos más del doble que la línea base
(27,69 vs 13,48): se descartan. El camino rápido `tap32` para los 16 taps da imagen
idéntica sin mejora de fps en D3D12/UHD 620: se descarta. Sin clamp el borde sube algo
(2,308) con el resto igual, pero el clamp elimina el sobrepulso junto a bordes de alto
contraste.

**Paleta (CLUT) y coste**: las texturas PSMT4/PSMT8 (subtítulos, HUD, paneles de diálogo,
textos de etapa) se expanden por CLUT en cada tap con `convert()` (colores y alfa
idénticos: el texto se mantiene blanco/negro sin cambios de paleta; SSIM 0,9944/RMSE 5,48
en el recorte de subtítulos). `PS2_GPU_BENCH` al frame 9999 a 3× (diálogo, dominado por
paletas): `everything` 209,5 → 255,3 ms (+45,8 ms, +22 %; `raster` 180,4→251,2 ms),
comparable en valor absoluto al FMV CT32 3× (53,3 → 95,4 ms, +42,1 ms, +79 %): la
búsqueda de CLUT añade ~10 % al coste por tap; el grueso es el número de taps (16 por
píxel 2D).

**Verificación A/B** (`work/upscale2d/matrix/{off,on}`, 108 corridas PASS; resumen
`work/upscale2d/matrix-summary.json`):

- **Off byte-idéntico**: las 18 capturas 4:3 off (6 escenas × 1×/2×/3×) coinciden con la
  línea base del build previo (hashes de la tabla de arriba), y las referencias previas
  4:3/16:9/`--hud-wide` de gameplay coinciden (`play-43-s1` = `feedback-batch/after/ch1-43`
  = `horplus/play-43` `1487d11087ad`; `play-169-s1` = `hudfix/after/ch1-169-gpu`
  `5abd6d6bcc08`; `play-wide-s1` = `hudfix/after/ch1-wide-gpu` `1487d11087ad`); FMV 4×/6×
  off = `fix4-movie-s4/s6` (`fec587a356e8`, `40bf3de7a03b`).
- **1× on = off**: 18/18 escenas/modos idénticos byte a byte; CPU `PS2_GS=cpu` a 3×
  on = off (`967F29E024BE`, 512×447).
- **On vs off a 2×/3×** (4:3 s3; edge es energía de bordes):

| Escena (4:3, 3×) | SSIM | RMSE | edge off→on | bloqueo off→on |
|---|---:|---:|---:|---:|
| FMV 4:3 | 0,99992 | 0,82 | 2,171→2,272 (+4,6 %) | 1,352→1,224 |
| Diálogo 2 retratos | 0,99947 | 1,27 | 4,150→4,382 (+5,6 %) | 0,984→0,984 |
| Gameplay 3D+HUD | 0,99927 | 0,98 | 4,269→4,260 | 1,007→1,007 |
| HUD de gameplay (6905) | 0,99970 | 0,72 | 5,493→5,459 | 1,001→1,000 |
| Menú principal | 0,99975 | 1,03 | 2,971→2,681 | 1,005→1,002 |
| Selección de etapa | 0,99917 | 1,30 | 6,372→6,182 | 0,962→0,962 |

  FMV 16:9 seguro y `--hud-wide` a 3×: edge 1,977→2,091 (+5,8 %) y 2,171→2,272; bloqueo
  2,054→2,027 y 1,352→1,224. En recortes: HUD de ch1 (600×140 a 3×) edge 11,89→12,25
  (+3,1 %); diálogo ROI edge 2,86→2,97 (+3,9 %); subtítulos edge 16,39→18,67 (+14 %) y
  Laplaciano 13,48→16,05. En las escenas dominadas por texturas *nearest* (fondo/logo del
  menú, miniaturas de etapa, vídeo FMV sin subtítulos) el filtro sustituye los escalones
  3×3 por interpolación suave: la energía de gradiente por píxel baja levemente y el
  bloqueo no aumenta, con bordes de texto/UI más limpios a zoom (el texto bilineal de
  subtítulos/diálogo/HUD sí sube); el frame FMV completo (con subtítulos) sube en todos
  los encuadres y escalas ≥ 2×. Por eso el escenario de la spec delta se ajustó a la
  medida: la nitidez sube en las texturas bilineales y el bloqueo baja en las nearest
  (sin halos ni grietas).
- **Sin grietas nuevas en el FMV** (`--seams`): `diag_zero` = 0 en 43/`--hud-wide` a
  1×/2×/3×/4×/6× y en 16:9 seguro (excluidas las bandas negras), on y off; en on a 3×
  hay 1 píxel exactamente 0 y a 6× 45, todos rodeados de píxeles oscuros (contenido del
  vídeo/clamp), ninguno sobre fondo brillante. Los píxeles 0 de la grieta histórica
  (85 a 3×, 382 a 6× antes de `fix-fmv-stretched-lines`) siguen en 0.
- **Encuadre y capas**: el squeeze 4:3, la cobertura 2D, `hud_pillarbox` y
  `reads_framebuffer` no cambian; las capturas on conservan la geometría (los diffs son
  solo de muestreo de texturas). Ghost del HUD 16:9 (`scripts/hud-ghost-metrics.py`, s3):
  off 0,0742 / on 0,0992 (<0,20 = sin fantasma). Escena de transparencia (tutorial 4556,
  3×): glow/ala ≤3 LSB, sin damero, pases 0x3F00/0x3E00 = bilineal de la línea base.
- **fps A/B emparejados** (misma sesión, headless con `--frames-dir`; `run-fps.ps1`;
  `work/upscale2d/fps/`; la máquina es compartida, los valores absolutos varían entre
  sesiones, las parejas off→on son la referencia):

| Escena | Escala | off → on fps | GPU bench `everything` ms (off → on) |
|---|---:|---:|---:|
| FMV 4:3 | 1× | 25,86 → 26,72 | — (no-op) |
| FMV 4:3 | 2× | 15,81 → 13,16 | 25,1 → 42,2 |
| FMV 4:3 | 3× | 11,14 → 7,73 | 53,3 → 95,4 |
| FMV 4:3 | 4× | 7,91 → 5,37 | — |
| FMV 4:3 | 6× | 4,18 → 2,62 | — |
| Gameplay ch1 13080 | 2× | 9,31 → 9,19 | 100,6 → 107,5 |
| Gameplay ch1 13080 | 3× | 6,35 → 5,90 | 200,8 → 215,4 |
| Diálogo 2 retratos | 2× | 6,63 → 5,51 | — |
| Diálogo 2 retratos | 3× | 3,83 → 2,95 | 209,5 → 255,3 |
| Menú principal | 3× | 9,39 → 8,00 | — |

  El coste se concentra en el FMV a pantalla completa (16 taps sobre ~2M px a 3×; ~−17 a
  −37 % fps en esta iGPU Intel UHD 620, +68–79 % de tiempo de chip); gameplay con HUD
  queda en +7 % de chip y −1 a −7 % fps tras excluir los buffers de glow. Recomendación:
  dejar apagado por defecto; en iGPU usar 1×/2× o aceptar la bajada en FMV; 3× en GPU
  dedicada a 1080p; 4×–6× funcionan (sin grietas) pero son pesados (2,6 fps a 6× en
  FMV en esta iGPU).

Regresión con los changes 2D activos (`fix-hud-duplicated-safe-area`,
`fix-dialogue-textbox-seams`, `fix-transparency-checker-pattern`): con off todas las
capturas son byte-idénticas a la línea base; con on no cambian la geometría ni la
clasificación de squeeze/cobertura/guards (solo se añade el booleano de muestreo al
`gpu::draw`), el HUD 16:9 no duplica (ghost 0,099), el diálogo conserva sus líneas/paneles
del juego y el glow de transparencia queda fuera del upscale.

## Pendiente

- Reportar al upstream los parches 1–4 (son genéricos: ventana sin `PT_LOAD`,
  cabecera `MWo3`, prólogos) y el límite de 16 KiB de `windows.py list`.
- El `trim` de `scripts/windows.py` asume ventanas de 16 KiB; con la ventana de
  `0xA1B40` conviene revisarlo antes de dejarlo activo.
- Las 24 entradas de `Selecc. etapa` (Capítulos 1–20, con tres entradas en Capítulo 19,
  y dos `Etapa extra`) están validadas hasta la misión desde el save 100 %
  (`docs/analysis/10-validacion.md`); quedan las opciones restantes de las Galerías y
  el fin de misión; la pausa se observa en el log con
  `PS2_TRACK=00A27CF4,4`, flip 0→1/1→0 en 20052/20230 (`work\pause-state.json`;
  colisiones verificadas en Capítulo 2).
- Persistencia: `play.py`/savestates para no repetir el arranque en cada corrida.
