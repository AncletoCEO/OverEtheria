# Spec: graphics

## ADDED Requirements

### Requirement: Pasadas 2D de feedback en un solo batch

El sistema SHALL mantener las pasadas 2D de feedback sobre un buffer offscreen chico (dibujo
texturado que muestrea el mismo framebuffer que escribe) en un único batch de GPU con un
solo snapshot, sin partir el batch por tile, para que el modo de HUD a ancho completo
(`--hud-wide`) no pague cortes de batch y copias de snapshot por primitiva.

#### Scenario: Diálogo con HUD a ancho completo

- **WHEN** un diálogo dibuja sus pasadas de blur/glow `0x3F00`→`0x3F00` con `--widescreen --hud-wide`
- **THEN** los tiles de la pasada comparten batch (los cortes `drawn-under` del frame no
  crecen por tile y queda como mucho un snapshot por pasada) y el trabajo de chip del frame
  no incluye los despachos y snapshots extra por tile

#### Scenario: Resultado visual equivalente

- **WHEN** se comparan capturas del diálogo y del gameplay en 4:3 y en 16:9 `--hud-wide`
  antes y después
- **THEN** la región del blur/glow y el resto del frame son equivalentes dentro del umbral
  medido y no aparecen artefactos nuevos

#### Scenario: Otros modos y pases sin cambios

- **WHEN** se ejecutan menú, stage select, FMV, gameplay, 4:3 y 16:9 con HUD seguro y
  `PS2_GS=cpu`
- **THEN** el batching de los pases que no son self-feedback conserva el comportamiento
  anterior y las capturas de esos modos no regresan

#### Scenario: Coste medido

- **WHEN** se miden `PS2_GPU_BENCH` y los fps a 1×, 2× y 3× antes y después
- **THEN** se registra la tabla con la reducción de cortes/snapshots y fps y se documenta
  cuánto de la diferencia entre HUD seguro y ancho completo era intrínseca al fill 2D
