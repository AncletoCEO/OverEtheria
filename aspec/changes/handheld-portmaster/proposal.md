# Proposal: Port a handheld ARM64 con Banana Linux / PortMaster (Anbernic RG DS / RK3568)

## Problem

El objetivo del repo es un runtime nativo portable. Hoy solo se publica Windows/Linux
x86-64 y el port de consola planificado es PS Vita; falta evaluar una handheld Linux
como la **Anbernic RG DS (versión non-plus, 3 GB)** corriendo **Banana Linux (BananaOS)**:

- **Hardware y CFW**: RK3568, 4× Cortex-A55 @2.0 GHz (ARM64/NEON), 3 GB de RAM, dos
  pantallas IPS 4" 640×480, GPU Mali-G52. BananaOS/Banana Linux es una distribución
  ligera propia para la RG DS y la RG DS Plus (esta última con 1 GB y RK3568 también),
  derivada del trabajo de kernel/device trees de ROCKNIX, sin compositor tradicional,
  con frontend propio, emuladores adaptados y App Store. El dispositivo estará accesible
  por **SSH y SFTP** durante la fase de implementación para copiar builds/datos y
  recolectar logs y métricas.
- **Precedente medido en el dispositivo**: el usuario corre *Shadow of the Colossus* con
  un port basado en **Celosia** (recompilación estática PS2Recomp → C++ + renderer nativo
  SDL2+KMSDRM+GLES, rama R36S aarch64). En el fork de R36S (RK3326, Cortex-A35, más débil)
  Celosia reporta ~32 fps promedio / 33 mediano en una escena de gameplay y 60 fps en
  menús; en la RG DS (RK3568/A55) hay más margen. Esto indica que ARM64 + SDL2/KMSDRM +
  GLES (libmali) funciona en este entorno y que un build AOT es viable; conviene leer su
  `docs/R36S_PORT.md` como referencia (verificar licencia antes de reutilizar código).
- **El runtime pineado asume escritorio x86-64**:
  - `CMakeLists.txt` exige Clang y `scripts/fetch_wgpu.sh`/`fetch_sdl2.sh` traen binarios
    x86-64 de Windows en `third_party/`; si existe `libwgpu_native.a`, el build enlaza ese
    binario aunque el target sea ARM64.
  - El backend GPU es `wgpu-native` (Vulkan/D3D12); no hay binario aarch64 Linux prebuilt.
    Sin `PS2_GPU`, `host/window.cpp` presenta por SDL2 con el rasterizador de CPU
    (`runtime/src/gs/raster.cpp`), que sí es portable. BananaOS expone KMSDRM/GLES vía
    libmali (como aprovecha Celosia); un backend GLES nativo sería la alternativa a
    `wgpu` si el raster de CPU no alcanza.
  - `[ee-live]`/`[vu-live]` traducen y **compilan en runtime** con `dlopen` + clang; una
    handheld no trae compilador: el build debe ser 100 % AOT (como Vita).
  - Solo `menu.bin` está registrado en `games/sword/overlays/`; el prólogo ya medido usa
    `prg_player_0` y `mission01`. Sin AOT de los 24 módulos no vacíos de `OL.BIN` ni de
    los programas VU1 aparecerá `missing code`.
  - El modo carpeta abre los 87 archivos con `fopen` sin cerrarlos; conviene el pool LRU
    de 8 descriptores (ya planificado en `vita-native-port`).
- **Rendimiento incierto**: en escritorio el rasterizador de CPU + wgpu da 36–50 fps;
  en Cortex-A55 con AOT y raster de CPU no se sabe si el gameplay llega a un framerate
  jugable. Debe medirse antes de invertir en el paquete.
- **Empaquetado/legalidad**: hay que verificar cómo se lanzan apps en BananaOS y si
  PortMaster está disponible o es compatible; en cualquier caso un binario que enlaza el
  C++ recompilado del juego es obra derivada y no puede publicarse en el catálogo de
  PortMaster, en la App Store del CFW ni en releases del repo.
- **Validación**: no existe medición en handheld, ni save 100 % portable, ni un harness
  que automatice los escenarios (ver `runtime-validation`).

## Proposed change

Evaluar y, si los gates pasan, construir el port en fases con spikes medibles:

1. **Fase 0 — Spike ARM64 en PC y verificación del entorno**: confirmar modelo/CFW
   Banana Linux y versión, acceso SSH/SFTP, y mecanismo de lanzamiento (PortMaster/App
   Store/directo). Cross-compilar el runtime y el código generado para `aarch64-linux-gnu`
   (clang embebido en `tools/zig` o toolchain de BananaOS), con `PS2_GPU` desactivado
   salvo `libwgpu_native.a` aarch64; guardas para no enlazar libs x86-64. Ejecutar en
   qemu/contenedor aarch64 y registrar tamaño de binario, tiempo de build y RSS.
