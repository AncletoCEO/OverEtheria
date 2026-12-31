# Optimización GPU de combate 3D (`g_cache_ring`, caché `kDecode` cross-batch y telemetría)

> Fecha: 2026-12-31. Change: `aspec/changes/combat-gpu-stutters-and-cache/` (Fase 4 de `apply-active-changes-order`).
> Equipo medido: Linux x86_64 (12 hilos), AMD Radeon RX 6600 (`RADV NAVI23`, Mesa `26.3.2-arch1.2`, Vulkan `Mailbox`).
> Base de regresión: las 9 escenas Rojo/más pesadas del barrido de 31 escenas (`docs/analysis/17-full-game-perf-explore.md`).

---

## 1. Resumen ejecutivo

1. **Telemetría de diagnóstico (`SubmitReason` + `[perf-summary]`)**:
   - Se añadieron contadores por motivo de `submit()` en `runtime/src/gs/gpu/gpu.cpp` (`present`, `flush`, `cache_wrap`, `clut_full`, `hd_evict`, `wait_idle`, `download`, `other`) y la línea final `[perf-summary]` en `host/window.cpp` (`frames`, `p50`, `p95`, `p99`, `max`, `hitches20`, `hitches33`, `mid_submits`, `vu_interp`).
2. **Hallazgo crítico en `g_cache_ring` (`gpu.cpp:531` y `1377`)**:
   - **Bug de anillo en upstream**: `cache_insert()` comprobaba `g_cache_ring.front().offset < g_cache_head + words` **sin verificar el solapamiento inferior** (`front.offset + front.words > g_cache_head`). Como `front` arranca en `offset 0` (detrás de `g_cache_head`), cada nueva inserción intentaba expulsar a `front` aunque el búfer estuviera casi vacío; al estar `front.used == g_serial`, `queue_upload()` disparaba `emit_all(); submit(nullptr, kSubmitCacheWrap)` hasta **50–63 veces en un solo cuadro** (`prologue` y `ch07`), destruyendo el batching (`other 49`) y generando 491–1.861 submits extra por corrida.
   - **Corrección implementada**:
     1. Predicado exacto de solapamiento de intervalos (`front.offset + front.words > g_cache_head && front.offset < g_cache_head + words`) en `cache_insert()`.
     2. Eliminación del split mid-frame `submit(nullptr, kSubmitCacheWrap)` por defecto (fallback limpio a `g_arena` si el anillo de verdad se llena dentro de un mismo cuadro; kill-switch `PS2_CACHE_WRAP_SPLIT=1` para A/B).
     3. Aumento del anillo por defecto de `16 MiB` (`4u << 20` words) a **`32 MiB`** (`8u << 20` words, configurable con `PS2_CACHE_MB=8..128`), probado A/B frente a `16 MiB` (ver §2).
   - **Resultado**: **`cache_wrap` → `0`** en 100 % de las escenas (`1.861 → 0` en `ch01`, `1.832 → 0` en `extra-soldados`, `63 → 1` submits en vblank 30 de `ch07`, `50 → 1` en `prologue`).
3. **Caché de decodificación cross-batch con etiquetas por banco de CLUT (`gpu.cpp:plan_decodes()`)**:
   - Un primer prototipo indexado por `w[22]` (`g_clut_slot`) obtuvo `0 %` de aciertos porque *Sword of Etheria* ejecuta ~25–64 `load_clut()` por frame, asignando un nuevo `g_clut_slot` incluso al cargar paletas en otros bancos o desde VRAM sin modificar (`miss_clut = 70,5 %` en `ch06`).
   - Al añadir seguimiento liviano de generaciones por página VRAM (`g_vram_page_gen[512]`) y etiquetas de contenido por banco de 16 entradas CLUT (`g_clut_bank_tag[2048][16]`) coincidiendo exactamente con `fn convert()` de `gs.wgsl` (solo el banco `csa & 15` para `PSMT4*`, los 16 bancos para `PSMT8*`, `0` para formatos no indexados), respetando `cull_occluded_frame_work()` vía `g_decode_users` (y kill-switch `PS2_NO_DECODE_CACHE=1`):
     - **`kDecode` reducidos en -32 % a -76 %** (`ch06`: `18.933 → 6.904`, **-63,5 %**; `ch07`: `18.742 → 7.387`, **-60,6 %**; `titlecard`: `18.520 → 4.509`, **-75,7 %**; `ch01`: `15.894 → 8.163`, **-48,6 %**; `ch17`: `10.394 → 5.638`, **-45,8 %**).
     - **Tiempo neto de GPU a `1×` (`PS2_GPU_BENCH=30,5`)**: **`-44,9 %`** en `ch07` (`2,56 → 1,41 ms`), **`-43,5 %`** en `prologue` (`2,62 → 1,48 ms`), **`-20,1 %`** en `ch06` (`1,89 → 1,51 ms`), **`-18,2 %`** en `ch17` (`1,87 → 1,53 ms`).
     - **Tiempo `decode only` a `3×`**: **`-78,8 %`** en `ch07` (`0,80 → 0,17 ms`), **`-75,0 %`** en `ch06` (`0,60 → 0,15 ms`), **`-56,8 %`** en `prologue` (`0,44 → 0,19 ms`).
