# Design: Exploración de menú in-game estilo PC con opciones completas de audio y video

## Context & measured baseline

Estado actual verificado en el repositorio:

- **Menú actual**: `tools/ps2-native-recomp/host/quickmenu.hpp` + `quickmenu.cpp` + integración en `host/window.cpp` (apertura con `F1`, `Select + Start` o `Guide`, pausa del loop, bloqueo de entrada al juego, composición vía `ps2::gs::gpu::set_overlay()` en `runtime/src/gs/gpu/overlay.hpp` y `gpu.cpp:1789-1795`, y re-presentación en pausa vía `ps2::gs::gpu::present_again()`).
- **Renderizado actual**: WebGPU (`third_party/wgpu-native`, cabecera moderna con `WGPUStringView`) + fallback opcional `SDL_Renderer` (`PS2_SDL_RENDERER=1`) + modo headless/sin GPU (`PS2_NO_GPU`).
- **Audio actual**: `runtime/src/iop/spu2.cpp` mezcla en `tick()` las 24 voces por core (`render_voice()`), la entrada ADMA (`render_input()`), y el bloque de reverb (`run_reverb()`, controlado hoy por `g_reverb_off` desde `PS2_SPU2_REVERB=0`), entregando batches de 32 frames a `queue_audio()` → `g_pipe` (`host/stretch.cpp`) → `audio_callback()` en `host/window.cpp:1689-1700` sobre SDL2.
- **Configuración actual**: el launcher persiste en `launcher.ini` (`launcher/src/config.cpp`) y al lanzar `ps2run` (`launcher/src/platform.cpp:256-274,691-696`) pasa `PS2_SCALE`, `PS2_LOOK`, `PS2_UPSCALE2D`, `PS2_FMV_MODE`, `PS2_HD_MOVIES_DIR`, `PS2_HD_TEXTURES`, `PS2_HD_TEXTURES_DIR` por entorno y `--quick-dir`, `--widescreen`, `--hud-wide` por CLI; mientras `ps2run` lee/escribe `keys.ini` en `quick_dir`.

## Architecture of the exploration harness

Para probar **todas las posibilidades** sin romper el flujo estable actual ni ensuciar el parche principal de forma irreversible, la exploración se estructura en 5 bloques desacoplados y comparables:

### 1. Contrato interno de ajustes en vivo (`RuntimeSettings` / `host/settings_bridge`)

Definir una estructura pequeña e independiente de la UI que abstraiga qué se puede leer y mutar en caliente desde **cualquier** backend de menú (Prototipo A o Prototipo B):

```text
[UI Backend: ImGui (A)  ó  QuickMenu+ (B)]
                   │
                   ▼
     [SettingsBridge (host/)]
      ├── Video live:  fullscreen, look/filter, widescreen, hud_wide,
      │                fmv_mode, upscale2d, hd_textures, present_mode (VSync), osd
      ├── Video next:  scale (1x-6x, + spike live opt-in), video_standard (PAL/NTSC)
      ├── Audio live:  master_vol, mute, mute_unfocused, bgm_adma_vol,
      │                sfx_voice_vol, reverb_enabled, reverb_level,
      │                audio_device, audio_stretch, menu_beeps
      ├── Input live:  remapeo existente (keymap::Config) + sensibilidad/deadzone mouse
      └── System:      language (en/es), quick save/load, restart-to-apply, quit
```

Separar `SettingsBridge` de la capa visual garantiza que **toda la inversión en toggles de video, audio y persistencia sirve por igual** elijamos luego Prototipo A o Prototipo B.

### 2. Comparativa de backends de UI (Prototipo A vs Prototipo B)

#### Prototipo A — Dear ImGui in-game (`PS2_MENU_UI=imgui`)
- **Integración**:
  - Enlace condicional en CMake (`PS2_INGAME_IMGUI=ON`, desactivado automáticamente en `EMSCRIPTEN` y `PS2_NO_GPU`), reutilizando Dear ImGui ya presente/descargado (evaluando `v1.91.8` vs versión con soporte nativo `WGPUStringView` en `imgui_impl_wgpu.cpp`).
  - Inicialización sobre la `SDL_Window`, `WGPUDevice`, `WGPUQueue` y formato de superficie (`WGPUTextureFormat`) expuestos mediante una interfaz mínima en `runtime/src/gs/gpu/overlay.hpp` (o `gpu_imgui_hook.hpp`), ejecutando `ImGui_ImplWGPU_RenderDrawData(draw_data, rp)` dentro del mismo `WGPURenderPassEncoder` del present pass en `gpu.cpp` (y `ImGui_ImplSDLRenderer2` si corre con `PS2_SDL_RENDERER=1`).
  - Eventos SDL reenviados a `ImGui_ImplSDL2_ProcessEvent(&e)` cuando el menú está abierto (o cuando el OSD requiere actualizar tamaño), con `ImGuiConfigFlags_NavEnableKeyboard | ImGuiConfigFlags_NavEnableGamepad`.
  - Carga de fuente TTF con rangos Latin-1/español (`áéíóúüñ¿¡`) y catálogo bilingüe compartido con el launcher (`EN`/`ES`).
