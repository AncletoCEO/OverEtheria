# Spec: graphics

## ADDED Requirements

### Requirement: Muestreo de texturas sin patrón al escalar (PS2_SCALE > 1)

El sistema SHALL muestrear las texturas del GS en la GPU con la muestra de resolución de
juego de cada texel (capa de subpíxel 0), sin sumar la capa del subpíxel de destino a la
posición de muestreo, de modo que los buffers renderizados a escala (brillos, blur) y las
demás superficies no muestren una rejilla de período `PS2_SCALE` subpíxeles.

#### Scenario: Brillo del tutorial a escala > 1

- **WHEN** se reproduce el instante del tutorial «Defeat Almira.» / «While holding R1, keep
  facing the enemy.» con el savestate del usuario a `PS2_SCALE` 2–6
- **THEN** la región del brillo no muestra una rejilla de período `SCALE` subpíxeles (la
  amplitud entre fases de subpíxel queda en el ruido) y la imagen se acerca a la captura a
  `PS2_SCALE=1`

#### Scenario: Escala 1 sin cambios

- **WHEN** se ejecuta con `PS2_SCALE=1`
- **THEN** las capturas de tutorial, gameplay, diálogo, menú, selección de etapa y FMV son
  idénticas byte a byte antes y después del cambio

#### Scenario: Paridad con CPU y presentación independiente

- **WHEN** se compara con `PS2_GS=cpu` y con la ventana presentada en 16:9 con los filtros
  de presentación
- **THEN** el patrón no aparece en CPU ni lo introduce la presentación, y el cambio no toca
  `raster.cpp` ni `blit.wgsl`

#### Scenario: Otras escenas a escala > 1

- **WHEN** se ejecutan menú, selección de etapa y FMV a `PS2_SCALE=6`
- **THEN** las capturas son idénticas a las de antes del cambio; en gameplay y diálogo a
  escala la captura queda igual o más cerca de la referencia 1×
