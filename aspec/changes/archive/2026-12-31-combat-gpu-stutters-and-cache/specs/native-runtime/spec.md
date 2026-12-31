# Delta Spec: native-runtime

## ADDED Requirements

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