- **Estructura de pestañas a evaluar**: `Video`, `Audio`, `Controles`, `Sistema` (+ barra/modal de confirmación para cambios que requieren reinicio y OSD opcional de FPS/frame-time en una esquina).

#### Prototipo B — `quickmenu` ampliado sobre `set_overlay()` (`PS2_MENU_UI=overlay`)
- **Integración**:
  - Conserva intacta la tubería actual `quickmenu::Picture` → `ps2::gs::gpu::set_overlay()` / `SDL_Texture`, sin agregar Dear ImGui ni tocar shaders/render passes de `gpu.cpp`.
  - Añade pestañas navegables con `L1`/`R1` o `Left`/`Right` en cabecera (`Juego`, `Video`, `Audio`, `Controles`), barras visuales de porcentaje (`[||||||....] 60%`) para volúmenes, indicadores de «requiere reinicio» y soporte EN/ES.
  - Sub-experimento B2: evaluar reemplazar el bitmap 5×8 ASCII por renderizado de glifos con `stb_truetype.h` (single-header, dominio público/MIT) cacheado en CPU para obtener tipografía moderna y acentos sin traer todo ImGui.

#### Matriz de decisión A vs B
Ambos prototipos se miden con los mismos criterios:
1. Overhead de frame-time (`p50`/`p95` ms) con menú cerrado (debe ser ~0 ms) y con menú abierto.
2. Ergonomía real con gamepad (D-Pad/Stick, `Cross`/`Circle`, `L1`/`R1`), mouse y teclado.
3. Complejidad del build (Windows llvm-mingw + Linux Clang) y tamaño del diff en `patches/ps2-native-recomp-sword.patch`.
4. Viabilidad de mantener el código UI de OverEtheria fuera de `tools/ps2-native-recomp/` (p. ej. `runtime_ui/` inyectado vía variable CMake `-DPS2_EXTRA_HOST_DIR=...`).

### 3. Mecanismos técnicos de VIDEO en vivo

| Opción | Punto de control actual | Cambio necesario para probar en vivo |
|---|---|---|
| Fullscreen / Ventana | `toggle_fullscreen()` en `host/window.cpp` | Ya funciona en vivo. |
| Filtro / Picture look | `ps2::set_video_options()` + `cycle_look()` | Ya funciona en vivo; alinear nombres con el launcher (`integer`/`bilinear`/`cas` + smooth edges). |
| Widescreen 16:9 + HUD (`safe`/`wide`) | `ps2::g_options.widescreen` / `hud_wide` (`system.hpp`, `gs.cpp:919`, `gpu.cpp:122`) | Mutar flags atómicamente en pausa (o borde de frame), actualizar `SDL_RenderSetLogicalSize` (si SDL renderer) y llamar `present_again()`. Verificar que no queden artefactos en el framebuffer previo. |
| Modo FMV (`none`/`realtime`/`hd`) | `g_fmv_mode` en `gpu.cpp:107` | Exponer setter thread-safe; si se cambia hacia/desde `hd` con un video activo (`g_hd_player`), cerrar limpiamente el pipe `ffmpeg` o diferir activación al próximo video sin colgar el hilo de presentación. |
| Upscale 2D (`PS2_UPSCALE2D`) | `g_upscale2d` en `gpu.cpp:108` | Exponer setter respetando la regla de desacoplamiento con `g_fmv_mode != none` y `g_scale >= 2`. |
| Texturas HD 2D (titlecards) | `g_hd_index` en `gpu.cpp:293` | Agregar booleano `g_hd_textures_enabled` + carga/escaneo perezoso de `g_hd_dir` si se enciende por primera vez en runtime; al apagar, limpiar o ignorar `g_hd_index.find()` y `g_hd_lru`. |
| VSync / Present Mode | `g_present_mode` en `gpu.cpp:78,3417` | Exponer modos ofrecidos por `WGPUSurfaceCapabilities` (`Fifo`, `Mailbox`, `Immediate`) y reconfigurar la superficie (`wgpuSurfaceConfigure`) en el hilo de ventana. |
| OSD (FPS / ms / audio ms) | Barra de título en `window.cpp:1486` | Reutilizar las métricas ya calculadas en `window.cpp` para pintar una etiqueta discreta opcional sobre el viewport. |
| Escala interna `1×–6×` | `g_scale` en `gpu.cpp:103,2620-2704` | **Base segura**: guardar en config + botón *"Aplicar y reiniciar"* (re-exec de `ps2run` o salida con código de reinicio hacia el launcher). **Spike opcional**: evaluar si `gpu.cpp` puede vaciar la cola GS, hacer `kResolve` a escala 1×, recrear `g_vram`/`g_scratch`/pipelines a nueva escala y re-subir VRAM sin corrupción ni fugas. |

### 4. Mecanismos técnicos de AUDIO en vivo

1. **Auditoría previa de canales en *Sword of Etheria***:
   - Agregar un contador/traza de diagnóstico temporal (p. ej. `PS2_SPU2_MIX_AUDIT=1`) que muestre RMS/picos de `render_voice` vs `render_input` (ADMA) vs `run_reverb` en 5 escenas clave: menú principal, prólogo (diálogo con voz), gameplay de combate, transición y FMV `.PSS`.
   - Esto determina con certeza qué controla cada slider y evita etiquetas engañosas.
