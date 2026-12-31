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
estáticos y las funciones cortas (*frameless*) o no listadas en los CSV de símbolos
dentro del rango `.text` del overlay. Tanto las herramientas offline (`windows.py`)
como el runtime en vivo (`ee_live.cpp::trim_overlays`) SHALL preservar los archivos
`.bin` con cabecera `MWo3` sin expulsarlos por límites de ventanas dinámicas.

#### Scenario: Preservación de overlays `MWo3` en `ee_live.cpp::trim_overlays()`

- **WHEN** `games/<id>/overlays/` contiene los 24 overlays `MWo3` (incluidos los 22 que
  comparten base `0x154000`) y `[ee-live]` guarda una ventana dinámica nueva
- **THEN** `trim_overlays()` sólo recorta ventanas dinámicas no-`MWo3` y ninguno de los
  24 overlays `MWo3` registrados AOT es eliminado

#### Scenario: Cobertura de huecos en overlays de misión sin inflar con full-words

- **WHEN** `register-overlay.py --all --symbols-dir decomp/symbols` registra los 24
  overlays `MWo3` de `OL.BIN`
- **THEN** además de las entradas de `decomp/symbols/*.csv`, siembra prólogos y
  *return-starts* no-cero tras `jr ra` en los huecos no cubiertos de `.text`, cerrando
  las palabras de código reales faltantes (incluidas funciones *frameless* como `0x15B090`
  en `mission20.bin`) sin exigir sembrado palabra-a-palabra en los 24 módulos

#### Scenario: Registro agnóstico de símbolos para la versión japonesa (`SLPM_660.33`)

- **WHEN** `prepare-game.{sh,ps1}` prepara un ISO japonés (`SLPM_660.33` / `--game-id oz`)
- **THEN** no aplica `decomp/symbols/*.csv` (direcciones PAL) sobre el `OL.BIN` japonés y
  siembra los overlays JP mediante descubrimiento directo sobre el binario extraído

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

### Requirement: Cobertura AOT completa de `main` sin contaminación de `rodata`

El pipeline de preparación y `eerecomp` SHALL cubrir las funciones verificadas de
`decomp/symbols/main.csv`, los huecos de código reales dentro del `.text` principal de
`SLES_537.68` y las rutinas de inicialización post-rodata (`0x009F1880..0x009F2080`),
sin ejecutar barrido heurístico sobre el bloque de datos `rodata` (`0x8752D8..0x9F1880`).

#### Scenario: Sembrado de `main` con cota heurística sobre `rodata`

- **WHEN** `eerecomp` traduce `SLES_537.68` con las entradas sembradas por
  `seed-main-entries.py` y `--heuristic-end 0x8752D8`
- **THEN** las `8.815` funciones de `decomp/symbols/main.csv`, el hueco
  `0x006C1D5C..0x006C2528` y las rutinas en `0x009F1880..0x009F2080` quedan traducidas y
  registradas como entradas, y el rango `0x8752D8..0x9F1880` produce `0` entradas falsas
  y `0` `stop()` falsos

### Requirement: Auditoría reproducible de cobertura recompilada y telemetría de `vu::interpret`

El proyecto SHALL proveer un auditor reproducible (`scripts/audit-recomp-coverage.py`)
que verifique la cobertura AOT estática (`main`, 24 overlays `MWo3`, ausencia de `stop()`
en `rodata` y tabla VU1) y el runtime SHALL contabilizar las llamadas reales al
intérprete VU1 (`vu::interpret`) sin penalizar el camino compilado.

#### Scenario: Verificación AOT estricta sin compiladores en vivo

- **WHEN** se ejecuta `audit-recomp-coverage.py --static --check` sobre un build
  preparado y luego se corren las escenas validadas con `PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`
- **THEN** la auditoría estática pasa con 100 % de `main.csv` y 24/24 overlays `MWo3`,
  las escenas terminan con `missing code = 0` y el log informa el conteo exacto de
  `[vu1] interpret calls`

### Requirement: Precompilación AOT de microprogramas VU1 desde el ELF del usuario

El pipeline de preparación (`prepare-game.{ps1,sh}`) SHALL extraer y registrar AOT los
microprogramas VU1 presentes en el ELF del juego (`SLES_537.68`) mediante
`scripts/register-vu1.py` antes de compilar `ps2run`, usando un marcador versionado
`vu1/.registered`, para eliminar las ráfagas de compilación en vivo (`vu-live`) y la
ejecución interpretada de VU1 durante el primer gameplay en instalaciones limpias.

#### Scenario: Instalación nueva sin compilaciones `vu-live` en combate

- **WHEN** un usuario ejecuta `prepare-game` sobre su ISO por primera vez y luego entra en
  combate en los capítulos validados
- **THEN** `ps2run` registra estáticamente los microprogramas VU1 extraídos del ELF y el
  combate corre sin disparar compilaciones en vivo de `vu-live` ni caídas súbitas por el
  intérprete VU1

### Requirement: Registro AOT de overlays `MWo` e idempotencia al actualizar

`prepare-game.{ps1,sh}` SHALL versionar el marcador `overlays/.registered` (p. ej.
`v2-all-mwo-24`) y grabar el hash SHA-256 de `patches/ps2-native-recomp-sword.patch` en
`build/native-<id>/.patch-hash`, de modo que instalaciones creadas con versiones anteriores
al registro completo de los 24 overlays `MWo` actualicen sus overlays automáticamente al
re-preparar sin volver a extraer el ISO completo.

#### Scenario: Actualización desde una instalación vieja con sólo `menu.bin`

- **WHEN** un usuario que preparó el juego en `v0.1.10`–`v1.0.0` (con `overlays/.registered`
  vacío y sólo los `.bin` del menú) re-ejecuta `prepare-game`
- **THEN** el script detecta el marcador desactualizado, registra los 24/24 overlays `MWo`
  con `register-overlay.py --all`, recompila `ps2run` sin re-extraer `data/game/disc` y
  actualiza `.patch-hash`

### Requirement: Resumen de rendimiento al cierre de sesión (`[perf-summary]`)

El runtime SHALL emitir una línea de resumen `[perf-summary]` al finalizar la ejecución
(visible en `game.log`) reportando cuadros totales, percentiles `p50`/`p95` de tiempo de
cuadro, cantidad de hitches `>33,4 ms`, submits mid-frame, esperas bloqueantes de `ee-live`
y compilaciones de `vu-live`, sin impacto medible en el rendimiento por cuadro.

#### Scenario: Diagnóstico inmediato desde `game.log` tras una sesión de juego

- **WHEN** un usuario juega una sesión en Windows o Linux y cierra el juego
- **THEN** `game.log` contiene la línea `[perf-summary]` y el desglose de motivos de
  `submit()`, permitiendo distinguir si eventuales caídas provinieron de GPU, `ee-live`,
  `vu-live` o `g_cache_ring`
