# Spec: native-runtime

> Capacidad: runtime de recompilación nativo, con overlays y backends de
> plataforma. El contenido del juego lo aporta el usuario; el repo solo lleva código.

## Requirements

### Requirement: Build reproducible

El sistema SHALL construir el ejecutable nativo desde el ISO del usuario con un
toolchain pineado y un fork del runtime en un commit fijo, sin pasos manuales
ocultos.

#### Scenario: Build de cero

- **WHEN** se ejecuta el comando de build con un ISO válido y el commit pineado
- **THEN** se generan el C++ recompilado, se corre el splitter y se produce el
  ejecutable, con las versiones de toolchain registradas

#### Scenario: Gate del CSV

- **WHEN** el mapa de funciones de un módulo tiene funciones truncadas o sombreadas
- **THEN** el build falla antes de compilar y reporta el módulo y el rango

### Requirement: Soporte de overlays `MWo`

El sistema SHALL registrar los módulos `MWo` de `OL.BIN` en su dirección de carga y
servir su código traducido cuando el juego salta a él, incluidos sus inicializadores
estáticos.

#### Scenario: Registro de una ventana de código

- **WHEN** el ELF no declara una ventana en la dirección donde el juego carga
  `menu.bin` (`0x100000`)
- **THEN** el pipeline la crea como `PT_LOAD` sin contenido y registra una imagen del
  overlay en esa base

#### Scenario: Imagen que coincide con RAM

- **WHEN** el juego carga un overlay *verbatim* en su base
- **THEN** la imagen registrada incluye la cabecera `MWo3` y coincide palabra a palabra
  con la RAM, de modo que las comprobaciones de contenido del runtime pasan

#### Scenario: Rango de texto desde la cabecera

- **WHEN** la imagen de overlay trae texto y data
- **THEN** el traductor analiza como código sólo el rango de texto que declara la
  cabecera y usa la data como tabla de punteros

#### Scenario: Función que sólo conoce una tabla de runtime

- **WHEN** el juego llama a una función corta que no aparece en ninguna palabra ni en
  ningún `jal`
- **THEN** la entrada se siembra por su prólogo o por el rango de texto del overlay y
  el juego no se detiene con `missing code`

#### Scenario: Dos módulos con la misma base

- **WHEN** se carga `menu.bin` después de `prg_player_0.bin` (ambos en `0x100000`)
- **THEN** el runtime usa la imagen cuyo contenido coincide con RAM y descarta la
  anterior

### Requirement: Traducción en runtime

El runtime SHALL mantener la traducción en vivo (`[ee-live]`/`[vu-live]`) en escritorio
pero SHALL poder ejecutarse sin compilador en runtime cuando el target no lo tenga.

#### Scenario: Ejecución sin compilador

- **WHEN** se corre con la traducción en vivo desactivada y el paquete AOT completo
- **THEN** el recorrido menú → cutscene → misión no emite `missing code`

### Requirement: Menú visible

El sistema SHALL presentar un frame con contenido RGB cuando el juego alcanza el
menú, sin parches de triage activos.

#### Scenario: Frame de menú con píxeles

- **WHEN** el juego alcanza el menú con los triages apagados
- **THEN** el frame presentado tiene `rgbNZ > 0` y se corresponde con el menú real

### Requirement: Backend de plataforma aislado

El sistema SHALL separar el core del runtime (memoria, scheduler, overlays, GS/VU)
de los backends de render, audio, input, filesystem y tiempo, para que un target
nuevo solo implemente esos backends.

#### Scenario: Build en dos plataformas

- **WHEN** se compila el mismo commit en Windows y Linux
- **THEN** ambos builds producen el mismo comportamiento lógico y los mismos logs de
  arranque

#### Scenario: Backend nulo

- **WHEN** se ejecuta con el backend nulo/headless
- **THEN** el juego arranca y corre sin ventana ni audio, y el core no falla por
  APIs de plataforma

### Requirement: Contenido del juego fuera del repo

El sistema SHALL mantener fuera de git y de los artefactos públicos el ISO, ELF, `.BIN`,
`.PSS`, memory cards, `.psu`, savestates, capturas, WAV y código generado.

#### Scenario: Revisión previa al commit

- **WHEN** se ejecuta `git status --short` tras correr el harness
- **THEN** no aparecen archivos de contenido del juego ni derivados

### Requirement: Suite reproducible de medición de rendimiento

El proyecto SHALL disponer de una suite de benchmark reproducible (`scripts/perf-bench.py`) que
mida el throughput real en modo ventana multihilo (sin forzar ejecución en un solo hilo por
`--frames-dir`), registrando al menos fps promedio, percentiles p50/p95/p99 de tiempo de frame,
conteo de hitches, perfilado por subsistema (EE, VU1, GS/GPU, IOP/SPU2) y metadatos de hardware
y energía en un artefacto JSON fuera de git (`work/perf/`).

#### Scenario: Comparativa A/B válida en ventana multihilo

- **WHEN** se ejecuta `scripts/perf-bench.py` sobre una escena de savestate con repeticiones
- **THEN** la corrida se ejecuta con el camino multihilo activo, desacoplada del límite de audio
  cuando se solicita (`PS2_NO_LIMIT=1`), y produce un JSON con mediana de fps, p95/p99 de frame
  time y conteo de hitches junto al comando exacto de reproducción

#### Scenario: Perfilado de cuellos de botella sin reconstruir

- **WHEN** se habilitan `PS2_PROFILE`, `PS2_GPU_PROFILE`, `PS2_VU_TIME`, `PS2_IOP_LOAD` o
  `PS2_QUEUE_STATS` sobre el binario Release con símbolos COFF
- **THEN** los reportes identifican las funciones/programas/pases dominantes de cada subsistema
  para justificar cualquier optimización posterior

### Requirement: Cobertura AOT de overlays y VU1 sin stalls en gameplay

El build nativo del juego SHALL poder registrar de forma AOT los módulos `MWo` de `OL.BIN` y los
microprogramas VU1 conocidos de las misiones validadas, evitando que dependan de compilación en
vivo (`-O0`/`-O1`) y eliminando sus stalls durante el gameplay.

#### Scenario: Transición a misión sin compilación en vivo

- **WHEN** el juego carga un overlay de misión o un programa VU1 cubierto por el paquete AOT
- **THEN** el log no emite compilaciones nuevas de `[ee-live]`/`[vu-live]` ni marcadores `fast`
  pendientes y el overlay ejecuta código compilado a `-O3` con acceso directo a `g_ram`

### Requirement: Invariante de determinismo numérico en optimizaciones EE

Toda optimización de flags de compilación, LTO, PGO, codegen o despacho SHALL preservar
`-ffp-contract=off` (sin `-ffast-math` ni FMA implícito) y SHALL mantener consistencia con la
invalidación de overlays en RAM.

#### Scenario: Cambio de overlay con caché de dispatch activa

- **WHEN** se reemplaza o agrega un módulo en una ventana de código (`0x100000`/`0x154000`)
- **THEN** la caché de `dispatch()` se invalida y el runtime ejecuta el código correspondiente al
  contenido vigente en RAM sin `missing code` ni saltos a un módulo obsoleto

#### Scenario: Validación de redondeo de punto flotante y VU

- **WHEN** se habilita una optimización de compilación o codegen (p. ej. ThinLTO, `-march` o PGO)
- **THEN** la configuración conserva `-ffp-contract=off` y los tests del runtime (`ps2vuregtest`
  y autotests aplicables) pasan sin nuevas divergencias
