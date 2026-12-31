# Proposal: Integración en producción del menú in-game PC (ImGui `runtime_ui/` + fallback `quickmenu+`)

## Por qué

La exploración en `aspec/changes/archive/2026-12-31-ingame-pc-menu-explore/`
(`docs/analysis/19-ingame-pc-menu-explore.md`) demostró con mediciones reales en Linux RX 6600
Vulkan, `SDL_Renderer` y headless que:

- **Prototipo A (Dear ImGui en `runtime_ui/` con `imgui_wgpu_v24.cpp`)** tiene `0,0 ms` de
  overhead cerrado/OSD, `0,31–0,34 ms` de redibujo abierto (25–30 % más rápido que `overlay`),
  soporte TTF EN/ES con acentos, navegación completa con gamepad/teclado/mouse y vive fuera de
  `tools/ps2-native-recomp/`.
- **Prototipo B (`quickmenu+` sobre `set_overlay()`)** sirve como fallback sin dependencias en
  builds sin GPU (`PS2_NO_GPU`) o cuando el usuario elige `PS2_MENU_UI=overlay`.

Queda integrar el build de producción en `scripts/prepare-game.{sh,ps1}`, validar el enlace
en Windows D3D12 (llvm-mingw) y completar los últimos detalles de UX (remapeo interactivo de
teclas dentro de ImGui y re-exec de *"Aplicar y reiniciar"*).

## Qué cambia

1. **Integración de build en `scripts/prepare-game.{sh,ps1}` y CI**:
   - Detectar/descargar fuentes de Dear ImGui `v1.91.8` (reutilizando `work/launcher-build/_deps/imgui-src`
     cuando exista) y pasar `-DPS2_EXTRA_HOST_DIR` + `-DPS2_IMGUI_DIR` al configurar `native-<id>`.
   - Validar compilación en Linux Clang y Windows llvm-mingw (D3D12) sin romper builds headless/`PS2_NO_GPU`.
2. **Pulido UX de `runtime_ui/ingame_imgui.cpp` y `host/window.cpp`**:
   - Completar captura interactiva de remapeo de teclas/mouse/botones en la pestaña *Controls* de ImGui
     con persistencia en `keys.ini` + `launcher.ini`.
   - Implementar el flujo real de *"Aplicar y reiniciar"* (`execv` en Linux / `CreateProcessW` en Windows)
     para `scale` (`1×–6×`) y `PAL`/`NTSC`.
   - Desbloquear `scale` y `look` en el menú in-game cuando el launcher invoque `ps2run --config launcher.ini`
     sin que `apply_environment()` los fije como overrides inmutables.
3. **Validación Windows D3D12 + actualización de docs**:
   - Verificar menú ImGui + toggles en vivo de video/audio en Windows D3D12 y documentar la tecla y
     pestañas del menú in-game en `README.md` / `README.es.md`.