2. **Fase 1 — AOT y descriptores (compartido con Vita)**: generalizar el paquete AOT
   (`prepare-vita-aot.py` → script neutro por target) para los 24 módulos de `OL.BIN`,
   sus entradas y VU1; pool LRU de 8 `FILE*` con `PS2_DISC_FD_STATS=1` y tests.
3. **Fase 2 — Runtime handheld**: host SDL2 con pad (`SDL_GameController`), video 640×480,
   rutas/config por archivo o entorno, audio y quick menu; medir fps por escena (menú,
   cutscene, gameplay con save 100 %) y RSS en la RG DS real vía SSH/SFTP. Si el raster de
   CPU no alcanza: evaluar backend GLES/libmali (inspirado en Celosia) y/o wgpu-native
   aarch64 + Vulkan (Panfrost/PanVK); si tampoco, documentar el límite sin prometer jugable.
4. **Fase 3 — Paquete local para Banana Linux / PortMaster**: layout de port (script de
   lanzamiento, `port.json` si aplica, controles, iconos propios), flujo PC→microSD donde
   el usuario compila su propio binario con su ISO y copia el disco extraído, la memory
   card (save 100 % importado con `scripts/mc-import-psu.py`) y savestates. Sin contenido
   ni binarios derivados en git/releases.
5. **Fase 4 — Documentación, CI y cierre**: `docs/analysis/11-handheld.md` con hardware,
   CFW, toolchain, medidas y límites; CI de cross-compile del runtime y unitarios;
   revisión de `git status`; sincronizar spec `handheld-port` y archivar.

## Scope

**In of scope**

- Cross-compile ARM64 Linux del runtime y del código generado del usuario.
- AOT de overlays y VU1, y pool LRU de descriptores, compartidos con el port de Vita.
- Host SDL2, input, rutas/config y audio en handheld; evaluación de GLES/libmali si el
  raster de CPU es insuficiente.
- Medición de fps, frame-time y memoria en RG DS con Banana Linux, usando SSH/SFTP.
- Scripts de empaquetado para Banana Linux/PortMaster que solo contienen código propio,
  configuración y documentación; el binario derivado se compila localmente.
- CI de compilación ARM64 y tests sin contenido del juego.

**Out of scope**

- Publicar el binario derivado del juego (o el `.vpk`/paquete con código generado) en
  PortMaster, App Store de BananaOS, Releases o GitHub Pages.
- Portar el launcher de escritorio (ImGui) a la handheld.
- Emular PS2 completo o reemplazar al runtime nativo por PCSX2.
- Soportar todos los CFW/handhelds a la vez; primero RG DS + Banana Linux.
- Optimizaciones avanzadas antes del Gate 0/2.
- Usar la segunda pantalla de la RG DS como requisito.

## Risks

- **Rendimiento insuficiente**: RK3568 no es clase PS2 en emulación; GS/VU siguen
  emulados. *Mitigación*: Gate 0/2 con fps medidos; criterio explícito de "jugable" y
  decisión documentada de seguir, limitar o detener; referencia Celosia (RK3326 ~32 fps
  con renderer nativo, no con GS emulado).
- **wgpu-native no disponible para ARM64**: Mali-G52 vía Panfrost/PanVK puede no exponer
  Vulkan estable; BananaOS expone GLES vía libmali. *Mitigación*: M1 con raster de CPU +
  SDL2; GLES/Vulkan solo como optimización tras medir.
- **Mezcla de arquitecturas en el build**: libs x86-64 en `third_party/` o flags x86.
  *Mitigación*: guardas por `CMAKE_SYSTEM_PROCESSOR`/`__aarch64__`, fetch por target y
  CI de cross-compile.
- **Sin compilador en la handheld**: `[ee-live]`/`[vu-live]` no pueden correr.
  *Mitigación*: AOT completo con `--check`; el mismo trabajo de `vita-native-port` Fase 1.
- **CFW propia (BananaOS)**: mecanismo de lanzamiento (PortMaster/App Store/directo),
  librerías y permisos pueden diferir de ROCKNIX. *Mitigación*: Fase 0 con acceso SSH
  verifica cómo se lanza una app y qué libs hay; fallback de lanzamiento directo.
- **glibc/ABI**: el sysroot de Banana Linux debe ser compatible. *Mitigación*: sysroot/flags
  del sistema o musl/glibc estático según lo que permita; probar en el dispositivo.
- **Legalidad**: no se pueden distribuir binarios derivados; Celosia se usa solo como
  referencia (verificar licencia). *Mitigación*: entrega solo scripts/configuración; el
  usuario construye y aporta ISO/datos; guardrail de contenido en git y CI.

