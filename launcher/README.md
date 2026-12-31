# OverEtheria launcher

Interfaz de escritorio para preparar y jugar **Sword of Etheria** recompilado con
`ps2-native-recomp`. Es código propio (MIT): no contiene ni descarga contenido del
juego. Pide tu ISO en el primer arranque y construye el juego **en tu equipo**.

## Qué hace

- **Primer arranque**: elegís tu ISO (PAL, `SLES_537.68`); el launcher comprueba el
  volumen ISO 9660 y `SYSTEM.CNF` antes de aceptarlo y `scripts/check-iso-md5.py`
  valida su MD5 antes de construir. Después construye el juego con
  `scripts/prepare-game.ps1` (parche del runtime + `setup.sh` + `port.sh`).
- **Video**: resolución interna 1×–6×, filtro de presentación (entero, bilineal o
  CAS), upscale de FMV y HUD 2D (opción «Upscale FMV y HUD», `upscale2d = 0|1`,
  `PS2_UPSCALE2D=1`, apagado por defecto), **modos de calidad de FMV**
  (`fmv_mode = none|realtime|hd`, `PS2_FMV_MODE`), pantalla completa, 16:9 (Hor+ con HUD 2D en
  área segura 4:3 o modo de HUD extendido) y formato PAL (50 Hz) o NTSC (60 Hz).
  - En modo **Pack HD (`hd`)**: botón **Generar pack HD** / **Cancelar** con detección de
    `ffmpeg`, progreso en vivo (`hd-pack.log`) y botón **Abrir carpeta HD** (crea `hd-movies`
    si no existe).
  - El botón del launcher genera siempre a **`--scale 2`** (`1024×896` / `1024×640`),
    **independiente** de la resolución interna 3D (`1×–6×`); para `3×`/`4×` usá
    `scripts/upscale-fmv.py --scale 3|4`.
  - **Texturas 2D HD (tarjetas)**: opción `hd_textures = 0|1` (apagada por defecto;
    `PS2_HD_TEXTURES=1` + `PS2_HD_TEXTURES_DIR` al runtime). Muestra cuántos `.png`
    detecta en `hd-textures`, detecta `span-ncnn-vulkan`/`ffmpeg`, incluye el botón opt-in
    **Generar tarjetas HD** / **Cancelar** (extrae y escala las 29 ilustraciones directo
    desde `INTER.BIN` con progreso en vivo en `hd-textures.log`) y botones **Abrir carpeta
    de texturas HD** y **Abrir log de texturas HD**. El texto animado del título y el resto
    de escenas no se tocan.
  - Todos los textos de ayuda hacen *wrap* automático y la pestaña Video tiene scroll vertical.
- **Controles**: tabla de las 26 acciones; «Cambiar» captura la próxima tecla o botón
  del mouse y escribe `keys.ini` del runtime.
- **Guardado**: memory card de 8 MB; si el archivo no existe, el juego la formatea al
  guardar. Podés abrir la carpeta o restablecer la tarjeta.
- **Actualización integrada**: «Buscar actualizaciones» consulta el último release de
  GitHub; si hay una versión nueva, «Descargar y actualizar» baja el paquete de la
  plataforma y reemplaza/reinicia el launcher solo (paquete de Windows o AppImage de
  Linux; necesita `curl` o `wget` en el `PATH`).

## Contenido extraído

«Preparar juego» extrae **todo el ISO** a `data/game/disc` (87 archivos, ~4,5 GB) y el
juego lee de esa carpeta: **el ISO sólo se necesita una vez**. El runtime lo soporta
con el parche de `patches/` (`--disc` acepta una carpeta). La extracción es reanudable
y deja `.extracted` como marcador; «Jugar» la usa automáticamente y, si no existe,
cae al ISO.

## Versiones soportadas

| Disco | Serial | MD5 | Estado |
|---|---|---|---|
| PAL (`Sword of Etheria, The (Europe)`) | `SLES_537.68` | `b9c5115b77b7f05fbf14a67df8d3f99d` | completo |
| PAL *undub* v1.0 | `SLES_537.68` | `8bc55963222fcddc01734ba00ce9fee1` | completo (mismo ejecutable) |
| Japón (`Oz`) | `SLPM_660.33` | `fdb3934e53d775eaacfcd7e0bff3629c` | ventana y headless hasta menú/prólogo/gameplay (291 unidades, 3 overlays); quedan HUD/etiqueta y fin de misión |
- **Jugar/Detener**: lanza `ps2run` con el ISO, la tarjeta, la resolución y el formato
  elegidos. El juego escribe su salida en `data/game.log` y en `games/<id>/logs`; el
  botón «Registro del juego» abre el más reciente, y si el juego se cierra al empezar el
  launcher lo avisa.

## Compilar

Necesita CMake ≥ 3.20, Ninja y un compilador C++20. SDL2 se reutiliza de
`tools/ps2-native-recomp/third_party/sdl2` si está; si no, se descarga y compila.
ImGui se descarga en la configuración.

```bash
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/launcher
build/launcher/bin/overetheria-launcher
```

Variante de consola (CI y pruebas sin ventana): `-DOE_CONSOLE=ON`.

### Línea de comandos

```bash
overetheria-launcher --version
overetheria-launcher --data-dir
overetheria-launcher --print-paths
overetheria-launcher --last-progress data/prepare.log
overetheria-launcher --check-iso "/ruta/Sword of Etheria.iso"   # 0 = reconocido
overetheria-launcher --prepare "/ruta/Sword of Etheria.iso" [--game <clon>]
overetheria-launcher --play
```

## Dónde guarda

`<carpeta del exe>/data` si se puede escribir (copia portable); si no,
`%APPDATA%/OverEtheria` (Windows) o `~/.local/share/OverEtheria` (Linux).

```
data/launcher.ini     ajustes y controles
data/memcard.ps2      memory card (partidas del juego)
data/quick/           keys.ini y savestates del runtime
data/prepare.log      salida de la preparación
data/hd-movies/       pack HD opt-in (MOVIE/xx/*.mp4 + manifiesto JSON)
data/hd-textures/     texturas HD 2D opt-in (<hash16>_<W>x<H>.png + manifiesto JSON)
data/hd-textures.log  salida de la generación de tarjetas HD
data/hd-pack.log      salida de la generación del pack HD
```

## Estado

ISO + preparación + video + controles + tarjeta + lanzar funcionando. Video soporta
resolución interna 1×–6×, filtro de presentación (entero, bilineal o CAS), upscale de FMV
y HUD 2D (`upscale2d`, «Upscale FMV y HUD»), 3 modos de calidad de FMV (`fmv_mode`:
`none`/`realtime`/`hd` con generador HD `--scale 2` vía `ffmpeg`), pantalla completa,
16:9 con Hor+ y HUD `safe`/`wide`, y PAL/NTSC; el selector de ISO en Linux es
propio (ImGui, sin `zenity`). El progreso de preparación se refresca por frame y los
errores muestran la última línea útil del registro. `launcher.ini` persiste rutas,
escala, filtro, upscale, `fmv_mode`, `hd_textures`, video, `hud` y controles (`config_test`,
`i18n_test` 148 claves, `update_test`; ctest 3/3 en Windows y WSL). El guardado real y la recarga desde el save 100 % están
verificados en el runtime; faltan el guardado desde partida nueva/tutorial y el de `Oz`,
y las pruebas visuales manuales del modal/fallo. El flujo de instalación limpia
(validar ISO + MD5 → preparar → lanzar) está verificado por CLI con el paquete limpio, el
clon pineado y el toolchain, y con el smoke del harness (`docs/analysis/10-validacion.md`).