2. **Ganancias atómicas y sin locks en el camino de audio**:
   - En `host/window.cpp` (`audio_callback`): `std::atomic<float> g_master_volume{1.0f}`, `std::atomic<bool> g_muted{false}`, `std::atomic<bool> g_mute_unfocused{false}` (aplicando rampa suave de ~5 ms para evitar clicks/pops al mutear o cambiar volumen).
   - En `runtime/src/iop/spu2.cpp` (`tick()`): `std::atomic<float> g_voice_gain{1.0f}`, `std::atomic<float> g_adma_gain{1.0f}`, `std::atomic<bool> g_reverb_enabled{true}`, `std::atomic<float> g_reverb_gain{1.0f}`. **Importante**: las ganancias de usuario se aplican **después** de escribir `rings[c]` (`write_rings`) para que ninguna lógica del juego que inspeccione los ring buffers en SPU RAM / IRQA se vea afectada por bajar el volumen o silenciar.
3. **Cambio de dispositivo de salida SDL2 en caliente**:
   - Enumerar con `SDL_GetNumAudioDevices(0)` / `SDL_GetAudioDeviceName(i, 0)` (incluyendo opción *"Predeterminado del sistema"*).
   - Al cambiar: pausar/cerrar `g_audio`, abrir el nuevo dispositivo con la misma `SDL_AudioSpec` (48 kHz estéreo S16), resetear el delta de espera en `g_pipe->note_wait(...)` y verificar que no se dispare *audio ran dry* ni deriva de velocidad.
4. **Time-stretch y beeps**:
   - Conectar `g_pipe` (`stretch` on/off) y `g_beep_on` (`window.cpp:133`) al `SettingsBridge`.

### 5. Persistencia compartida con el launcher (`launcher.ini` ↔ `ps2run`)

Hoy el launcher pasa `PS2_SCALE` y `PS2_LOOK` como env vars, lo que hace que `window.cpp` marque `g_scale_locked = true` y no persista cambios de `look`.

Diseño a probar en la exploración:
- El launcher pasa `--config <ruta/launcher.ini>` al lanzar `ps2run` (en lugar de forzar `PS2_SCALE`/`PS2_LOOK` por entorno).
- Precedencia clara: **CLI/env vars explícitas** (si el usuario/script las fijó manualmente) > **`--config launcher.ini`** > **`keys.ini` / defaults**.
- Cuando el jugador edita Video, Audio, Idioma o Controles en el menú in-game, `ps2run` actualiza `launcher.ini` (y `keys.ini` para retrocompatibilidad) de forma atómica (escritura a archivo temporal + rename), de modo que el launcher muestre exactamente los mismos valores al cerrarse el juego.
- Extender `launcher/src/config.cpp` y `launcher/tests/config_test.cpp` con las nuevas claves de audio (`master_volume`, `bgm_volume`, `sfx_volume`, `reverb`, `mute_unfocused`, `audio_device`, `vsync`, `osd`) preservando compatibilidad hacia atrás con `launcher.ini` existentes.

## Validation plan

1. **Pruebas unitarias (sin contenido del juego, aptas para CI)**:
   - Tests de roundtrip en `launcher/tests/config_test.cpp` para las nuevas claves de audio/video y preservación de claves desconocidas.
   - Test de envolvente/ganancia SPU2 (`tests/spu2_envelope.cpp` o nuevo test sintético) verificando que escalar `voice_gain`/`adma_gain`/`reverb_gain` a `0.0` produce silencio exacto sin alterar `write_rings()` ni el reciclaje de voces.
   - Test de precedencia de configuración (`env` > `launcher.ini` > defaults) y escritura atómica.
2. **Pruebas en vivo sobre el juego (Linux Vulkan y opcionalmente Windows D3D12)**:
   - Comparar **Prototipo A (ImGui)** vs **Prototipo B (`quickmenu` ampliado)**: capturar FPS/`p95` con menú cerrado y abierto en una escena de gameplay y en menú.
   - Recorrer la checklist de **todos los toggles de video en vivo** en 4 escenas (menú, prólogo/combate, titlecard, FMV `.PSS`) verificando 0 crashes, 0 deadlocks y transición visual correcta.
   - Ejecutar `PS2_SPU2_MIX_AUDIT=1` en 5 escenas y probar todos los controles de **audio en vivo** (sliders 0–100 %, mute, cambio de dispositivo de salida, reverb on/off) confirmando 0 clicks graves, 0 `audio ran dry` espurios y cumplimiento de `aspec/specs/audio/spec.md`.
   - Probar el spike de `g_scale` en caliente vs *"Aplicar y reiniciar"* y documentar resultados reales.
3. **Cierre de exploración**:
   - Consolidar todas las mediciones, comandos de reproducción y decisión recomendada en `docs/analysis/19-ingame-pc-menu-explore.md`.
   - Verificar `git status --short` limpio (sin ISO, savestates, PNGs ni archivos en `work/`).