## Decisions

### handheld-target-rg-ds

- **memory_key**: `handheld-target-rg-ds`
- **Elección**: primer target handheld: Anbernic RG DS no-plus (RK3568, 4×A55, 3 GB RAM,
  640×480) con **Banana Linux (BananaOS)** y acceso SSH/SFTP durante la implementación.
- **Descartado**: empezar por RG DS Plus (1 GB) u otro SoC sin evidencias de RAM.
- **Justificación**: 3 GB de RAM dan margen al runtime recompilado y a la emulación;
  pantalla 4:3 y ARM64 estándar facilitan el bring-up; el dispositivo ya corre Celosia
  (SotC) y tiene acceso remoto.
- **Refs**: artículo sobre BananaOS (ver fuentes), `amarqs182/celosia` (`docs/R36S_PORT.md`),
  confirmación del usuario (2026-12-24).
- **Estado**: aceptada (2026-12-24; registrar versión exacta de Banana Linux en Fase 0).

### handheld-cfw-banana

- **memory_key**: `handheld-cfw-banana`
- **Elección**: soportar el lanzamiento en Banana Linux/PortMaster y usar GLES/libmali o
  SDL2 según lo que exponga la CFW; no asumir ROCKNIX/Batocera estándar.
- **Descartado**: asumir que PortMaster y sus rutas funcionan igual que en ROCKNIX.
- **Justificación**: BananaOS es una distro propia sin compositor, derivada de ROCKNIX;
  Celosia ya demuestra SDL2+KMSDRM+GLES en hardware RK3xxx similar.
- **Refs**: fuente BananaOS, `amarqs182/celosia`.
- **Estado**: propuesta (2026-12-24).

### handheld-aot-shared-vita

- **memory_key**: `handheld-aot-shared-vita`
- **Elección**: un único pipeline AOT y pool LRU compartido con `vita-native-port`, con
  nombre neutro y `--target`.
- **Descartado**: duplicar scripts por plataforma.
- **Justificación**: ambos targets carecen de compilador en runtime y tienen límites de
  descriptores; el trabajo es idéntico salvo empaquetado.
- **Refs**: `aspec/changes/vita-native-port/proposal.md`,
  `aspec/changes/vita-native-port/tasks.md` Fase 1.
- **Estado**: propuesta (2026-12-24).

### handheld-cpu-raster-first

- **memory_key**: `handheld-cpu-raster-first`
- **Elección**: M1 con `runtime/src/gs/raster.cpp` y SDL2; GLES/libmali o wgpu/Vulkan solo
  como optimización tras medir.
- **Descartado**: empezar portando wgpu-native a ARM64 o reescribir el renderer.
- **Justificación**: separa "arranca y se ve" de "corre rápido"; el backend CPU no
  depende de drivers GPU; si no alcanza, Celosia muestra que GLES/libmali es el camino
  viable en este hardware.
- **Refs**: `host/window.cpp` (camino `presenting through SDL`),
  `runtime/src/gs/raster.cpp`, `amarqs182/celosia`.
- **Estado**: propuesta (2026-12-24).

### handheld-cross-build

- **memory_key**: `handheld-cross-build`
- **Elección**: cross-compilar en PC para `aarch64-linux-gnu` usando el LLVM/Clang
  embebido en `tools/zig` o el sysroot de Banana Linux, con libs propias; sin compilar en
  la handheld.
- **Descartado**: compilar en la RG DS o publicar binarios derivados.
- **Justificación**: la handheld no tiene toolchain de build del juego; `tools/zig` ya está
  pineado y provee clang para los builtins del runtime; el usuario compila localmente y
  copia por SFTP/microSD.
- **Refs**: `tools.lock.toml` (`zig 0.15.1`), `CMakeLists.txt` (requisito Clang).
- **Estado**: propuesta (2026-12-24; verificar sysroot/glibc en Fase 0).

### handheld-local-distribution

- **memory_key**: `handheld-local-distribution`
- **Elección**: el repo y PortMaster solo reciben scripts, configuración y runtime no
  enlazado al código del juego; el usuario genera su binario y copia ISO/disco/save a la
  microSD (o por SFTP).
- **Descartado**: subir un paquete con `ps2run` compilado del juego.
- **Justificación**: el binario enlaza C++ recompilado derivado del juego; no es
  distribuible. Un port solo de código propio permite compartir instrucciones y script.
- **Refs**: `AGENTS.md` §Guardrails, `README.md` §Legal,
  `aspec/changes/vita-native-port/proposal.md` §Risks.
- **Estado**: propuesta (2026-12-24).
