# Exploración de menú in-game estilo PC (Audio/Video en vivo, ImGui vs QuickMenu+ y `launcher.ini`)

> Fecha: 2026-12-31. Change: `aspec/changes/ingame-pc-menu-explore/` (Fase 5 de `apply-active-changes-order`).
> Equipo medido: Linux x86_64 (12 hilos), AMD Radeon RX 6600 (`RADV NAVI23`, Mesa `26.3.2-arch1.2`, Vulkan `Mailbox` + `SDL_Renderer` + headless), PipeWire 48 kHz estéreo.
> Prototipos evaluados:
> - **Prototipo A (`PS2_MENU_UI=imgui`)**: Dear ImGui `v1.91.8` en `runtime_ui/` (fuera de `tools/ps2-native-recomp/`, inyectado por CMake `-DPS2_EXTRA_HOST_DIR` + `-DPS2_IMGUI_DIR`) con renderer propio para `wgpu-native v24` (`runtime_ui/imgui_wgpu_v24.cpp`) y fallback `imgui_impl_sdlrenderer2.cpp`.
> - **Prototipo B (`PS2_MENU_UI=overlay`)**: `host/quickmenu.{hpp,cpp}` ampliado con pestañas (`Game | Video | Audio | Keys`), barras porcentuales y OSD sobre `ps2::gs::gpu::set_overlay()`.
> - Ambos comparten el mismo contrato `host/settings_bridge.hpp` y persistencia atómica bidireccional `--config launcher.ini`.

---

## 1. Auditoría técnica base (Fase 1)

### 1.1 Compatibilidad `wgpu-native` (`WGPUStringView`) vs `imgui_impl_wgpu.cpp`
Se verificó con `clang++ -std=c++20 -fsyntax-only -DIMGUI_IMPL_WEBGPU_BACKEND_WGPU` que `imgui_impl_wgpu.cpp` de Dear ImGui `v1.91.8` (ya descargado por el launcher en `work/launcher-build/_deps/imgui-src/`) **NO compila** contra `tools/ps2-native-recomp/third_party/wgpu-native/include/webgpu/webgpu.h` (ABI `wgpu-native v24+`):
- `WGPUStringView` reemplaza `const char*` en `.label`, `.entryPoint` y `.code`.
- `WGPUShaderSourceWGSL` (`WGPUSType_ShaderSourceWGSL`) reemplaza `WGPUShaderModuleWGSLDescriptor`.
- `WGPUTexelCopyTextureInfo` / `WGPUTexelCopyBufferLayout` reemplazan `WGPUImageCopyTexture` / `WGPUTextureDataLayout`.
- `WGPUVertexAttribute` y `WGPUVertexBufferLayout` añaden `nextInChain` al inicio y desaparece `WGPUProgrammableStageDescriptor`.

**Solución verificada**: se escribió un backend autocontenido para `wgpu-native v24` (`runtime_ui/imgui_wgpu_v24.cpp`, **363 líneas**, `0` warnings con `-Wall -Wextra`) que vive **fuera de `tools/ps2-native-recomp/`**, enlazado mediante un hook opcional de 18 líneas en `CMakeLists.txt` (`PS2_EXTRA_HOST_DIR` + `PS2_IMGUI_DIR`, desactivado automáticamente en `EMSCRIPTEN` y `PS2_NO_GPU`) y un callback mínimo en `runtime/src/gs/gpu/overlay.hpp` (`wgpu_present_context` + `set_present_overlay_callback`).

### 1.2 Auditoría de canales SPU2 en *Sword of Etheria* (`PS2_SPU2_MIX_AUDIT=1`)
Medición sobre 150 frames (`120.000` muestras @ 48 kHz) en las 5 escenas objetivo:

| Escena | Core 0 Voices (RMS / peak) | Core 1 Voices (RMS / peak) | Core 0 ADMA (RMS / peak) | Core 1 ADMA | Core 0 Reverb (RMS / peak) | Core 1 Reverb |
|---|---:|---:|---:|---:|---:|---:|
| `menu` | 2221.6 / 16850 | **3018.8 / 12695** | 0.0 / 0 | 0.0 / 0 | 333.4 / 2032 | 1.0 / 1 |
| `prologue` (combate) | **9775.7 / 48797** | **5624.7 / 29982** | 0.0 / 0 | 0.0 / 0 | 771.9 / 2032 | 381.1 / 2032 |
| `ch06` (combate) | 3596.2 / 29124 | **5200.8 / 18667** | 0.0 / 0 | 0.0 / 0 | **1120.9 / 7112** | 1.0 / 1 |
| `titlecard` (solo BGM) | 0.0 / 0 | **2353.1 / 12831** | 0.0 / 0 | 0.0 / 0 | 0.0 / 0 | 0.0 / 0 |
| `movie` (FMV `.PSS`) | 0.0 / 0 | 0.0 / 0 | **5461.5 / 28271** | 0.0 / 0 | 1.0 / 1 | 1.0 / 1 |