4. **Evaluación de `snapshot` / glow (Tarea 2.3)**:
   - Según las mediciones de `docs/analysis/17-full-game-perf-explore.md` §4, tanto `snapshot` (`<= 0,06 ms` a `3×`, `<= 0,11 ms` a `6×`) como los pases sprite-only de glow (`<= 0,04 ms` a `3×`) representan `< 1 %` del cuadro en RX 6600 Vulkan; no se introducen atajos innecesarios que arriesguen la paridad visual.
5. **Paridad visual bit a bit y regresiones**:
   - **6/6 escenas verificadas con SHA-256 bit-exacto (`PS2_PRESENT_DUMP` a `3×` 16:9)**: `ch17`, `ch06`, `ch01`, `prologue`, `titlecard`, `movie`.
   - **10/10 tests C++ del runtime** verdes (`ps2thbasetest`, `ps2savetest`, `ps2sifcmdtest`, `ps2vuregtest`, `ps2discinputtest`, `ps2iopboundstest`, `ps2spu2test`, `ps2disctest`, `ps2hdtextest`, `ps2eetrimtest`) y `PS2_GS=cpu` verificado sin errores en `ch06`.

---

## 2. Comparativa A/B de `g_cache_ring` (`16 MiB` vs `32 MiB`) y caché `kDecode` (`3× 16:9`, 240 frames)

### 2.1 Comparativa de variantes `g_cache_ring` (sin caché de decode)

| Escena | Baseline (`16 MiB` + split) `p95` / `max` / `h33` / `cwrap` | Var. A (`16 MiB` + ringfix, sin split) `p95` / `max` / `h33` | Var. B (`32 MiB` + ringfix, sin split) `p95` / `max` / `h33` |
|---|---:|---:|---:|
| `ch17` | 34.5 / 38.0 / 16 / 1145 | 31.0 / 31.6 / 0 | **31.0 / 31.7 / 0** |
| `ch19b` | 34.0 / 38.5 / 15 / 780 | 32.5 / 35.8 / 9 | **30.5 / 32.9 / 0** |
| `ch19c` | 32.5 / 39.0 / 7 / 786 | 33.0 / 34.8 / 12 | **30.0 / 34.6 / 1** |
| `prologue` | 32.5 / 58.5 / 10 / 1021 | 30.0 / 34.8 / 5 | **30.5 / 34.1 / 2** |
| `ch07` | 33.0 / 41.7 / 10 / 1585 | 29.0 / 32.6 / 0 | **28.5 / 33.1 / 0** |
| `ch06` | 30.0 / 43.3 / 8 / 1592 | 29.0 / 30.1 / 0 | **29.0 / 30.0 / 0** |
| `ch01` | 29.5 / 40.1 / 3 / 1861 | 32.5 / 34.0 / 3 | **29.0 / 33.2 / 0** |
| `extra-soldados` | 30.0 / 37.9 / 4 / 1832 | 34.0 / 37.9 / 19 | **30.0 / 34.6 / 2** |
| `titlecard` | 30.5 / 46.3 / 7 / 1272 | 28.0 / 31.2 / 0 | **27.0 / 33.5 / 1** |
| **Total `h33`** | **80** (`cwrap = 11.874`) | **48** (`cwrap = 0`) | **6 (-92,5 %, `cwrap = 0`)** |

**Decisión medida**: `32 MiB` por defecto (`PS2_CACHE_MB=32`) + corrección del solapamiento de anillo + sin split mid-frame elimina completamente la presión de desbordamiento que `16 MiB` aún mostraba en `ch19b`, `ch19c` y `extra-soldados` (+16 MiB RAM/VRAM totales, `data` estable en `8,0 MiB`).

