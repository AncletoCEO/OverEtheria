## ADDED Requirements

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
