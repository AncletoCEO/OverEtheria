# Tasks: Pulido del launcher y distribución

> Para verificar paquetes y CLI se reutiliza el harness de `runtime-validation`
> (`--version`, `--print-paths`, `--last-progress`, smoke sin contenido del juego) y los
> jobs existentes de `launcher.yml`/`release.yml`.

## Fase 1 — CI de release

- [x] Workflow `release.yml` en tags `v*` y `workflow_dispatch`.
- [x] Windows: launcher + SDL2.dll + `scripts/` + `patches/` en un `.zip`.
- [x] Linux: launcher + `scripts/` + `patches/` en un AppImage (linuxdeploy).
- [x] Publicar los artefactos en el Release de GitHub (v0.1.1; última v0.1.10).

**Gate**: el workflow produce los dos paquetes desde un tag. ✅ (v0.1.10)

## Fase 2 — Paquete utilizable

- [x] Verificar el `.zip` en una carpeta limpia de Windows: paquete
      `OverEtheria-0.1.11-test-windows-x86_64.zip` extraído en `work/clean-package`
      (entries docs, LAUNCHER.md, LICENSE, exe, patches, README.md, scripts, SDL2.dll;
      0 archivos de juego); `--version`, `--data-dir`, `--print-paths` y `--check-iso
      "Sword of Etheria.iso"` → `ok Sword of Etheria (PAL) recognized.`; fixed bug: en el
      build GUI `AttachConsole` pisaba stdout/stderr redirigidos (ahora respeta
      FILE_TYPE_DISK/PIPE y los CLI imprimen en scripts/CI). Ver `10-validacion.md`.
- [x] Corregir `kVersion` del launcher: ahora viene de `OE_VERSION` en CMake (default
      `0.1.10`) y `release.yml` lo fija desde el tag (`dev` fuera de tags), conservando
      dígitos por defecto para el smoke de `launcher.yml`; verificado con
      `-DOE_VERSION=0.1.11-test` → `OverEtheria launcher 0.1.11-test`.
- [x] Verificar el AppImage en Linux limpio (WSL Ubuntu 24.04): corregido SDL2 de
      Windows en `CMAKE_PREFIX_PATH` (ahora `if(WIN32)`); build con FetchContent SDL2
      2.32.10 y `package-linux.sh` → `OverEtheria-0.1.11-test-linux-x86_64.AppImage`
      (2.247.160 B, 0 contenido del juego); `--version` → `0.1.11-test`, `--print-paths`
      y `--check-iso` PAL OK; en AppDir de solo lectura `--data-dir` cae en
      `~/.local/share/OverEtheria` (ver `10-validacion.md`).
- [x] Incluir README y notas de release con requisitos (ISO + toolchain) en el paquete y
      verificar que `scripts/prepare-game.*` escriben `[progress]` en vivo. El zip
      incluye `README.md`/`LAUNCHER.md`/`LICENSE`; `release.yml` publica requisitos
      (PAL `SLES_537.68`/undub/JP `SLPM_660.33` + toolchain). Con clon falso +
      `port.sh` que emite `== [N/6]` con pausas, `prepare-game.ps1` emitió `[progress]
      2→100` (pasos 1–6/6) entre 0,56–2,63 s y `prepare-game.sh` en WSL entre
      0,07–1,66 s, ambos exit 0; ver `10-validacion.md`.
