# Spec: graphics

## ADDED Requirements

### Requirement: Diálogos 2D sin costuras añadidas en área segura

El sistema SHALL componer el cuadro de texto, los retratos y los paneles 2D de diálogo en el
área segura 4:3 sin introducir costuras que no estén en la referencia 4:3 de la misma
escena, aunque el propio juego dibuje líneas o efectos (por ejemplo un haz de luz detrás
del panel translúcido o una tira de borde de 1 px) que la referencia 4:3 también muestra.

#### Scenario: Diálogo de dos retratos en 16:9 contra la referencia 4:3

- **WHEN** se muestra un diálogo con dos retratos en 16:9 con HUD seguro y se compara su área
  2D con la misma escena capturada en 4:3
- **THEN** el área 2D comprimida ×0,75 coincide con la referencia 4:3 (diferencia media
  menor de 4/255 por remuestreo) y no aparece ninguna columna ni fila de costura que no
  esté ya en la referencia 4:3

#### Scenario: Referencia 4:3 con líneas propias del juego

- **WHEN** la misma escena de diálogo se captura en 4:3
- **THEN** las líneas que ya existen en esa referencia 4:3 (haz de luz 3D tras el panel
  translúcido, tira de borde de 1 px) se conservan igual en 16:9 y no se corrigen en el
  squeeze

#### Scenario: Otros elementos 2D

- **WHEN** se revisan menús, barras y textos del HUD bajo las mismas condiciones de widescreen
  y HUD seguro
- **THEN** tampoco aparecen costuras ni líneas de unión añadidas por el squeeze
