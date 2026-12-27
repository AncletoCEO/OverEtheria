# Spec: graphics

## ADDED Requirements

### Requirement: HUD sin duplicados en área segura 4:3

El sistema SHALL componer cada elemento del HUD 2D una sola vez en la ventana virtual 4:3
centrada cuando el widescreen 16:9 está activo con HUD seguro, incluidas las capas que
muestrean el framebuffer de display.

#### Scenario: HUD de gameplay en 16:9

- **WHEN** se juega con `--widescreen` y HUD seguro en una escena con barras, nombre, tiempo
  y escudo
- **THEN** el HUD aparece una sola vez, en su posición y escala 4:3 dentro del área segura,
  sin una segunda copia fantasma desplazada o a escala 0,75

#### Scenario: Tiles de pantalla sobre el framebuffer

- **WHEN** el juego dibuja tiles `q=2` de pantalla que leen un framebuffer de display ya
  compuesto
- **THEN** esos tiles no se vuelven a comprimir y el HUD contenido en ellos no se duplica

#### Scenario: Modo extendido sin cambios

- **WHEN** se activa `--hud-wide`
- **THEN** el HUD ocupa el ancho completo con el mismo resultado que antes del cambio