- [x] Verificar el flujo completo de una instalación limpia: validar ISO → preparar →
      lanzar (con el smoke de `runtime-validation` cuando exista el harness). Hecho
      (2026-12-25) desde `work\clean-install` (zip `0.1.11-test` extraído, 0 archivos de
      juego) con el clon pineado local (`--game`) y toolchain de `tools\`: `--check-iso`
      → `ok Sword of Etheria (PAL) reconocido.`; `--prepare` → `[progress]` 2→**100 ready
      to play**, 377 unidades y 87 archivos/4,5 GB en `data\game\disc`; `--play` →
      `juego iniciado` con arranque en `data\game.log` (`SetGsCrt mode 0x3`, IRX/OL.BIN);
      smoke `work\clean-install-smoke.json` **PASS** 1200 frames (8,29 s, 144,75 fps).
      Nota: no se repitió la descarga inicial de GitHub; la prueba visual de la GUI
      queda aparte.

**Gate**: un usuario con el paquete y el toolchain prepara el juego desde la UI en una
máquina limpia; los smoke tests de CLI pasan.

## Fase 3 — UI

- [x] Progreso de la preparación línea a línea. La UI lee el log por frame con
      `read_progress()` (último `[progress] %`), muestra barra + texto y el panel
      `tail(..., 200)`; `--last-progress work\sample-prep.log` →
      `100 ready to play` (exit 0). Ver `10-validacion.md`.
- [x] Errores con la línea exacta del registro. `last_error_line()` en
      `launcher/src/main.cpp` busca la última línea con indicador de error (o la última
      no vacía, trunc 240) y la agrega a `PrepareFailedFmt` al fallar la preparación;
      launcher recompilado (`work\launcher-build`, llama a `overetheria-launcher.exe`) e
      `i18n_test` `105 keys` OK. Falta la prueba visual de fallo en GUI.
- [x] Selector de archivos propio en Linux (sin `zenity`): modal ImGui en
      `launcher/src/main.cpp` (`picker_list`: directorio actual, `..`, subdirectorios y
      `*.iso`, Cancel); Windows conserva `GetOpenFileNameW`; eliminado el `zenity` de
      `platform.cpp`. Compilado en Windows y Linux/WSL (launcher `0.1.11-test`,
      `i18n_test 105 keys`); falta prueba visual manual del modal. Ver
      `10-validacion.md`.
- [x] Añadir strings nuevos al catálogo i18n (ES/EN) conforme los agregan los otros
      changes (p. ej. pestaña Video de `graphics-upscale-widescreen`) y mantener el test de
      completitud (`ctest` en `launcher.yml`). Avance: 5 claves nuevas del filtro de
      presentación (`PresentationFilter`, `FilterInteger`, `FilterBilinear`, `FilterCas`,
      `FilterHint`) en EN/ES; `i18n_test` → `i18n catalog ok (110 keys)`, `config_test`
      26 PASS y `ctest` 2/2 (2026-12-25, con `tools\llvm-mingw\bin` en `PATH`). Las
      claves de modo de HUD se agregan cuando `graphics-upscale-widescreen` implemente
      Fase 3.
- [x] Pruebas de UI/CLI sin interacción: persistencia de `launcher.ini`, `--check-iso`,
      `--print-paths`, `--last-progress <log>`. `config_test` (`load_config_file`/
      `save_config_file`, roundtrip de rutas/bindings/INI manual y fallos) → 26 PASS;
      `ctest` 2/2 en Windows (PATH con `tools\llvm-mingw\bin`) y WSL Linux. Bug corregido
      en `split()`: conservaba mal las teclas con espacio (`Left Shift`, `Keypad Enter`).
      `.github/workflows/launcher.yml` suma smoke tests de `launcher.ini`+`--print-paths`,
      `--last-progress` (válido/inválido) y `--check-iso` ausente; verificados localmente
      en Windows (`0.1.11-test`) y Linux/WSL (`LINUX_SMOKE_OK`). Falta verlos en GitHub
      (requiere push).

**Gate**: la UI muestra progreso y errores legibles, el selector funciona sin `zenity` y
el catálogo i18n está completo en ambos idiomas.

## Fase 4 — Cierre

- [x] Actualizar `launcher/README.md`, `README.md`/`README.es.md` y
      `docs/STATUS.md`/`docs/es/STATUS.md` (versión, plataformas, limitaciones).
      Actualizados `launcher/README.md` (versiones, CLI, estado real, filtro/1x–6x),
      `README.md`/`README.es.md` (resumen, tabla de estado, 377/291 unidades) y
      `docs/STATUS.md`/`docs/es/STATUS.md` + `port_status.json`/SVG (`e17f1f7` y este
      commit), con pendientes explícitos (instalación limpia, pruebas visuales, JP).
- [ ] Sincronizar el spec `launcher`/`launcher-ux` y archivar el change.
- [x] Revisar `git status` sin contenido del juego ni binarios de build. Revisado
      (2026-12-25): `git check-ignore` confirma `Sword of Etheria.iso`, `work/` y
      `tools/` ignorados, y `git status --short` queda limpio tras los cierres
      (commits de gameplay-validation y archivo de runtime-validation).

**Gate**: documentación subida, estado regenerado con `--check` verde y change archivado.
