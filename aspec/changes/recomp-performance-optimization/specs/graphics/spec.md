## ADDED Requirements

### Requirement: Camino rápido de muestreo en `sample_upscale` sin pérdida de calidad

Si se optimiza el shader de escalado 2D en tiempo de ejecución (`PS2_UPSCALE2D=1`,
`sample_upscale` en `gs.wgsl`), la optimización SHALL conservar la misma fórmula Catmull-Rom 4×4
con clamp a los 4 texels vecinos (anti-ringing) y SHALL mantener idéntico el comportamiento de
`PS2_UPSCALE2D=0`, `PS2_SCALE=1` y `PS2_GS=cpu`.

#### Scenario: Paridad visual tras optimizar `sample_upscale`

- **WHEN** se capturan FMV, diálogo y gameplay a `PS2_SCALE=2` y `PS2_SCALE=3` con
  `PS2_UPSCALE2D=1` antes y después de la optimización
- **THEN** las métricas de imagen (`scripts/upscale-metrics.py`, `scripts/hud-ghost-metrics.py`)
  coinciden con la línea base sin introducir grietas, damero ni ringing, y el tiempo de GPU en
  `PS2_GPU_PROFILE` / `PS2_GPU_BENCH` disminuye de forma medible

#### Scenario: Modos base intactos

- **WHEN** se corre con `PS2_UPSCALE2D=0`, `PS2_SCALE=1` o `PS2_GS=cpu`
- **THEN** la salida permanece byte-idéntica a la línea base anterior al cambio