**Hallazgo clave**: *Sword of Etheria* **NO** envía la música de fondo por ADMA:
- **ADMA (Core 0)** transporta exclusivamente el audio de **cinemáticas FMV `.PSS`** (`movie`: RMS `5461,5`; `0,0` en menú, tarjetas y combate).
- **SPU2 Core 1 Voices** transporta la **música / BGM** (`titlecard` tiene Core 0 = `0,0` y Core 1 = `2353,1`).
- **SPU2 Core 0 Voices** transporta los **efectos de sonido (SFX / UI / combate)** junto con la mayor parte del **Reverb** (`ch06`: RMS `1120,9`).

Gracias a esta medición, `runtime/src/iop/spu2_mix.hpp` expone **4 controles independientes y verídicos** aplicados **después de `write_rings()`** (preservando IRQA y estado SPU RAM al 100 %): `sfx_gain` (Core 0), `bgm_gain` (Core 1), `fmv_gain` (ADMA) y `reverb_enabled`/`reverb_gain`.

### 1.3 Contrato `SettingsBridge` y precedencia
Definido en `tools/ps2-native-recomp/host/settings_bridge.hpp` (`250` LOC), desacoplado de la UI:
- **En vivo**: Video (`fullscreen`, `look`, `widescreen`, `hud_wide`, `fmv_mode`, `upscale2d`, `hd_textures`, `present_mode`, `osd`), Audio (`master_volume`, `muted`, `mute_unfocused`, `bgm_volume`, `sfx_volume`, `fmv_volume`, `reverb`, `reverb_volume`, `audio_stretch`, `menu_beeps`, `audio_device`), Controles (`keymap::Config`) e Idioma (`en`/`es`).
- **Próximo inicio**: `scale` (`1×–6×`) y estándar `PAL`/`NTSC`.
- **Precedencia**: `env / CLI explícitos` > `--config launcher.ini` > `keys.ini` > defaults.

---

## 2. Validación de AUDIO y VIDEO en vivo (Fases 2 y 3)

### 2.1 Audio en vivo
- **Mezcla SPU2**: `ps2spu2test` (`tests/spu2_envelope.cpp`) valida `0 %`, `50 %`, `100 %`, corte independiente de Core 0 (SFX) / Core 1 (BGM) / ADMA (FMV) / Reverb sin alterar los rings SPU (`0 failed`).
- **Master / Mute / Mute en segundo plano**: implementados en `host/window.cpp::audio_callback()` con rampa suave de **5 ms** (`240` muestras @ 48 kHz) para eliminar clicks/pops y seguimiento de foco `SDL_WINDOWEVENT_FOCUS_LOST` / `FOCUS_GAINED`.
- **Cambio de dispositivo SDL2 en caliente (`switch_audio_device()`)**: cierra/reabre `g_audio` con el mismo `SDL_AudioSpec` (48 kHz S16 estéreo, 1024 muestras) y llama a `g_pipe->note_wait(elapsed)`. Validado `8/8` (`audio_switch=ok`), **0 `audio ran dry`** en las 4 escenas con ImGui y en `ch06`/`titlecard`/`movie` con overlay.

### 2.2 Matriz de toggles de VIDEO en vivo (4 escenas × 2 prototipos)
Ejecutada con `PS2_MENU_SELF_TEST=1` (abre menú en el frame +30, renderiza 20 cuadros en pausa, alterna `widescreen`, `hud_wide`, `fmv_mode` `0→1→2→0` con `g_hd_player.stop()`, `upscale2d`, `hd_textures` con escaneo perezoso y recreación de `g_decoded`/`g_group`, `present_mode` `Fifo`/`Mailbox`/`Immediate` con `wgpuSurfaceConfigure`, `look`, `osd`, todos los volúmenes y reapertura del dispositivo de audio, guarda `--config` y reanuda):

