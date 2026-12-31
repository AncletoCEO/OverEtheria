# Tasks: Integración en producción del menú in-game PC (`runtime_ui/` + `quickmenu+`)

## Fase 1 — Integración de build y CI (Linux + Windows)

- [ ] 1.1 Actualizar `scripts/prepare-game.sh` y `scripts/prepare-game.ps1` para pasar `-DPS2_EXTRA_HOST_DIR="<repo>/runtime_ui"` y `-DPS2_IMGUI_DIR="<imgui-src>"` (reutilizando caché del launcher o descarga pineada a `v1.91.8`) al compilar `ps2run`, con fallback limpio a `quickmenu+` si ImGui no está disponible.
- [ ] 1.2 Agregar prueba en `tests/python/test_pipeline_scripts.py` verificando la presencia del wiring `-DPS2_EXTRA_HOST_DIR` / `-DPS2_IMGUI_DIR` en ambos scripts y el comportamiento cuando `PS2_NO_GPU=ON`.

## Fase 2 — Pulido UX en `runtime_ui/` y `host/window.cpp`

- [ ] 2.1 Conectar la captura interactiva de teclas y botones de mouse en la pestaña *Controls* de `runtime_ui/ingame_imgui.cpp` (`g_imgui_capture_row`) para escribir en `keys.ini` y `launcher.ini` con la misma validación de teclas reservadas que `quickmenu`.
- [ ] 2.2 Implementar el callback `on_restart` (*"Aplicar y reiniciar"*) en `host/window.cpp` (guardado atómico de `launcher.ini`, flush de memory card y relanzamiento del mismo ejecutable con sus argumentos) y probarlo al cambiar `scale` (`1×–6×`) o `PAL`/`NTSC`.
- [ ] 2.3 Afinar `launcher/src/platform.cpp` + `host/window.cpp` para que `spawn_game()` pase `--config launcher.ini` sin bloquear `scale`/`look` como overrides inmutables, preservando compatibilidad con `PS2_SCALE`/`PS2_LOOK` explícitos en consola y manteniendo verde `launcher/tests/config_test.cpp`.

## Fase 3 — Validación multiplataforma, parche y documentación

- [ ] 3.1 Validar en Windows D3D12 (cuando el equipo esté disponible) compilación con llvm-mingw, apertura del menú ImGui, toggles de video/audio en vivo y `launcher.ini` bidireccional.
- [ ] 3.2 Regenerar `patches/ps2-native-recomp-sword.patch`, validar `git apply --check` sobre `2635083`, correr suites Python + C++ (launcher y runtime), actualizar `README.md` / `README.es.md` y pasar `node scripts/check-docs.mjs` + `git status --short`.
