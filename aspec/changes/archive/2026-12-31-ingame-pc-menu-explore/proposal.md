# Proposal: Exploración de menú in-game estilo PC con opciones completas de audio y video

## Problem

Hoy la experiencia de configuración de **OverEtheria** está partida en dos lugares asimétricos:

1. **Launcher externo (`launcher/`)**: concentra casi todas las opciones modernas de video y contenido (escala interna `1×–6×`, filtro `integer`/`bilinear`/`cas`, pantalla completa, `16:9` widescreen, modo de HUD `safe`/`wide`, `upscale2d`, modos FMV `none`/`realtime`/`hd`, texturas HD 2D, PAL/NTSC, idioma EN/ES y remapeo de controles), persistidas en `launcher.ini` (`launcher/src/config.cpp`).
2. **Menú in-game actual (`host/quickmenu.cpp` en `ps2-native-recomp`)**: se abre con `F1` o `Select + Start` / `Guide`, pausa la emulación y se compone en el *present pass* vía `runtime/src/gs/gpu/overlay.hpp`. Sin embargo:
   - Usa una fuente bitmap 5×8 ASCII dibujada en CPU (sin acentos ni soporte de español, sin pestañas, sin sliders ni combos).
   - Sólo expone 9 entradas (`Resume`, `Quick save`, `Quick load`, `Picture look`, `Resolution`, `Fullscreen`, `Show keys`, `Change keys`, `Quit`).
   - **No ofrece ninguna opción de audio** (ni volumen master, ni mute, ni balance música/efectos, ni reverb, ni dispositivo de salida).
   - **No expone** widescreen, modo HUD, modo FMV, `upscale2d`, texturas HD, VSync/present mode ni OSD de rendimiento.
   - Cuando se inicia desde el launcher, `launcher/src/platform.cpp` inyecta `PS2_SCALE` y `PS2_LOOK` como variables de entorno, lo que bloquea el cambio de resolución (`g_scale_locked = true` en `host/window.cpp`) e impide persistir cambios de filtro/video hechos durante la partida; además duplica configuración entre `launcher.ini` y `keys.ini`.

Muchos proyectos de recompilación a PC (*Zelda64Recomp*, *Ship of Harkinian*, *Unleashed Recompiled*, etc.) ofrecen un menú in-game completo con aspecto y ergonomía de juego nativo de PC. Antes de comprometernos con una arquitectura definitiva (y asumir su costo en `patches/ps2-native-recomp-sword.patch`), necesitamos un **change de exploración y prototipado verificable** que permita probar todas las posibilidades reales de UI, video en vivo, audio en vivo y sincronización con el launcher.

## Proposed change

Diseñar y ejecutar una matriz experimental reproducible para evaluar las cuatro dimensiones de un menú in-game estilo PC en `ps2run`:

1. **Comparativa de tecnología de UI in-game (Prototipo A vs Prototipo B)**:
   - **Prototipo A — Dear ImGui in-game**: integrar `imgui_impl_sdl2` + `imgui_impl_wgpu` (validando la adaptación a la API `WGPUStringView` de `third_party/wgpu-native`) con fallback `imgui_impl_sdlrenderer2`, pestañas (`Video`, `Audio`, `Controles`, `Sistema`), sliders, navegación con gamepad (`ImGuiConfigFlags_NavEnableGamepad`), fuentes TTF con soporte EN/ES y estética configurable.
   - **Prototipo B — `quickmenu` evolucionado sobre `set_overlay()`**: extender el overlay RGBA existente con subpáginas (`Video`, `Audio`, `Controles`, `Sistema`), barras de porcentaje/toggles y prueba opcional de `stb_truetype` (para fuentes nítidas + acentos EN/ES), con cero dependencias nuevas en `ps2run` y mínimo delta en el parche upstream.
   - Medir ambos en igualdad de condiciones: costo de CPU/GPU (menú cerrado y abierto), tamaño/mantenibilidad del parche, compatibilidad en Linux Vulkan, Windows D3D12, `PS2_SDL_RENDERER=1` y builds headless/no-GPU, y usabilidad con gamepad/mouse/teclado.

2. **Banco de pruebas de opciones de VIDEO en vivo vs reinicio**:
   - Probar toggles instantáneos sin reiniciar en menú, gameplay, titlecards y FMV: pantalla completa/ventana, filtro de presentación (`integer`/`bilinear`/`cas` + smooth edges), widescreen `16:9` (Hor+ FOV), modo de HUD (`safe`/`wide`), modo FMV (`none`/`realtime`/`hd`), `upscale2d`, texturas HD 2D (on/off), VSync / `WGPUPresentMode` (`Fifo`/`Mailbox`/`Immediate`) y OSD opcional de FPS/frame-time.
   - Evaluar experimentalmente la **resolución interna (`1×–6×`)**: comparar el flujo seguro (*"Aplicar y reiniciar"* / *"Al próximo inicio"*) contra un spike acotado de recreación en caliente de `g_vram` + pipelines en `gpu.cpp` (usando `kResolve`), para decidir con evidencia si vale el riesgo o no.
   - Mantener región PAL 50 Hz / NTSC 60 Hz como ajuste aplicable al próximo inicio (para no romper relojes internos ni `SetGsCrt`).

