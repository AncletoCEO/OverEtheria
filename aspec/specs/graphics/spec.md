# Spec: graphics

## Purpose

Presentación panorámica sin distorsión (Hor+), interfaz 2D y cinemáticas en su
relación original, y escalado interno del GS con filtros de presentación.

## Requirements

### Requirement: Widescreen Hor+ sin distorsión

El sistema SHALL ampliar el campo de visión horizontal en relaciones panorámicas en
lugar de estirar la imagen, manteniendo la relación de aspecto de la geometría 3D.

#### Scenario: Geometría en 16:9

- **WHEN** el usuario elige 16:9 con Hor+ activo
- **THEN** los objetos circulares siguen siendo circulares y el campo de visión
  horizontal es mayor que en 4:3, sin recortar el vertical

#### Scenario: 21:9 opcional

- **WHEN** el usuario elige 21:9
- **THEN** el FOV horizontal se amplía con el mismo criterio, o la opción queda
  deshabilitada si el juego no lo soporta

### Requirement: Culling coherente con el nuevo FOV

El sistema SHALL ampliar los planos laterales de *frustum culling* al ampliar el FOV.

#### Scenario: Objetos en los bordes

- **WHEN** la cámara gira en combate o en una cutscene panorámica
- **THEN** los objetos y enemigos de los extremos no desaparecen ni parpadean

### Requirement: HUD 2D en área segura 4:3

El sistema SHALL componer la interfaz 2D en una ventana virtual 4:3 centrada por
defecto, con un modo extendido opcional.

#### Scenario: Diálogo en 16:9

- **WHEN** el juego dibuja un diálogo con retratos en 16:9
- **THEN** los retratos, textos y barras conservan sus proporciones 4:3

### Requirement: Cinemáticas en 4:3 con pillarbox

El sistema SHALL presentar los videos `.PSS` en su relación 4:3 original con barras
laterales limpias.

#### Scenario: FMV en pantalla panorámica

- **WHEN** se reproduce una cinemática en 16:9 o pantalla completa
- **THEN** el video se ve en 4:3 con pillarbox y sin estiramiento

### Requirement: Escalado interno del GS

El sistema SHALL renderizar a un múltiplo entero de la resolución de la consola
(1×–6×) y SHALL corregir el desfase de medio píxel y las costuras de textura.

#### Scenario: 3× a 1080p

- **WHEN** el usuario elige 3×
- **THEN** la escena se renderiza a la resolución multiplicada, sin costuras visibles
  entre primitivas ni texels mezclados fuera del atlas

#### Scenario: Coste por multiplicador

- **WHEN** se mide 2×, 3×, 4× y 6×
- **THEN** se registra el fps de cada uno y se documenta el recomendado

### Requirement: Ajustes de video en el launcher

El launcher SHALL exponer resolución interna, relación de aspecto, modo de HUD y filtro
de presentación, y SHALL persistirlos entre ejecuciones.

#### Scenario: Persistencia

- **WHEN** el usuario cambia la resolución interna y reinicia el launcher
- **THEN** el ajuste sigue seleccionado y se aplica al lanzar el juego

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
