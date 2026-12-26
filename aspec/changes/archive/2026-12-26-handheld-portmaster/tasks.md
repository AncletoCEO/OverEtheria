# Tasks: Port a handheld ARM64 con Banana Linux / PortMaster (Anbernic RG DS / RK3568)

> Change `handheld-portmaster`. Cada fase valida primero en PC y luego en la handheld; la
> medición decide si se continúa. CFW confirmada: **Banana Linux (BananaOS)** en Anbernic
> RG DS non-plus (3 GB). En la fase de implementación el dispositivo es accesible por
> **SSH y SFTP** (copiar builds/datos y leer logs/métricas). El binario derivado del juego
> se compila localmente y nunca se versiona ni publica.
>
> **Estado 2026-12-26**: runtime ARM64, AOT de 24 overlays + VU1, empaquetador PortMaster,
> instalación y lanzamiento reales verificados en la consola. Medición y límites en
> `docs/analysis/11-handheld.md`. El backend **WebGPU sobre EasyPSP Mali Vulkan** corre
> con backpressure GPU (`PS2_GPU_SYNC_FRAMES=2`, timestamps off): menú ~14 fps (vs ~8 fps
> CPU), estado de gameplay ~2,7 fps (vs ~1,0 CPU), RSS estable ~270 MB; el crash rc=137
> de los primeros lanzamientos reales era OOM por cola GPU sin backpressure y quedó
> corregido. Cutscene, input físico y optimización a 30/60 fps siguen pendientes; no se
> declara jugable a velocidad completa.

## Fase 0 — Spike ARM64 en PC y verificación del entorno

- [x] Confirmar en la RG DS el modelo exacto (non-plus, 3 GB), la versión de Banana Linux
      y el acceso SSH/SFTP; registrar IP/puerto/usuario y comandos en
      `docs/analysis/11-handheld.md` (sin claves ni secretos).
- [x] Verificar en Banana Linux cómo se lanzan aplicaciones y si PortMaster está
      disponible o es compatible (App Store/frontend propio, rutas de datos y de
      emuladores); registrar fuente y hallazgos. Fallback: lanzamiento directo documentado.
- [ ] Revisar el port de referencia Celosia para R36S (`amarqs182/celosia`,
      `docs/R36S_PORT.md`, `ports/r36s/`): build SDL2+KMSDRM+GLES, libmali y layout en la
      SD; verificar su licencia antes de reutilizar cualquier código.
- [x] Cross-compilar el runtime para `aarch64-linux-gnu` (con `tools/zig` o sysroot de
      Banana Linux) con `PS2_GPU` desactivado; agregar guardas por arquitectura en
      `CMakeLists.txt` y scripts de fetch para no enlazar libs x86-64 de `third_party/`.
      Evidencia: `PS2_NO_GPU` en el parche; target `aarch64-linux-gnu.2.41
      -mcpu=cortex_a55`; SDL2 del dispositivo.
- [x] Cross-compilar los targets unitarios (`ps2vuregtest`, `ps2savetest`, etc.) y correrlos
      en qemu/contenedor aarch64; registrar resultados.
      Evidencia: `ps2spu2test` y `ps2disctest` aarch64 bajo qemu, 0 fallos; pool LRU
      máximo 8 FDs, 13 aperturas (`PS2_DISC_FD_STATS=1`). El resto de unitarios no se
      recompiló en esta pasada.
- [x] Cross-compilar el C++ generado del usuario (unidades + overlays ya registrados de
      audio) y enlazar `ps2run` aarch64; registrar tamaño del binario, tiempo de build y RSS.
      Evidencia: 478 unidades + 30 VU1; `ps2run` 491.734.376 B sin strip,
      `overetheria.aarch64` 80.202.016 B; RSS 34.460 kB en consola.
- [ ] Evaluar GLES/libmali y wgpu-native aarch64/Vulkan solo como nota (spike separado si
      el CPU raster no alcanza). Evidencia parcial: raster CPU medido en ~8–9 fps; límite
      documentado, spike GPU sin hacer.

**Gate 0**: binario `aarch64-linux-gnu` construido en PC que corre headless al menos 600
frames en un entorno aarch64 (qemu) sin crash, con entorno y mecanismo de lanzamiento
documentados; o decisión documentada de detener el port con la causa medida.
→ **Cumplido**: 600 frames en qemu, 0 crash, frame 500 y menú de video; también 600
frames headless en la consola real.

## Fase 1 — AOT compartido y disco portable