### 2.2 Resultados finales ANTES vs DESPUÉS (`32 MiB` + ringfix + caché `kDecode` por banco CLUT)

#### Corrida en ventana real (`3× 16:9`, 240 frames, AOT estricto)

| Escena | `cwrap` (Antes → Después) | `kDecode` (Antes → Después) | Hit rate `decode` | `p95` ms (Antes → Después) | `max` ms (Antes → Después) | Audio tempo |
|---|---:|---:|---:|---:|---:|---:|
| `ch17` | 1145 → **0** | 10394 → **5638** (-45.8 %) | 46.9 % | 34.5 → **31.0** | 38.0 → **36.6** | x1.00 |
| `ch19b` | 780 → **0** | 10699 → **7163** (-33.1 %) | 49.7 % | 34.0 → **33.0** | 38.5 → **36.5** | x1.00 |
| `ch19c` | 786 → **0** | 11095 → **7487** (-32.5 %) | 43.6 % | 32.5 → **31.0** | 39.0 → **34.1** | x1.00 |
| `prologue` | 1021 → **0** | 5453 → **5302** (-2.8 %)* | 43.4 % | 32.5 → **30.5** | **58.5 → 34.9** | x1.00 |
| `ch07` | 1585 → **0** | 18742 → **7387** (-60.6 %) | 60.9 % | 33.0 → **29.5** | **41.7 → 31.2** | x1.00 |
| `ch06` | 1592 → **0** | 18933 → **6904** (-63.5 %) | **64.3 %** | 30.0 → 32.5 | **43.3 → 35.2** | **x1.36 → x1.00** |
| `ch01` | 1861 → **0** | 15894 → **8163** (-48.6 %) | 49.4 % | 29.5 → 29.5 | **40.1 → 33.1** | x1.00 |
| `extra-soldados` | 1832 → **0** | 11125 → **6328** (-43.1 %) | 46.4 % | 30.0 → 33.5 | **37.9 → 35.5** | x1.00 |
| `titlecard` | 1272 → **0** | 18520 → **4509** (-75.7 %) | **76.3 %** | 30.5 → **27.5** | **46.3 → 29.0** | x1.00 |

*\*Nota: en `prologue` con `PS2_NO_LIMIT=1` sin splits ni caché, el cuadro vblank 30 baja de 93 a 55 `kDecode` (-40,9 %); en la corrida en tiempo real de 240 frames el gameplay avanza ligeramente distinto al no haber hitches de 58 ms.*

#### Perfilado exacto de chip (`PS2_GPU_BENCH=30,5`, RX 6600 Vulkan, `1×` y `3×`)

| Escena | Escala | Submits (Antes → Después) | `kDecode` cmds (Antes → Después) | GPU neto ms (Antes → Después) | `decode` ms (Antes → Después) |
|---|---:|---:|---:|---:|---:|
| `prologue` | `1×` | **50 → 1** | 93 → **57** (-38.7 %) | **2.62 → 1.48** (-43.5 %) | 0.23 → **0.15** |
| `prologue` | `3×` | **50 → 1** | 93 → **55** (-40.9 %) | **10.02 → 8.79** (-12.3 %) | **0.44 → 0.19** (-56.8 %) |
| `ch06` | `1×` | 1 → 1 | **212 → 65** (-69.3 %) | **1.89 → 1.51** (-20.1 %) | **0.44 → 0.16** (-63.6 %) |
| `ch06` | `3×` | 1 → 1 | **210 → 62** (-70.5 %) | 8.30 → **8.14** | **0.60 → 0.15** (-75.0 %) |
| `ch07` | `1×` | **63 → 1** | **171 → 67** (-60.8 %) | **2.56 → 1.41** (-44.9 %) | **0.32 → 0.15** (-53.1 %) |
| `ch07` | `3×` | **63 → 1** | **170 → 64** (-62.4 %) | **8.88 → 7.77** (-12.5 %) | **0.80 → 0.17** (-78.8 %) |
| `ch17` | `1×` | 1 → 1 | **148 → 75** (-49.3 %) | **1.87 → 1.53** (-18.2 %) | **0.33 → 0.20** (-39.4 %) |
| `ch17` | `3×` | 1 → 1 | **147 → 72** (-51.0 %) | 8.95 → 9.14 | **0.48 → 0.23** (-52.1 %) |
| `ch01` | `1×` | 1 → 1 | **120 → 69** (-42.5 %) | 1.66 → 1.68 | **0.26 → 0.16** (-38.5 %) |
| `ch01` | `3×` | 1 → 1 | **117 → 66** (-43.6 %) | 7.94 → 8.27 | **0.38 → 0.19** (-50.0 %) |
| `extra-soldados` | `1×` | 1 → 1 | **94 → 48** (-48.9 %) | **1.64 → 1.44** (-12.2 %) | **0.23 → 0.13** (-43.5 %) |
| `extra-soldados` | `3×` | 1 → 1 | **92 → 46** (-50.0 %) | 7.98 → 8.20 | **0.29 → 0.14** (-51.7 %) |

