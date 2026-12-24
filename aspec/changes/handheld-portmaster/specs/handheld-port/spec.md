# Spec: handheld-port

> Capacidad nueva: ejecución nativa del juego en handhelds Linux ARM64 (primer target:
> Anbernic RG DS non-plus con Banana Linux/PortMaster), con build local del usuario y sin
> distribuir contenido ni binarios derivados.

## ADDED Requirements

### Requirement: Build ARM64 Linux reproducible

El sistema SHALL compilar el runtime y el código recompilado del usuario para
`aarch64-linux-gnu` desde una PC, sin mezclar librerías de otra arquitectura y sin
depender de un compilador en la handheld.

#### Scenario: Cross-compile limpio

- **WHEN** se compila para `aarch64-linux-gnu` con el toolchain pineado o el sysroot de
  Banana Linux
- **THEN** no se enlazan `third_party/wgpu-native` ni `SDL2` x86-64, y el build termina
  sin errores

#### Scenario: Sin compilador en runtime

- **WHEN** se corre el binario ARM64 con `[ee-live]`/`[vu-live]` desactivados
- **THEN** el juego recorre menú, cutscene y misión sin `missing code` ni invocar clang

### Requirement: Paquete AOT completo compartido

El sistema SHALL generar en PC el código AOT de los 24 módulos no vacíos de `OL.BIN` y de
los programas VU1 desde el mismo pipeline que Vita, con verificación previa.

#### Scenario: Módulo faltante

- **WHEN** falta un overlay o entrada en el paquete AOT
- **THEN** el script `--check` falla nombrando el módulo y lo que falta

#### Scenario: Stub vacío excluido

- **WHEN** se prepara el paquete AOT
- **THEN** `mission98.bin` (192 B de ceros) se excluye explícitamente

### Requirement: Disco y datos con descriptores acotados

El sistema SHALL leer el disco extraído con un pool LRU de 8 descriptores y soportar
lecturas reabiertas y relleno con ceros al pasar el final de archivo.

#### Scenario: 87 archivos

- **WHEN** el juego recorre el disco extraído completo en handheld
- **THEN** nunca hay más de 8 `FILE*` abiertos y las lecturas devuelven los bytes correctos

### Requirement: Host en Banana Linux

El sistema SHALL presentar video 640×480, recibir input del gamepad y reproducir audio
usando SDL2 y las APIs disponibles en Banana Linux (KMSDRM/GLES vía libmali si aplica),
sin argumentos obligatorios.

#### Scenario: Arranque desde el CFW/port

- **WHEN** el usuario lanza el juego desde el mecanismo de Banana Linux (PortMaster si
  aplica, o lanzamiento directo)
- **THEN** el juego usa el disco, la memory card, los savestates y los logs en el
  directorio de datos y abre la ventana

#### Scenario: Controles

- **WHEN** el usuario juega con el gamepad integrado
- **THEN** las acciones del juego (mover, atacar, cámara, pausa, menú rápido) responden
  según el mapeo documentado

### Requirement: Medición en hardware real

El sistema SHALL medir frame-time/fps y memoria por escena en la RG DS (con acceso
SSH/SFTP durante el desarrollo) y documentar un veredicto explícito de jugabilidad.

#### Scenario: Medición por escena

- **WHEN** se ejecutan menú, cutscene y gameplay (desde save 100 %)
- **THEN** se registran fps, frame-time y RSS en `docs/analysis/11-handheld.md` con el
  comando de reproducción

#### Scenario: Raster de CPU insuficiente

- **WHEN** el rasterizador de CPU no alcanza el criterio de jugabilidad
- **THEN** se documenta el límite y el resultado del spike GLES/libmali o GPU, sin
  declarar jugable sin evidencia

### Requirement: Distribución sin contenido ni binarios derivados

El sistema SHALL mantener el ISO, ELF, `.BIN`, `.PSS`, disco extraído, memory card,
savestates, código generado y binarios enlazados al juego fuera de git, releases,
PortMaster y la App Store del CFW; el usuario compila y aporta sus datos localmente.

#### Scenario: Paquete handheld propio

- **WHEN** se genera el paquete de lanzamiento del repo
- **THEN** solo contiene scripts de lanzamiento, controles, iconos y configuración propios

#### Scenario: Flujo PC→microSD del usuario

- **WHEN** el usuario ejecuta `scripts/package-handheld.py` con su ISO y su build local
- **THEN** obtiene una carpeta lista para la microSD/SFTP con binario, código generado,
  disco y memory card, y el repo queda limpio

#### Scenario: Revisión antes de commitear

- **WHEN** se ejecuta `git status --short` tras armar el paquete
- **THEN** no aparecen `.iso`, `.bin`, `.elf`, `.psu`, `.ps2`, `disc/`, `generated/` ni
  capturas
