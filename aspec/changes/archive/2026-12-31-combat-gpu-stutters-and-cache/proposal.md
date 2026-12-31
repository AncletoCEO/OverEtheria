# Proposal: Reducción de stutters GPU en combate 3D (`g_cache_ring`, pases glow/snapshot y telemetría de hitches)

## Problem

Incluso en hardware dedicado moderno (AMD Radeon RX 6600 sobre Vulkan) a escala moderada (`PS2_SCALE=3`) y **sin ningún evento de `ee-live` ni `vu-live`**, los logs reales de juego muestran bajones bruscos de FPS en mitad de la partida:

- Evidencia directa en `~/.local/share/OverEtheria/quick/logs/ps2run_2026-12-30_11-14-35.log` (sesión real de 85 s en RX 6600 a `3×`):
  - **`19,01 s` de `85,05 s`** (22 % de la sesión) corrieron por debajo de tiempo real con estiramiento de audio hasta **`x5.00` (~10 fps)**.
  - Se emitieron **`6.400` submits para `5.049` displays** (**`+1.351` submits extra a mitad de frame**), junto a `145.240` `upload` (`~29`/frame), `14.300` `snapshot` (`2,8`/frame) y `298.509` `decode` (`59`/frame).
- Evidencia adicional en `ps2run_2026-12-29_11-45-29.log` (sesión real de 315 s): `20.245` submits para `18.894` displays (`+1.351` submits extra), `832.889` `upload`, `seen = 58.744`, `cache = 295`.
- Causas medidas en `runtime/src/gs/gpu/gpu.cpp` y `gs.wgsl`:
  1. **Ring de caché de texturas `g_cache_ring` de sólo `16 MiB` (`kCacheWords = 4u << 20`)**: cuando el ring da la vuelta con entradas usadas en el mismo `g_serial` (`gpu.cpp:1364`), fuerza `emit_all(); submit(nullptr);` en mitad del cuadro, partiendo batches, vaciando el pipeline GPU y disparando picos de latencia.
  2. **Picos de overdraw en pases de glow/blur y `snapshot` en combate 3D**: en `PS2_GPU_BENCH`, el pase de composición de glow (`0.157`: área `851.400` px = `3,7×` pantalla completa) consume `4,36 ms` solos en RX 6600 a `6×`, más ~25 pases de ping-pong `3F00`/`3E00` (`~3,5 ms`) y `10` `snapshot` de hasta `1,18 M` words/frame. En combates con magia/partículas/combos —especialmente en iGPU Windows (DDR4) o con D3D12/FXC— este overdraw satura el ancho de banda del buffer atómico `vram` (`36 MiB` a `3×`, `144 MiB` a `6×`).
  3. **Falta de resumen de rendimiento en `game.log` y de evaluación `DXC` vs `FXC` en Windows**: cuando un usuario de Windows reporta bajones "de la nada", el log normal no resume p50/p95/hitches/submits extra/compilaciones en vivo, y en Windows `wgpu-native` compila `gs.wgsl` con FXC cuando `third_party/dxc` no está presente.

## Proposed change

1. **Perfilar y eliminar los submits extra a mitad de frame (`gpu.cpp`)**:
   - Instrumentar y medir la causa exacta de los `+1.351` `submit(nullptr)` (`g_cache_ring` wrap, `g_clut_loads`, `g_hd_lru` u otros).
   - Evaluar y medir A/B el aumento de `kCacheWords` (p. ej. `16 MiB → 32/64 MiB`) y/o evitar `submit(nullptr)` mid-frame cuando el ring no puede expulsar (cayendo limpiamente al buffer `g_arena` del frame actual en lugar de partir el submit en dos!).
2. **Medir y optimizar picos GPU de combate 3D (`gpu.cpp`, `gs.wgsl`)**:
   - Perfilar con `PS2_GPU_BENCH` y `PS2_HITCH_LOG=20` escenas reales de combate intenso (magia, Overdrive, múltiples enemigos, pases glow `3F00`/`3E00` y `snapshot`) a `1×`/`3×`/`6×`.
   - Evaluar optimizaciones exactas o seguras medidas con paridad visual (p. ej. reducir copias redundantes en `snapshot_batch`, optimizar pases `raster` con pocos triángulos de gran área/glow en `gs.wgsl`, o evitar re-decodificaciones innecesarias entre pases del mismo frame).
   - Medir en Windows D3D12 la diferencia real entre **FXC vs DXC** (`dxcompiler.dll`) en `gs.wgsl` a `1×` y `3×`.
3. **Resumen ligero de salud de frame al cerrar sesión (`game.log`)**:
   - Imprimir una única línea final `[perf-summary]` en `stderr`/`game.log` (coste cero por frame: sólo contadores acumulados) con `frames`, `submits` (y cuántos fueron mid-frame), `p50/p95` ms, `hitches > 33 ms`, `ee-live`, `vu-live` y `audio ran dry`, para que cualquier reporte de usuario en Windows o Linux traiga diagnóstico accionable de inmediato.

## Out of scope

- Recortar efectos visuales (glow/partículas) de forma destructiva sin opt-in explícito ni romper la fidelidad bit a bit por defecto.
- Cambiar el modelo de render compute de `ps2-native-recomp` por un backend nativo D3D12/Vulkan tradicional (eso pertenece a la fase 6 de `docs/roadmap.md`).
- Precompilación AOT de VU1 y actualización de overlays (cubiertos en `aspec/changes/runtime-upgrade-and-vu1-aot/`).

## Risks & open questions

1. **¿De los `+1.351` submits extra, cuántos son por `g_cache_ring` y cuántos por `flush()` de vblank sin `present()`?** En Fase 1 debemos desglosar cada `submit()` por motivo (contadores por call-site) antes de cambiar `kCacheWords`.
2. **Presupuesto de VRAM en iGPUs de Windows (4–8 GB compartidos)**: subir `kCacheWords` de 16 a 64 MiB añade `+48 MiB` de VRAM/RAM (+ copia CPU `g_cache_copy`); validar que simplemente caer a `g_arena` sin `submit(nullptr)` (0 MB extra!) no sea igual o mejor.
3. **Paridad visual en combate 3D**: toda optimización en `gpu.cpp`/`gs.wgsl` debe pasar verificación SHA-256 / pixel-parity en `PS2_PRESENT_DUMP` y los 9 tests de runtime C++.
