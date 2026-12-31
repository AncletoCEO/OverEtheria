# Tasks: Exploración de menú in-game estilo PC con opciones completas de audio y video

## Fase 1 — Auditoría técnica base (wgpu-native, SPU2 y contrato de settings)

- [x] 1.1 Verificar compatibilidad exacta entre `tools/ps2-native-recomp/third_party/wgpu-native/include/webgpu/webgpu.h` (`WGPUStringView`) y `imgui_impl_wgpu.cpp` (ImGui `v1.91.8` vs versión más reciente) y definir si el código UI puede vivir fuera de `tools/ps2-native-recomp/` con un hook mínimo en CMake.
- [x] 1.2 Agregar instrumentación temporal (`PS2_SPU2_MIX_AUDIT=1`) en `runtime/src/iop/spu2.cpp` y medir en 5 escenas reales de *Sword of Etheria* (menú, prólogo/diálogo, combate, transición, FMV `.PSS`) qué señales viajan por ADMA (`render_input`), cuáles por las 24 voces (`render_voice`) y cuáles por `run_reverb`.
- [x] 1.3 Definir el contrato `SettingsBridge` independiente del backend de UI, separando ajustes **en vivo** (video, audio, controles, idioma) de ajustes **al próximo inicio** (`scale`, `PAL/NTSC`) y su precedencia (`env/CLI` > `--config launcher.ini` > `keys.ini` > defaults).

## Fase 2 — Banco de pruebas de AUDIO en vivo

- [x] 2.1 Implementar ganancias atómicas en `host/window.cpp` (`master_volume`, `mute`, `mute_unfocused` con rampa anti-click) y en `runtime/src/iop/spu2.cpp` (`adma_gain`, `voice_gain`, `reverb_enabled`, `reverb_gain`) aplicadas **después** de `write_rings()` para no perturbar IRQA ni el estado visible del SPU2.
- [x] 2.2 Implementar enumeración y cambio en caliente de dispositivo de salida SDL2 en `host/window.cpp` (con `g_pipe->note_wait()` al reabrir `g_audio`), más los toggles en vivo de `audio_stretch` y `menu_beeps`.
- [x] 2.3 Agregar prueba unitaria sintética de mezcla SPU2 (ganancias 0 %/50 %/100 %, sin afectar `write_rings()` ni el reciclaje de voces) y probar en vivo en las 5 escenas verificando 0 `audio ran dry` espurios y cumplimiento de `aspec/specs/audio/spec.md`.

## Fase 3 — Banco de pruebas de VIDEO en vivo (y spike de escala)

- [x] 3.1 Exponer setters en vivo seguros en `gpu.cpp` / `gs.cpp` / `window.cpp` para: `widescreen`, `hud_wide`, `fmv_mode` (`none`/`realtime`/`hd` con manejo seguro de `g_hd_player` si hay FMV en curso), `upscale2d`, `hd_textures` (on/off + escaneo perezoso), `present_mode` (VSync: `Fifo`/`Mailbox`/`Immediate`) y OSD opcional de FPS/frame-time.
- [x] 3.2 Probar la matriz completa de toggles de video en vivo en 4 escenas (menú, combate/prólogo, titlecard, FMV `.PSS`), documentando cualquier artefacto visual, stutter o restricción detectada.
- [x] 3.3 Evaluar **resolución interna (`1×–6×`)**: probar el flujo *"Aplicar y reiniciar"* frente a un spike acotado de recreación en caliente de `g_vram`/pipelines en `gpu.cpp` (o descartar el cambio en caliente si presenta riesgos de corrupción/fugas, dejando el motivo medido).

## Fase 4 — Prototipos comparativos de UI in-game (A vs B) y sincronización con el launcher

- [x] 4.1 Implementar **Prototipo A (Dear ImGui in-game)** activable por flag (`PS2_MENU_UI=imgui`): pestañas `Video`, `Audio`, `Controles`, `Sistema`, sliders de volumen, combos, navegación completa con gamepad (`NavEnableGamepad`) + mouse + teclado, fuente TTF con soporte EN/ES y fallback `SDL_Renderer`.
- [x] 4.2 Implementar **Prototipo B (`quickmenu` ampliado)** activable por flag (`PS2_MENU_UI=overlay`): pestañas/subpáginas sobre `set_overlay()`, barras de porcentaje, soporte de todos los toggles del `SettingsBridge` y evaluación de `stb_truetype` para acentos EN/ES.
- [x] 4.3 Probar la persistencia bidireccional `--config <ruta/launcher.ini>` entre `launcher/` y `ps2run` (sin que el launcher bloquee `scale`/`look` vía env vars), extendiendo `launcher/src/config.cpp` y `launcher/tests/config_test.cpp` con pruebas de roundtrip.
- [x] 4.4 Medir comparativamente Prototipo A vs Prototipo B: overhead de FPS/`p95` (menú cerrado vs abierto), facilidad de uso con gamepad/teclado/mouse, tamaño del diff sobre `ps2-native-recomp` y compatibilidad Linux Vulkan / Windows D3D12 / `PS2_SDL_RENDERER=1` / headless.

## Fase 5 — Informe de exploración y recomendación

- [x] 5.1 Escribir `docs/analysis/19-ingame-pc-menu-explore.md` con todos los resultados medidos (auditoría ADMA vs voces, matriz de video en vivo, resultado del spike de `1×–6×`, tabla comparativa Prototipo A vs B, diseño recomendado de config compartida y comandos de reproducción).
- [x] 5.2 Verificar higiene del repositorio (`git status --short` sin contenido del juego, savestates ni capturas), correr tests unitarios del launcher y del runtime, y acordar con el usuario qué enfoque pasa a un change definitivo de implementación. (Aprobado por el usuario 2026-12-31: Prototipo A ImGui en `runtime_ui/` por defecto en PC + Prototipo B `quickmenu+` como fallback; derivado a `aspec/changes/ingame-pc-menu-production/`).
