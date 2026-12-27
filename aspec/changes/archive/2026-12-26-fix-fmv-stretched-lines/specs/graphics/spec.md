# Spec: graphics

## ADDED Requirements

### Requirement: Malla de FMV sin grietas al escalar

El sistema SHALL rasterizar la malla de triángulos de 64×64 que compone el video `.PSS` sin
grietas ni dobles mezclas a lo largo de las diagonales compartidas, para todos los
multiplicadores internos soportados.

#### Scenario: FMV a escala interna 3×

- **WHEN** un FMV se dibuja con `PS2_SCALE=3` y se captura antes de la presentación
- **THEN** no aparecen píxeles oscuros a lo largo de las diagonales de 64×64 píxeles de
  framebuffer (la condición `(x+y) mod (64·scale)` no muestra grietas)

#### Scenario: FMV estirado a ancho completo

- **WHEN** el FMV completa el ancho en 16:9 con `--hud-wide`
- **THEN** no se ven líneas diagonales punteadas sobre la imagen del video

#### Scenario: Línea base 1× y 4:3 sin cambios

- **WHEN** se repite la captura en `PS2_SCALE=1` o en 4:3 con pillarbox
- **THEN** el resultado permanece igual al de la línea base anterior al cambio
