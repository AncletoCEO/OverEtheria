# Tasks: Launcher y primera experiencia de uso

## Fase 0 — Verificaciones previas

- [x] 60 Hz: elegir NTSC en el menú de video produce `SetGsCrt mode 0x2` y 60.0 fps.
- [x] Idiomas: English, Français, Deutsch, Italiano y Español se seleccionan y
      renderizan (incluye acentos: `APPUYEZ`, `DRÜCKEN`, `PULSA BOTÓN`).
- [x] Memory card: con `--memcard` el juego deja de mostrar el warning y ofrece
      `Load Game`; el guardado real ocurre después del tutorial (largo), así que se
      asume funcionando para esta versión.

**Gate**: los cinco idiomas y los dos formatos de video quedan documentados con
evidencia. ✅

## Fase 1 — Launcher

- [x] Esqueleto C++20 + SDL2 + ImGui, con CMake que reutiliza el SDL2 del runtime y
      descarga ImGui.
- [x] Validación del ISO por ISO 9660 + `SYSTEM.CNF` (`SLES_537.68`).
- [x] Configuración persistente (`data/launcher.ini`) con ruta del ISO, del runtime,
      de la tarjeta, escala, pantalla completa, 16:9 y PAL/NTSC.
- [x] Edición de controles: tabla de 26 acciones, captura de tecla/mouse y escritura
      de `keys.ini`.
- [x] Memory card: ruta configurable, abrir carpeta, restablecer.
- [x] Preparación del juego desde el launcher con registro en vivo.
- [x] Lanzar/Detener `ps2run` con los argumentos y el entorno correctos.
- [x] Modo consola (`-DOE_CONSOLE=ON`) y CLI (`--version`, `--data-dir`,
      `--check-iso`, `--prepare`, `--play`) para probar sin ventana.
- [x] Enlace estático del runtime C++ en Windows (el binario no depende de
      `tools/llvm-mingw/bin`).

**Gate**: `--prepare` construye el juego desde el ISO y `--play` lo lanza. ✅

## Fase 2 — CI y guardas

- [x] Workflow `launcher.yml`: build en Ubuntu y Windows, pruebas de humo en consola.
- [x] Job que falla si se versiona ISO/ELF/`.bin`/`.pss`/generado/decompilado.
- [x] Validación de sintaxis de `prepare-game.sh` y del parser de PowerShell.

**Gate**: CI verde en la rama de desarrollo.

## Fase 3 — Contenido extraído y versiones

- [x] Extractor `scripts/extract-disc.py` (ISO 9660, una o dos capas) con marcador
      `.extracted` y reanudable.
- [x] Modo carpeta en el runtime (`runtime/src/disc.cpp`): sectores virtuales por
      archivo y relleno de ceros al final.
- [x] La preparación extrae el contenido y el launcher juega desde la carpeta.
- [x] Detección de `SLES_537.68` (PAL y undub) y `SLPM_660.33` (Japón) con game id
      `sword`/`oz`.
- [x] Ventana `0x100000` para el ELF japonés reutilizando un `PT_LOAD` vacío.
- [x] Registro del overlay del menú japonés (mismo método que PAL: extraer `menu.bin`
      de `OL.BIN`, sembrar el rango de texto). Hecho con `register-overlay.py work/oz-ol.bin
      menu.bin tools/ps2-native-recomp/games/oz/overlays` (`00100000_E0A97327.bin`) y
      ampliado con `mission01.bin` (`00154000_CD9FC54C.bin`) y `prg_player_0.bin`
      (`00100000_27F9F503.bin`); `entries.txt` 147.503 entradas, `eerecomp` 291
      unidades/3 overlays; boot headless (`work\oz-headless-flow.json`) y gameplay
      headless (`work\oz-headless-play.json`, 10400→10800) **PASS** sin `ee-live`.
- [ ] Probar el guardado real después del tutorial (gate manual). Hecho guardado real
      desde el save 100 % en Modo Bonific.→Guardar y recarga (`3e96fc1`, `d9f14b1`);
      falta partida nueva/tutorial y guardado JP en card.

**Gate**: jugar sin el ISO con la versión PAL. ✅

## Fase 4 — Pendiente para la próxima versión

- [x] Progreso de la preparación línea a línea (hoy se lee el registro). Implementado
      en `launcher-polish` Fase 3: `read_progress()` por frame, barra/texto y
      `tail(..., 200)`; `--last-progress work\sample-prep.log` → `100 ready to play`
      (exit 0); `prepare-game.ps1`/`.sh` emiten `[progress]` en vivo; ver
      `10-validacion.md` §Paquete del launcher / Fase 3.
- [x] File browser propio para Linux sin `zenity`. Implementado en `58834ce`: modal
      ImGui `picker_list` (directorios + `*.iso`); Windows conserva `GetOpenFileNameW`;
      `platform.cpp::pick_file()` ya no usa `zenity`; compilado en Windows y WSL.
- [x] Empaquetado portable (`data/` junto al ejecutable) y notas de release. Hecho con
      `scripts/package-windows.ps1`/`package-linux.sh` (zip/AppImage), `data/` portable
      junto al exe y notas de release; smoke en carpeta limpia y AppImage verificados
      (`10-validacion.md` §Paquete del launcher).

## Cierre (2026-11-03)

- Cerrado con el launcher, la extraccion del contenido y las tres versiones reconocidas.
- El registro del overlay del menu japones quedo automatizado (scripts/register-overlay.py) y verificado con el attract de Oz.
- Los items abiertos pasaron a changes nuevos: gameplay-validation (menu/misiones JP, guardado post-tutorial, gameplay) y launcher-polish (progreso linea a linea, file browser Linux, empaquetado).