| UI | Escena | Exit | `audio ran dry` | Redibujo abierto `p50` / `max` | Cambio dispositivo | Resultado |
|---|---|---:|---:|---:|---|---|
| `imgui` (A) | `menu` | 0 | 0 | **0.34 ms** / 3.68 ms | `ok` | PASS |
| `imgui` (A) | `ch06` (combate) | 0 | 0 | **0.31 ms** / 5.32 ms | `ok` | PASS |
| `imgui` (A) | `titlecard` | 0 | 0 | **0.33 ms** / 4.60 ms | `ok` | PASS |
| `imgui` (A) | `movie` (FMV `.PSS`) | 0 | 0 | **0.32 ms** / 1.06 ms | `ok` | PASS |
| `overlay` (B) | `menu` | 0 | 2 | 0.48 ms / 1.04 ms | `ok` | PASS |
| `overlay` (B) | `ch06` (combate) | 0 | 0 | 0.43 ms / 6.01 ms | `ok` | PASS |
| `overlay` (B) | `titlecard` | 0 | 0 | 0.42 ms / 0.94 ms | `ok` | PASS |
| `overlay` (B) | `movie` (FMV `.PSS`) | 0 | 0 | 0.44 ms / 1.22 ms | `ok` | PASS |

### 2.3 Evaluación de escala interna `1×–6×` (Tarea 3.3)
En `gpu.cpp`, `g_scale` está acoplado a:
1. Constante de compilación WGSL `SCALE` en los **9 pipelines de cómputo**.
2. Asignación de `g_vram` (`4 MiB × scale²`, hasta 144 MiB a `6×`), `g_scratch`, `g_tiles_per_row`, `g_tile_count`, `g_tile_fill`, `g_touched`, `g_readback` y el `WGPUBindGroup` principal.
3. Descargas asíncronas en vuelo (`g_pending`) y banderas `g_rendered[512]`.

**Conclusión del spike**: recrear `g_scale` en caliente exigiría drenar `g_pending`, hacer `kResolve` a `1×`, destruir/recompilar los 9 pipelines + 6 buffers y re-subir VRAM, con alto riesgo de fugas o corrupción en D3D12/Vulkan para una opción que se cambia raramente. El flujo **guardar en `launcher.ini` + *"Aplicar y reiniciar"*** (con arranque AOT `< 0,5 s`) es 100 % seguro y determinista.

---

## 3. Comparativa Prototipo A (ImGui) vs Prototipo B (`quickmenu+`)

### 3.1 Overhead con menú cerrado y con OSD (`PS2_NO_LIMIT=1`, `3× 16:9`, 120 frames)

| Escena | Backend / OSD | `p50` ms | `p95` ms | `max` ms | Hitches >33 ms |
|---|---|---:|---:|---:|---:|
| `ch06` | **ImGui (`osd=0`)** | 3.5 | 7.5 | 11.3 | 0 |
| `ch06` | **ImGui (`osd=1`)** | 3.5 | 7.5 | 11.5 | 0 |
| `ch06` | `overlay` (`osd=0`) | 3.5 | 7.5 | 10.7 | 0 |
| `ch06` | `overlay` (`osd=1`) | 3.5 | 7.5 | 11.9 | 0 |
| `menu` | **ImGui (`osd=0`)** | 1.0 | 1.5 | 6.4 | 0 |
| `menu` | **ImGui (`osd=1`)** | 1.0 | 2.5 | 5.8 | 0 |
| `menu` | `overlay` (`osd=0`) | 1.0 | 2.0 | 5.5 | 0 |
| `menu` | `overlay` (`osd=1`) | 1.0 | 2.5 | 4.9 | 0 |

### 3.2 Compatibilidad de backends y persistencia compartida
- **`PS2_SDL_RENDERER=1`**:
  - Prototipo A (`imgui` via `imgui_impl_sdlrenderer2`): `exit=0`, `open_p50 = 0.09 ms`, `audio_switch=ok`.
  - Prototipo B (`overlay` via `SDL_Texture`): `exit=0`, `open_p50 = 0.24 ms`, `audio_switch=ok`.
- **Headless (sin `--window`)**: `exit=0`, 0 inicialización de UI/SDL.
- **Persistencia bidireccional `--config launcher.ini`**:
  - `launcher/tests/config_test.cpp` (`3/3` ctest verdes): roundtrip completo de las 13 nuevas claves de audio/video (`vsync`, `osd`, `master_volume`, `muted`, `mute_unfocused`, `bgm_volume`, `sfx_volume`, `fmv_volume`, `reverb`, `reverb_volume`, `audio_stretch`, `menu_beeps`, `audio_device`).
  - Prueba viva con `ps2run --config test_launcher.ini`: `exit=0`, preserva comentarios (`# User comment preserved`), preserva claves desconocidas (`custom_unknown_key = keep_me`) y reescribe atómicamente (`.tmp` + `rename`).

