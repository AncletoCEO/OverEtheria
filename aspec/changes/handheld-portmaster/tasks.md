# Tasks: Port a handheld ARM64 con Banana Linux / PortMaster (Anbernic RG DS / RK3568)

> Change `handheld-portmaster`. Cada fase valida primero en PC y luego en la handheld; la
> medición decide si se continúa. CFW confirmada: **Banana Linux (BananaOS)** en Anbernic
> RG DS non-plus (3 GB). En la fase de implementación el dispositivo es accesible por
> **SSH y SFTP** (copiar builds/datos y leer logs/métricas). El binario derivado del juego
> se compila localmente y nunca se versiona ni publica.

## Fase 0 — Spike ARM64 en PC y verificación del entorno

- [ ] Confirmar en la RG DS el modelo exacto (non-plus, 3 GB), la versión de Banana Linux
      y el acceso SSH/SFTP; registrar IP/puerto/usuario y comandos en
      `docs/analysis/11-handheld.md` (sin claves ni secretos).
- [ ] Verificar en Banana Linux cómo se lanzan aplicaciones y si PortMaster está
      disponible o es compatible (App Store/frontend propio, rutas de datos y de
      emuladores); registrar fuente y hallazgos. Fallback: lanzamiento directo documentado.
- [ ] Revisar el port de referencia Celosia para R36S (`amarqs182/celosia`,
      `docs/R36S_PORT.md`, `ports/r36s/`): build SDL2+KMSDRM+GLES, libmali y layout en la
      SD; verificar su licencia antes de reutilizar cualquier código.
- [ ] Cross-compilar el runtime para `aarch64-linux-gnu` (con `tools/zig` o sysroot de
      Banana Linux) con `PS2_GPU` desactivado; agregar guardas por arquitectura en
      `CMakeLists.txt` y scripts de fetch para no enlazar libs x86-64 de `third_party/`.
- [ ] Cross-compilar los targets unitarios (`ps2vuregtest`, `ps2savetest`, etc.) y correrlos
      en qemu/contenedor aarch64; registrar resultados.
- [ ] Cross-compilar el C++ generado del usuario (unidades + overlays ya registrados de
      audio) y enlazar `ps2run` aarch64; registrar tamaño del binario, tiempo de build y RSS.
- [ ] Evaluar GLES/libmali y wgpu-native aarch64/Vulkan solo como nota (spike separado si
      el CPU raster no alcanza).

**Gate 0**: binario `aarch64-linux-gnu` construido en PC que corre headless al menos 600
frames en un entorno aarch64 (qemu) sin crash, con entorno y mecanismo de lanzamiento
documentados; o decisión documentada de detener el port con la causa medida.

## Fase 1 — AOT compartido y disco portable

- [ ] Generalizar el paquete AOT de `vita-native-port` a un script neutro
      (`scripts/prepare-aot.py`, `--target vita|linux-arm64`) que registra los 24 módulos
      no vacíos de `OL.BIN`, sus entradas y los programas VU1, con `--check`.
- [ ] Implementar el pool LRU de 8 `FILE*` en `open_folder()` dentro del parche
      (`runtime/src/disc.cpp`) y el contador `PS2_DISC_FD_STATS=1`.
- [ ] Correr el recorrido menú → cutscene → primera misión en PC sin `[ee-live]` ni
      `[vu-live]` y sin `missing code`; repetir headless aarch64 (qemu).
- [ ] Usar los tests unitarios de `runtime-validation` (disco/descriptores) como gate.

**Gate 1**: sin `missing code` en todo el recorrido con `[ee-live]`/`[vu-live]`
desactivados, en PC y en aarch64; máximo de descriptores ≤ 8 medido con
`PS2_DISC_FD_STATS=1`.

## Fase 2 — Runtime handheld y medición en RG DS

- [ ] Agregar al host/config rutas y ajustes para handheld (directorio de datos del
      port/CFW, disc extraído, memory card, savestates, logs); sin argumentos obligatorios.
- [ ] Verificar en Banana Linux: SDL2 con KMSDRM, ventana 640×480, pad como
      `SDL_GameController`, mapeo de 26 acciones / quick menu, audio por el dispositivo.
- [ ] Copiar el build local, el disco extraído y la memory card por SFTP/microSD; usar el
      save 100 % importado (`scripts/mc-import-psu.py`) para entrar a escenas y misiones sin
      el tutorial.
- [ ] Ejecutar por SSH, capturar logs y medir frame-time/fps y RSS por escena (menú,
      cutscene, gameplay) con 1×; probar `PS2_SCALE` y filtros solo si hay margen.
      Registrar en `docs/analysis/11-handheld.md`.
- [ ] Si no hay framerate jugable: spike de backend GLES/libmali (referencia Celosia) y/o
      wgpu-native aarch64 + Vulkan/Panfrost; si tampoco, documentar el límite y el veredicto.

**Gate 2**: en la RG DS real el juego arranca, muestra menú/cutscene/gameplay y responde a
input con audio, y las medidas de fps/RSS por escena están documentadas con veredicto de
jugabilidad (criterio explícito).

## Fase 3 — Paquete Banana Linux / PortMaster (sin contenido del juego)

- [ ] Crear `packaging/handheld/` con el script de lanzamiento y el layout que use
      Banana Linux (PortMaster si aplica o App/directo del CFW), mapeo de controles,
      iconos propios y configuración; sin binarios derivados ni datos del juego.
- [ ] Crear `scripts/package-handheld.py` que, en la PC del usuario, empaquete el runtime
      compilado localmente + código generado del usuario + disco extraído + memory card en
      una carpeta lista para la microSD, con validación de que no falta nada.
- [ ] Probar la instalación/lanzamiento en la RG DS (por SFTP o microSD), con datos en el
      directorio del port/CFW y persistencia de tarjeta, savestates y ajustes.
- [ ] Revisar que el paquete generado no incluya ISO, `.bin`, `.elf`, `disc/`, memcards ni
      código generado en el repo; documentar el flujo PC→microSD/SFTP.

**Gate 3**: la RG DS ejecuta el juego desde el paquete/lanzador del CFW con el disco y save
del usuario, persiste datos y arranca de nuevo sin tocar el sistema; en git/releases solo
hay código propio, scripts y configuración.

## Fase 4 — Documentación, CI y cierre

- [ ] Documentar hardware, CFW Banana Linux, toolchain, layout en microSD, pasos,
      medidas y límites en `docs/analysis/11-handheld.md`.
- [ ] Actualizar `README.md`/`README.es.md` y `docs/STATUS.md`/`docs/es/STATUS.md` con el
      estado handheld y el espejo correspondiente.
- [ ] Agregar job de CI de cross-compile aarch64 del runtime y unitarios (sin descargar
      contenido del juego).
- [ ] Correr la reproducción PC (Windows/Linux) y el harness de `runtime-validation` para
      descartar regresiones.
- [ ] Revisar `git status` (sin `.iso`, `.bin`, `.elf`, `.psu`, `.ps2`, `disc/`,
      `generated/`, capturas) y sincronizar el spec `handheld-port`; archivar el change.

**Gate 4**: documentación con comandos reproducibles, CI verde, sin contenido del juego en
git y spec sincronizado.