3. **Auditoría y banco de pruebas de opciones de AUDIO en vivo**:
   - Instrumentar y verificar en escenas reales de *Sword of Etheria* (menú, prólogo, diálogo/cutscene, combate y FMV) qué flujos entran exactamente por **ADMA (`render_input`)**, cuáles por **voces SPU2 (`render_voice`)** y cuáles por **reverb (`run_reverb`)**.
   - Probar controles en vivo en `window.cpp` y `spu2.cpp`: volumen Master (0–100 %), Mute, Silenciar al perder foco, volumen ADMA (Música/Streams), volumen Voces SPU2 (SFX/Voces), Reverb (On/Off + nivel wet), selector de dispositivo de salida SDL2 en caliente, audio time-stretch (`PS2_AUDIO_STRETCH`) y beeps de feedback (`PS2_NO_BEEP`).
   - Verificar que ninguno de estos controles altera el pacing del reloj de audio (`g_pipe`) ni introduce regresiones frente a `aspec/specs/audio/spec.md`.

4. **Prueba de unificación de configuración (`launcher.ini` ↔ `ps2run`)**:
   - Validar un esquema compartido (`--config <ruta/launcher.ini>` o sección compartida) que permita modificar opciones tanto en el launcher como in-game sin bloqueos por variables de entorno (`PS2_SCALE` / `PS2_LOOK`) y con persistencia bidireccional consistente (conservando las env vars únicamente como override explícito de diagnóstico/CLI).

5. **Informe de decisión (`docs/analysis/19-ingame-pc-menu-explore.md`)**:
   - Registrar mediciones, capturas comparativas (fuera de git), pros/contras verificados y una recomendación concreta para abrir el change definitivo de implementación.

## Out of scope

- Entregar la versión final de producción del menú en un release antes de concluir la matriz de evaluación y elegir entre Prototipo A y Prototipo B.
- Modificar el código del driver interno de audio del juego (`TYOSD`) o inyectar hooks en las pantallas de menú nativas de PS2 (`menu.bin`).
- Agregar dependencias con licencias incompatibles con MIT o versionar contenido del juego, savestates o capturas PNG en git.

## Risks & open questions

1. **Incompatibilidad de API en `imgui_impl_wgpu`**: `tools/ps2-native-recomp/third_party/wgpu-native/include/webgpu/webgpu.h` usa la cabecera WebGPU nueva con `WGPUStringView` (wgpu-native ≥ v24). Es necesario verificar si `imgui_impl_wgpu.cpp` de ImGui v1.91.8 soporta esta firma directamente o requiere actualizar ImGui (p. ej. v1.91.9+ / v1.92) o un adaptador mínimo.
2. **Separación semántica de audio (ADMA vs voces)**: en `docs/analysis/09-audio-spu2.md` se confirmó que la música usa ADMA y los efectos usan las 24 voces por core, pero aún falta medir si las voces habladas de cutscenes/FMV también viajan por ADMA (lo que afectaría el etiquetado honesto de los sliders, p. ej. *Música / Streams* vs *Efectos / Voces*).
3. **Tamaño y mantenimiento de `patches/ps2-native-recomp-sword.patch`**: meter UI pesada dentro del árbol de `ps2-native-recomp` puede complicar rebases futuros contra upstream; hay que explorar si el código del menú de OverEtheria puede vivir en una carpeta propia del repo enlazada por CMake con un punto de enganche mínimo en `host/window.cpp` y `gpu.cpp`.
4. **Cambio de `g_scale` en caliente**: recrear `g_vram` (`kMemorySize * g_scale * g_scale`), `g_copy_words`, `g_field_words` y las constantes de especialización del shader en `gpu.cpp` durante una partida activa puede exponer condiciones de carrera con la cola GS o corrupción de render targets; el spike tiene que ser explícitamente descartable si no es 100 % limpio.
5. **Reapertura de dispositivo de audio SDL2 y pacing**: `window.cpp` usa el consumo del dispositivo de audio (`g_pipe`) para regular la velocidad de la emulación; cambiar el dispositivo de salida en vivo debe pausar/reenganchar `g_pipe` sin disparar *audio ran dry* ni acelerar/frenar el juego.