- [x] Generalizar el paquete AOT de `vita-native-port` a un script neutro
      (`scripts/prepare-aot.py`, `--target vita|linux-arm64`) que registra los 24 módulos
      no vacíos de `OL.BIN`, sus entradas y los programas VU1, con `--check`.
      Evidencia: 24 módulos, 34 imágenes, 587.466 entradas; `--check` OK; tests sintéticos
      4/4.
- [x] Implementar el pool LRU de 8 `FILE*` en `open_folder()` dentro del parche
      (`runtime/src/disc.cpp`) y el contador `PS2_DISC_FD_STATS=1`.
      Evidencia: `max 8 open (limit 8), 13 opens`, 0 failed en `ps2disctest`.
- [ ] Correr el recorrido menú → cutscene → primera misión en PC sin `[ee-live]` ni
      `[vu-live]` y sin `missing code`; repetir headless aarch64 (qemu).
      Evidencia parcial: AOT de los 24 overlays generado y arranque hasta el menú de video
      (600 frames) sin `missing code` en qemu y en la consola; falta cutscene/misión.
- [x] Usar los tests unitarios de `runtime-validation` (disco/descriptores) como gate.
      Evidencia: `ps2disctest` (pool LRU) y `ps2spu2test`, 0 fallos.

**Gate 1**: sin `missing code` en todo el recorrido con `[ee-live]`/`[vu-live]`
desactivados, en PC y en aarch64; máximo de descriptores ≤ 8 medido con
`PS2_DISC_FD_STATS=1`.
→ **Parcial**: AOT completo y pool ≤ 8 medidos; falta recorrido extendido cutscene/misión.

## Fase 2 — Runtime handheld y medición en RG DS

- [x] Agregar al host/config rutas y ajustes para handheld (directorio de datos del
      port/CFW, disc extraído, memory card, savestates, logs); sin argumentos obligatorios.
      Evidencia: `host/main.cpp` usa `gamedata/disc/SLES_537.68`/`SLPM_660.33` y
      `gamedata/memcard.ps2` con `--window --fullscreen` si no hay argumentos; el launcher
      pasa rutas explícitas.
- [ ] Verificar en Banana Linux: SDL2 con KMSDRM, ventana 640×480, pad como
      `SDL_GameController`, mapeo de 26 acciones / quick menu, audio por el dispositivo.
      Evidencia parcial: `run-port` + KMSDRM sin errores de pageflip; `[pad]
      retrogame_joypad (generic) in port 1`; audio ALSA entregó sonido; mapeo 26
      acciones/quick menu en la consola no ejercitado.
- [ ] Copiar el build local, el disco extraído y la memory card por SFTP/microSD; usar el
      save 100 % importado (`scripts/mc-import-psu.py`) para entrar a escenas y misiones sin
      el tutorial.
      Evidencia parcial: build, disco (88 archivos, MD5 0 diferencias) y memcard 100 %
      instalados y verificados; no se navegó a misiones en la consola.
- [ ] Ejecutar por SSH, capturar logs y medir frame-time/fps y RSS por escena (menú,
      cutscene, gameplay) con 1×; probar `PS2_SCALE` y filtros solo si hay margen.
      Registrar en `docs/analysis/11-handheld.md`.
      Evidencia (con fix de backpressure): menú ventana `run-port` 663 frames en 40,7 s
      (~14 fps típico; RSS plano ~270 MB; 0 OOM/watchdog/faults) vs CPU 1000 frames en
      124 s (~8,1 fps); gameplay `state-play` 90 frames en 37 s (~2,7 fps; RSS 356 MB
      pico → 225 MB estable) vs CPU 60 frames en 61 s (~1,0 fps); frame real a SDL max
      diff 2 vs CPU; perfil GPU ~13,5 ms/frame, resto CPU GS/emulación; cutscene e input
      físico pendientes.
      Corrección: las cifras previas (~24 fps menú, ~4,1 fps gameplay, RSS 1,4 GB) eran
      con cola GPU sin backpressure; los lanzamientos reales desde Ports murieron por OOM
      (rc=137, `mali OOM notifier` ~1 GB, RSS 2–3 GB). Se corrigió con
      `PS2_GPU_SYNC_FRAMES=2` + `PS2_GPU_TIMESTAMPS=0` en el launcher.
