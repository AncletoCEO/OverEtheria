# OverEtheria

[ [English](README.md) | Español ]

Recompilación nativa para PC de **Sword of Etheria** (*The Sword of Etheria*, PS2 PAL,
`SLES_537.68`), sobre
[`ps2-native-recomp`](https://github.com/exoteric33/ps2-native-recomp). El objetivo es
un runtime nativo portable, sin emulador, que después se pueda llevar a otras consolas.

> **Este repositorio no contiene contenido del juego.** No se distribuyen ISO, BIOS,
> ELF, `.BIN`, `.PSS`, IRX, texturas, C++ generado ni C decompilado. Necesitás tu propia
> copia del juego. El C decompilado es obra derivada y queda sólo en local.

## Descargas

Última release: **[v1.0.5](https://github.com/AncletoCEO/OverEtheria/releases/latest)**

| Plataforma | Archivo |
|---|---|
| Windows (x86-64) | `OverEtheria-1.0.5-windows-x86_64.zip` |
| Linux (x86-64) | `OverEtheria-1.0.5-linux-x86_64.AppImage` |

El paquete trae el launcher, los scripts y los parches. **No incluye contenido del
juego**: al abrirlo pedís tu ISO, el launcher clona el runtime, construye el juego en tu
equipo y extrae el contenido (después el ISO ya no hace falta). Necesitás el toolchain
de [Requisitos](#requisitos).

## Estado

**El juego arranca y corre en nativo.** El menú de video, el diálogo de memory card, el
menú principal, la cutscene inicial, el Prólogo, los Capítulos 1–20 (Capítulo 19 con tres
entradas) y las dos etapas extra desde el save 100 % y el japonés `Oz` (ventana y
headless) funcionan y responden a input; música/efectos, guardado/carga real en memory
card, escala interna 1×–6×, filtros de presentación y panorámico (FOV Hor+, HUD/diálogo 2D
en área segura 4:3 o HUD a ancho completo, pillarbox de FMV/menús) están medidos, además
de un upscale opt-in en ejecución del muestreo 2D de FMV y HUD (Catmull-Rom, apagado por
defecto). Todavía no es jugable de punta a punta: faltan el cierre de misión, las galerías
restantes y los overlays de misión aún no preregistrados.

- **[Dashboard interactivo](https://ancletoceo.github.io/OverEtheria/)** (GitHub Pages).
- **[Reporte técnico](docs/STATUS.md)**: por plataforma, subsistema y módulo.

![Subsistemas del runtime](docs/status/port_status.svg)

![Cobertura de decomp por módulo](docs/status/modules_status.svg)

| Área | Estado |
|---|---|
| Verificación del ISO y extracción del disco | ✅ `scripts/inspect-disc.mjs` |
| Decompilación anotada (metadatos) | ✅ 25 overlays, 4.925 funciones, 98,81 % de cobertura |
| Toolchain portable (`clang 23`, Ninja, CMake, Python) | ✅ en `tools/`, sin admin |
| Recompilador + runtime (`eerecomp`/`vurecomp`) | ✅ `ps2-native-recomp` |
| Generación de C++ del juego | ✅ 377 unidades / 5.708 funciones (rebuild PAL), 291 unidades / 3 overlays (JP) |
| Overlays cargados en runtime (`MWo3`) | ✅ ventana `0x100000` + `menu`/`mission01`/`prg_player_0` (JP) + `mission12` (PAL) |
| Menú de selección de video | ✅ ~50 fps |
| Diálogo de memory card | ✅ texto del juego, opciones Yes/No |
| Menú principal | ✅ `Story Mode / Start New` |
| Cutscene inicial | ✅ escena 3D, retrato y diálogo, ~33 fps |
| Gameplay (Prólogo, Capítulos 1–20, etapas extra, Aventura de secuaces) | ✅ HUD, combate, movimiento, cámara, tick 50/60 Hz y pausa/reanudación medidos |
| Escala interna / filtros | ✅ 1×–6× (capturas 512×447→3072×2682, tabla de fps), filtros entero/bilineal/CAS, upscale opt-in de FMV/HUD 2D (`PS2_UPSCALE2D`) y 3 modos de calidad de FMV (`PS2_FMV_MODE=none\|realtime\|hd`: deblock+EASU/RCAS con desacople `2×–6×`, pack HD opt-in `ffmpeg`/QuickSync con sync SCR y fallback) |
| Presentación 16:9 | ✅ FOV Hor+, HUD/diálogo en área segura 4:3 (o HUD a ancho completo), pillarbox de FMV/menús; pillarbox 4:3 de FMV en `none`/`realtime`/`hd` (banda 512×320 medida) y tarjetas de capítulo en HUD 4:3 y `--hud-wide` |
| Audio (SPU2) | ✅ música (ADMA) y efectos; fuga del release corregida (#16); `PS2_TRACE_SPU2` + control `REVERB=0` PASS 10000 frames |
| 60 Hz (NTSC) | ✅ `SetGsCrt mode 0x2` y 60.0 fps |
| Idiomas | ✅ los 5 (EN/FR/DE/IT/ES) con acentos |
| Versión japonesa (`Oz`, `SLPM_660.33`) | ✅ 291 unidades/3 overlays; ventana + headless menú/prólogo/gameplay; diferencias PAL/JA documentadas |
| Memory card | ✅ detectada; guardado/carga real sobre la card 100% (99 page writes, ECC fine, Load Game 36:03); faltan partida nueva/tutorial + JP |
| Launcher (ISO + video + controles + lanzar) | ✅ selector ISO Linux, Video 1×–6× + filtro + modo de HUD + «Upscale FMV y HUD» + selector de 3 modos FMV (`none`/`realtime`/`hd`, generador del pack HD con `ffmpeg` en un clic) + texturas HD 2D opcionales (tarjetas de capítulo, conteo/abrir carpeta), textos con wrap + scroll en Video, validación MD5 del ISO, progreso en vivo, error exacto, tests CLI/config/i18n |
| Misión completa | ⏳ pendiente (fin de misión) |
| Port a otras consolas | ⏳ pendiente (backends del runtime) |

> El dashboard y los SVG de arriba se **generan a partir del estado declarativo**: la fuente
> editable es [`docs/status/port_status.json`](docs/status/port_status.json) y los SVG salen
> de `python scripts/generate-status.py`. Mantené la tabla resumen de arriba en sintonía.
> No editar los SVG a mano.

Medición completa y parches: [`docs/analysis/07-runtime-nativo.md`](docs/analysis/07-runtime-nativo.md).
Validación y harness de pruebas: [`docs/analysis/10-validacion.md`](docs/analysis/10-validacion.md).
Guía de panorámico (16:9) y HUD: [English](docs/widescreen.md) · [Español](docs/es/widescreen.md).
Modos de calidad de FMV y mediciones del pack HD: [`docs/analysis/12-fmv-modes.md`](docs/analysis/12-fmv-modes.md).
Pillarbox de FMV, tarjetas de capítulo y texturas HD 2D: [`docs/analysis/13-fmv-pillarbox-titlecards.md`](docs/analysis/13-fmv-pillarbox-titlecards.md).
Generador de tarjetas HD desde `INTER.BIN` y optimización de rendimiento en tarjetas: [`docs/analysis/14-titlecards-generator-and-perf.md`](docs/analysis/14-titlecards-generator-and-perf.md).

## Modos de calidad de FMV

En la pestaña **Video** del launcher (o mediante `PS2_FMV_MODE=none|realtime|hd`):

- **`none`** (por defecto): comportamiento original del runtime, sin cambios frente a `v1.0.1`.
- **`realtime`**: *deblocking* MPEG-2 ligero (`ipu.cpp`) + escalado adaptativo EASU/RCAS y *deblock* 8×8 selectivo una vez por cuadro (`blit.wgsl`). Desacopla `PS2_UPSCALE2D` de `raster()` desde `2×` (`+23,6 %` a `+50,6 %` FPS en `3×`/`6×`, `blockiness -28,0 %`).
- **`hd`** (opcional): reemplaza `MOVIE/xx/*.PSS` en vivo vía pipe de `ffmpeg` sincronizado por timestamp SCR MPEG-2 PS (con RCAS 4-tap en `blit.wgsl` y fallback automático a `realtime` si falta un vídeo).
  - El botón **Generar pack HD** del launcher ejecuta el `scripts/upscale-fmv.py` empaquetado (`--scale 2` → `1024×896` / `1024×640`, **independiente de la resolución interna 3D** `1×–6×`, reanudable, guardado en `<data_dir>/hd-movies`).
  - Usa `ffmpeg` (`--filter anime`, `--crf 16`, `--hw auto` con Intel QuickSync cuando está disponible).
  - Para otra escala (`3×`/`4×`) o un vídeo puntual (`--only TITLE.PSS`), ejecutá el script directo:

```bash
python3 scripts/upscale-fmv.py \
  --disc ~/.local/share/OverEtheria/game/disc \
  --scale 2 --filter anime --crf 16 --resume \
  --out ~/.local/share/OverEtheria/hd-movies
```

Los vídeos HD nunca se generan durante `prepare-game`, no son obligatorios y nunca se guardan dentro del repositorio.

## Texturas HD 2D (tarjetas de capítulo)

Reemplazo opcional de texturas 2D de assets (ilustraciones de tarjetas de capítulo) por
PNG HD, dejando intactas las letras animadas del título y el resto del juego. Está
desactivado por defecto y no cambia la salida 4:3 ni ninguna escena sin PNG coincidente.

- En la pestaña **Video** del launcher, pulsá **Generar tarjetas HD** para extraer y
  escalar directamente las 29 ilustraciones de capítulo desde tu `INTER.BIN` extraído
  (reanudable, progreso en vivo + `hd-textures.log`, activa **Texturas 2D HD** al
  completar), o activá **Texturas 2D HD (tarjetas)** (`hd_textures = 0|1`,
  `PS2_HD_TEXTURES=1` + `PS2_HD_TEXTURES_DIR` en el runtime). La pestaña muestra cuántos
  `.png` encontró y tiene botones para abrir `<data_dir>/hd-textures` y `hd-textures.log`.
- Desde consola, extraé directo desde `INTER.BIN` (sin volcar capítulo por capítulo;
  sumá `--include-menus` para fondos de menú/galería) o escalá un volcado de
  `PS2_DUMP_TEXTURES_DIR`:

```bash
python3 scripts/upscale-textures.py \
  --disc ~/.local/share/OverEtheria/game/disc --resume \
  --out ~/.local/share/OverEtheria/hd-textures
```

El script prefiere `span-ncnn-vulkan` (`2x_AniSD_G6i1_SPAN_215K`, un pase 2× o dos pases
para 4×) y usa `ffmpeg` (`lanczos+accurate_rnd` + CAS suave, preservando el alfa PS2
`0x80`) como fallback, escala tarjetas `512×512` a `1234×1234` para que las 448 filas
visibles alcancen 1080p completo, guarda un `hd-textures-manifest.json` reanudable y
rechaza salidas dentro del repositorio. Los PNG HD nunca se generan en `prepare-game`, no
son obligatorios y nunca se guardan dentro del repositorio.

## Cómo se construye

### Requisitos

- Windows o Linux, Git, 7-Zip o `bsdtar`.
- Tu copia del juego: PAL (`SLES_537.68`) o japonés (`SLPM_660.33`).
  El parche *undub* PAL funciona porque usa el mismo ejecutable.
- Windows: el toolchain portable en `tools/` (ignorado): llvm-mingw UCRT, Ninja, CMake, Python.
- Linux: un compilador Clang C++20 con `<format>`, CMake ≥ 3.20, Python 3, Git y Ninja o
  GNU Make (por ejemplo `sudo apt-get install -y clang cmake python3 git ninja-build`;
  si no hay Ninja, CMake compila con Unix Makefiles).

### Pasos

```bash
# 1. verificar el disco
node scripts/inspect-disc.mjs "Sword of Etheria.iso" --md5
python scripts/check-iso-md5.py "Sword of Etheria.iso"

# 2. clonar la herramienta y aplicar los parches propios
git clone https://github.com/exoteric33/ps2-native-recomp tools/ps2-native-recomp
git -C tools/ps2-native-recomp apply ../../patches/ps2-native-recomp-sword.patch

# 3. compilar herramienta y runtime
cd tools/ps2-native-recomp
bash scripts/setup.sh --native-only

# 4. construir el juego desde el ISO
bash scripts/port.sh sword isos/sword.iso --native-only

# 5. jugar
build/native-sword/ps2run games/sword/disc/SLES_537.68 \
  --disc games/sword/disc.iso --window
```

O con el launcher, que hace los pasos 2–4 y lanza el juego con el ISO, la memory card y
los ajustes de video/controles:

```bash
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/launcher
build/launcher/bin/overetheria-launcher
```

En Windows, `powershell -File scripts/prepare-game.ps1 -Iso "D:\Sword of Etheria.iso"`
hace lo mismo que los pasos 2–4 desde la línea de comandos.

`games/sword/` (ELF, `disc.iso`, overlays, entradas) y `build/` son locales e ignorados.

## Cómo está armado

```
decomp/     mapa de módulos, símbolos, ABI y reportes (el C decompilado es local)
launcher/   launcher de escritorio (ISO, video, controles, memory card, CI)
recomp/     baseline de PS2Recomp (histórico) y mapas de funciones
docs/       análisis, formatos, roadmap y runtime nativo
scripts/    inspección del disco, preparación, entradas de overlays, captura
patches/    parches propios sobre ps2-native-recomp
aspec/      artefactos de cambios spec-driven
site/       dashboard de GitHub Pages (datos de estado desde docs/status/)
tests/      pruebas Python de los scripts (fixtures sintéticos)
work/       artefactos locales (ignorado)
tools/      herramientas externas (ignorado)
```

## Roadmap

El [reporte técnico](docs/STATUS.md) mantiene el estado medido y las brechas conocidas.
Trabajo pendiente: cierre de misión, galerías restantes, overlays de misión aún no
registrados y los backends portables de render/audio.

El desarrollo y las releases ocurren en `main`.

## Legal

- Nuestro código es **MIT** (ver [`LICENSE`](LICENSE)). `ps2-native-recomp` es **MIT**;
  sus componentes de terceros conservan su licencia.
- El repositorio no distribuye contenido del juego. Necesitás el juego y su BIOS.
- La decompilación anotada (símbolos, direcciones, reportes) es metadato; el C
  decompilado y el C++ generado son obra derivada y **no se publican**.
- No abras issues con links a ISO/BIOS, hashes de assets ni archivos con copyright.

## Créditos

- [`exoteric33/ps2-native-recomp`](https://github.com/exoteric33/ps2-native-recomp)
  (recompilador y runtime).
- La decompilación anotada previa de este repo (símbolos, ABI de overlays, mapa de
  módulos) como insumo de diagnóstico.
- Ghidra y
  [ghidra-emotionengine-reloaded](https://github.com/chaoticgd/ghidra-emotionengine-reloaded)
  (soporte R5900).
- [REA](https://github.com/morluto/rea) como referencia de tooling.
- PCSX2 como referencia de comparación (no se copia código).
- llvm-mingw, Ninja, CMake y Python (toolchain portable).

## Historial

El intento previo con PS2Recomp está documentado en
[`docs/analysis/03-intento-anterior.md`](docs/analysis/03-intento-anterior.md) y
[`recomp/baseline.md`](recomp/baseline.md). Se abandonó tras un mes sin imagen: PS2Recomp
no soporta los overlays que son el 29 % del código.

