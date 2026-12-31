# Design: Reducción de stutters GPU en combate 3D (`g_cache_ring`, glow/snapshot y telemetría)

## 1. Instrumentación de motivos de `submit()` y resumen `[perf-summary]`

### 1.1 Contadores por call-site en `gpu.cpp`
Añadir un enum ligero `SubmitReason` (`kSubmitPresent`, `kSubmitFlush`, `kSubmitCacheWrap`, `kSubmitClutFull`, `kSubmitHdEvict`, `kSubmitWaitIdle`, `kSubmitDownload`) y un array `std::uint64_t g_submit_reasons[kSubmitReasons]` (un incremento entero por submit, 0 ns de overhead):
- Se imprime junto a `[gpu] N submits, ...` al cerrar la ejecución, identificando de inmediato si los submits mid-frame vienen de `g_cache_ring`, `kClutSlots` o `flush()` en vblanks de 25 Hz.

### 1.2 Resumen final `[perf-summary]` (`host/window.cpp` / `runtime/src/gs/gpu/gpu.cpp`)
Mantener un histograma fijo de 64 cubetas de frame-time (o ring de muestras en ms) más contadores de hitches `>33,4 ms`, `mid_frame_submits`, `ee_live_waits` y `vu_live_compiles`, e imprimir una línea al salir:
```text
[perf-summary] frames=5049 p50=19.8ms p95=24.1ms hitches33=2 mid_submits=0 ee_waits=0 vu_compiles=0
```
Sin allocaciones dinámicas en el bucle caliente y sin ruido durante el juego (sólo al terminar).

## 2. Eliminación de splits mid-frame en `g_cache_ring` (`gpu.cpp:1355-1370`)

### 2.1 Comportamiento actual
Cuando `g_cache_ring` se llena durante una ráfaga de uploads y `g_cache_ring.front().used == g_serial`, `queue_upload()` llama a `emit_all(); submit(nullptr);` para poder expulsar la entrada más vieja y cachear el upload nuevo.

### 2.2 Alternativas a medir A/B
1. **Fallback a `g_arena` sin `submit(nullptr)`**: si `g_cache_ring.front().used == g_serial`, **no** partir el frame con `submit(nullptr)`; simplemente dejar `source = 0` y poner ese upload en `g_arena` (que se limpia al final del frame normal) y reintentar el cacheo en el siguiente frame. Coste de memoria: **0 bytes extra**.
2. **Aumentar `kCacheWords`** (p. ej. `8u << 20` = `32 MiB` o `16u << 20` = `64 MiB`, configurable con `PS2_CACHE_MB`): mantiene mayor tasa de hit en niveles con muchas texturas por cuadro.
3. Medir ambas alternativas (y su combinación) sobre el mismo replay/savestate de combate intenso registrando `submits`, `arena_bytes`, `p50/p95/p99` y hitches.

## 3. Análisis y optimización de hotspots GPU de combate 3D (`gpu.cpp`, `gs.wgsl`)

### 3.1 Desglose objetivo con `PS2_GPU_BENCH` y `PS2_BATCH_LOG=1`
Medir cuadros reales de combate con magia, Overdrive y partículas (RX 6600 a `3×`/`6×` y Windows UHD 620 a `1×`/`3×`):
- **Pasadas `snapshot`**: verificar si `snapshot_batch()` copia regiones más amplias de lo necesario o si páginas idénticas se copian repetidamente en pases consecutivos de glow `3F00`/`3E00`.
- **Pasadas `decode`**: verificar si texturas ya decodificadas en `g_decoded` en el mismo submit (sin writes solapados) se están re-decodificando en cada batch (`g_decoded_used` crece hasta 16 MiB por submit; `298.509` decodes en 5.049 frames = `59` decodes/frame!). Hoy `plan_decodes()` sólo deduplica **dentro de un mismo batch**, no entre los ~15–43 batches del mismo frame/submit!
  - **Oportunidad concreta**: caché de `DecodedEntry` válida a lo largo de todo el submit (invalidada sólo cuando un `upload`/`raster`/`copy` escribe sobre las páginas de la textura o cambia `clut_gen`), evitando re-decodificar las mismas texturas de escenario/personaje entre batches consecutivos del mismo frame.
- **Shaders D3D12 en Windows (`DXC` vs `FXC`)**: comparar tiempos de `PS2_GPU_BENCH` en Windows con y sin `third_party/dxc` (`dxcompiler.dll` + `dxil.dll`).