- [x] Si no hay framerate jugable: spike de backend GLES/libmali (referencia Celosia) y/o
      wgpu-native aarch64 + Vulkan/Panfrost; si tampoco, documentar el límite y el veredicto.
      Evidencia: **backend WebGPU (`gpu.cpp`) aarch64 con `wgpu-native` v29.0.1.1**
      enlazado estático y launcher EasyPSP Mali Vulkan (`mali_kbase` + `libvulkan.so.1`).
      Medido en la RG DS: menú acotado ~14 fps (headless sincronizado 600 frames 36 s,
      RSS 189 MB estable; frame 500 max diff 1), gameplay ~2,7 fps; GLES de wgpu sobre
      Panfrost funciona pero es más lento (~6,7 fps en 300 frames); frame real a SDL
      max diff 2 (0 píxeles >2). Caveat: `--frames-dir` en ventana usa single-thread
      (captura negra en segunda llamada síncrona); no afecta el camino normal.

**Gate 2**: en la RG DS real el juego arranca, muestra menú/cutscene/gameplay y responde a
input con audio, y las medidas de fps/RSS por escena están documentadas con veredicto de
jugabilidad (criterio explícito).
→ **Parcial**: arranque/menú/audio/pad, menú GPU ~14 fps y gameplay GPU ~2,7 fps (captura
3D correcta) medidos; crash OOM corregido con backpressure; cutscene e input físico
pendientes; gameplay aún no jugable a velocidad completa.

## Fase 3 — Paquete Banana Linux / PortMaster (sin contenido del juego)

- [x] Crear `packaging/handheld/` con el script de lanzamiento y el layout que use
      Banana Linux (PortMaster si aplica o App/directo del CFW), mapeo de controles,
      iconos propios y configuración; sin binarios derivados ni datos del juego.
      Evidencia: `OverEtheria.sh`, `port.json`, `gameinfo.xml`, README, `screenshot.png`,
      `icon.png` propios.
- [x] Crear `scripts/package-handheld.py` que, en la PC del usuario, empaquete el runtime
      compilado localmente + código generado del usuario + disco extraído + memory card en
      una carpeta lista para la microSD, con validación de que no falta nada.
      Evidencia: `--check` y `--zip`; valida ELF AArch64, `SLES_537.68`/`SLPM_660.33`,
      `OL.BIN`; tests 2/2.
- [x] Probar la instalación/lanzamiento en la RG DS (por SFTP o microSD), con datos en el
      directorio del port/CFW y persistencia de tarjeta, savestates y ajustes.
      Evidencia: `/data/roms/ports/OverEtheria.sh` + `overetheria/`; `run-port` rc=0,
      frames 500/900; `gamedata/keys.ini` persistente; panel y UI restaurados.
- [x] Revisar que el paquete generado no incluya ISO, `.bin`, `.elf`, `disc/`, memcards ni
      código generado en el repo; documentar el flujo PC→microSD/SFTP.
      Evidencia: `git status` sin contenido del juego; `work/dist/OverEtheria-PortMaster`
      (+ zip) queda ignorado, con launcher, metadatos, binario/disco/card locales y
      licencia MIT; flujo documentado en `docs/analysis/11-handheld.md`.

**Gate 3**: la RG DS ejecuta el juego desde el paquete/lanzador del CFW con el disco y save
del usuario, persiste datos y arranca de nuevo sin tocar el sistema; en git/releases solo
hay código propio, scripts y configuración.
→ **Parcial**: ejecuta y persiste con GPU (launcher restaura Panfrost/gobernadores); cutscene
e input físico pendientes de medición.

## Fase 4 — Documentación, CI y cierre

- [x] Documentar hardware, CFW Banana Linux, toolchain, layout en microSD, pasos,
      medidas y límites en `docs/analysis/11-handheld.md`.
- [x] Actualizar `README.md`/`README.es.md` y `docs/STATUS.md`/`docs/es/STATUS.md` con el
      estado handheld y el espejo correspondiente.
- [ ] Agregar job de CI de cross-compile aarch64 del runtime y unitarios (sin descargar
      contenido del juego).
- [ ] Correr la reproducción PC (Windows/Linux) y el harness de `runtime-validation` para
      descartar regresiones.
- [ ] Revisar `git status` (sin `.iso`, `.bin`, `.elf`, `.psu`, `.ps2`, `disc/`,
      `generated/`, capturas) y sincronizar el spec `handheld-port`; archivar el change.

**Gate 4**: documentación con comandos reproducibles, CI verde, sin contenido del juego en
git y spec sincronizado.
→ **Parcial**: documentación y status listos; CI aarch64, reproducción PC y cierre del
change pendientes.