> **Observación sobre `p95` ~30 ms en tiempo real**: en corridas sin tope (`PS2_NO_LIMIT=1`), `ch06` a `3×` marca `p50=3,5 ms / p95=7,5 ms / max=11,6 ms / hitches33=0`. El `p95` de ~29–31 ms bajo ritmo real proviene del cadenciado del juego a 30 FPS (un cuadro 3D cada 2 vblanks de 60 Hz) acoplado al tamaño de búfer de audio SDL (`1024` muestras = `21,33 ms`), no de saturación de GPU.

---

## 3. Verificación de paridad visual, tests y parche

### 3.1 Paridad visual bit a bit (`PS2_PRESENT_DUMP`, `3×` 16:9)
Comparación SHA-256 exacta entre baseline (`2635083` + telemetría) y versión optimizada (`32 MiB` + ringfix + caché `kDecode` por banco CLUT):

| Escena | Frame(s) capturados | SHA-256 (último frame) | Resultado |
|---|---|---|---|
| `ch17` | `frame_14640.ppm`, `frame_14660.ppm` | `cd2ae0aab4aa4aa6...` | **EXACT MATCH** |
| `ch06` | `frame_13560.ppm` | `ebde0ab4f0cb75d2...` | **EXACT MATCH** |
| `ch01` | `frame_13020.ppm`, `frame_13060.ppm` | `cb67b8ce228c9f34...` | **EXACT MATCH** |
| `prologue` | `frame_08520.ppm`, `frame_08560.ppm` | `6d377abe6bfcddba...` | **EXACT MATCH** |
| `titlecard` | `frame_12060.ppm`, `frame_12110.ppm` | `790bad0261b36eeb...` | **EXACT MATCH** |
| `movie` | `frame_08820.ppm`, `frame_08860.ppm` | `fca1b7d31bea4163...` | **EXACT MATCH** |

### 3.2 Tests y validación del parche
- **10/10 tests C++ del runtime** (`ps2thbasetest`, `ps2savetest`, `ps2sifcmdtest`, `ps2vuregtest`, `ps2discinputtest`, `ps2iopboundstest`, `ps2spu2test`, `ps2disctest`, `ps2hdtextest`, `ps2eetrimtest`): **PASS**.
- **Backend CPU (`PS2_GS=cpu`)**: verificado en `ch06` hasta frame `13515` sin errores.
- **Parche reproducible**: `patches/ps2-native-recomp-sword.patch` regenerado contra `263508314076fda7837b51434222578331047273` y verificado con `git apply --check` limpio en worktree temporal.
- **Pendiente opcional (Windows iGPU D3D12)**: cuando se disponga del equipo Windows, re-ejecutar `PS2_GPU_BENCH=30,5` a `1×`/`3×` con `DXC` vs `FXC` para anexar las ganancias en iGPU (donde reducir `-45..75 %` de `kDecode` y `-98 %` de submits tiene aún mayor impacto).

### 3.3 Comandos de reproducción
```bash
# Reconstruir runtime y runner
cmake --build tools/ps2-native-recomp/build/runtime-native-* --parallel 12 --target ps2runtime
cmake --build tools/ps2-native-recomp/build/native-sword --parallel 12 --target ps2run

# Comparativa A/B (kill-switches):
#   Baseline equivalente: PS2_CACHE_MB=16 PS2_CACHE_WRAP_SPLIT=1 PS2_NO_DECODE_CACHE=1
#   Optimizado (default): sin variables extra (32 MiB + sin split + decode cache)
PS2_SCALE=3 PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_GPU_BENCH=30,5 PS2_NO_LIMIT=1 \
  tools/ps2-native-recomp/build/native-sword/ps2run \
  "$HOME/.local/share/OverEtheria/game/disc/SLES_537.68" \
  --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --memcard work/memcard-100.ps2 --load-state work/states/ch07.state \
  --window --frames 13660 --widescreen --hud-wide
```