### 3.3 Tabla comparativa y recomendación

| Criterio | Prototipo A (`PS2_MENU_UI=imgui` en `runtime_ui/`) | Prototipo B (`PS2_MENU_UI=overlay`, `quickmenu+`) |
|---|---|---|
| Overhead menú cerrado / OSD | **0,0 ms** (`p50=3.5 / p95=7.5 ms`) | **0,0 ms** (`p50=3.5 / p95=7.5 ms`) |
| Latencia menú abierto | **0,31–0,34 ms** (WebGPU) / **0,09 ms** (SDL) | 0,42–0,48 ms (WebGPU) / 0,24 ms (SDL) |
| Ergonomía (gamepad + mouse + teclado) | **Excelente** (sliders suaves, combos, tabs, `NavEnableGamepad`) | Buena en D-Pad (pasos de 10 %, sin combos reales) |
| Tipografía EN/ES (`áéíóúüñ¿¡`) | **Nativa TTF** (Latin-1 nítido a cualquier DPI) | Solo ASCII 5×8 (requeriría `stb_truetype.h` extra) |
| Aislamiento fuera de `ps2-native-recomp` | **Alto**: 733 LOC en `runtime_ui/` (MIT) + hook CMake 18 líneas | Vive dentro de `tools/ps2-native-recomp/host/quickmenu.cpp` |
| Dependencias / fallback `PS2_NO_GPU` | Requiere fuentes de ImGui (ya usadas por `launcher/`) | **Cero dependencias** (fallback automático en `PS2_NO_GPU`/web) |

**Recomendación explícita**:
Adoptar **Prototipo A (`Dear ImGui` en `runtime_ui/` con `imgui_wgpu_v24.cpp` + `imgui_impl_sdlrenderer2.cpp`)** como menú in-game por defecto en PC (Linux Vulkan y Windows D3D12), conservando **Prototipo B (`quickmenu+`)** como fallback automático en builds sin ImGui / `PS2_NO_GPU` / `PS2_MENU_UI=overlay`, ambos impulsados por el mismo `SettingsBridge` y `--config launcher.ini`.

---

## 4. Comandos de reproducción
```bash
# 1. Compilar runtime + ps2spu2test + ps2run (con runtime_ui/ e ImGui) + launcher
cmake --build tools/ps2-native-recomp/build/runtime-native-* --parallel 12 --target ps2runtime ps2spu2test
tools/ps2-native-recomp/build/runtime-native-*/ps2spu2test
cmake -S tools/ps2-native-recomp -B tools/ps2-native-recomp/build/native-sword \
  -DPS2_EXTRA_HOST_DIR="$PWD/runtime_ui" \
  -DPS2_IMGUI_DIR="$PWD/work/launcher-build/_deps/imgui-src"
cmake --build tools/ps2-native-recomp/build/native-sword --parallel 12 --target ps2run
cmake --build work/launcher-build --parallel 12
ctest --test-dir work/launcher-build --output-on-failure

# 2. Auditoría de canales SPU2 (Core 0 SFX vs Core 1 BGM vs ADMA FMV)
PS2_SCALE=1 PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_NO_LIMIT=1 PS2_SPU2_MIX_AUDIT=1 PS2_AUDIT=1 \
  tools/ps2-native-recomp/build/native-sword/ps2run "$HOME/.local/share/OverEtheria/game/disc/SLES_537.68" \
  --disc "$HOME/.local/share/OverEtheria/game/disc" --memcard work/memcard-100.ps2 \
  --load-state work/states/ch06.state --window --frames 13650

# 3. Auto-test de toggles en vivo (cambiar PS2_MENU_UI=imgui o overlay; añadir PS2_SDL_RENDERER=1 para SDL)
PS2_SCALE=3 PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_MENU_UI=imgui PS2_MENU_SELF_TEST=1 \
  tools/ps2-native-recomp/build/native-sword/ps2run "$HOME/.local/share/OverEtheria/game/disc/SLES_537.68" \
  --disc "$HOME/.local/share/OverEtheria/game/disc" --memcard work/memcard-100.ps2 \
  --load-state work/states/ch06.state --window --frames 13590 --widescreen --hud-wide
```
