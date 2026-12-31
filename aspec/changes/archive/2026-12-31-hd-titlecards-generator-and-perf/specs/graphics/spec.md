# Delta Spec: graphics

## MODIFIED Requirements

### Requirement: Reemplazo opt-in de texturas 2D HD por hash (`hd-textures`)

El runtime SHALL soportar el reemplazo opt-in de texturas 2D de assets (incluidas las
ilustraciones de tarjetas de capítulo) mediante archivos PNG locales indexados por hash de
contenido (`PS2_HD_TEXTURES=1` y `PS2_HD_TEXTURES_DIR`), más un modo opt-in de volcado
(`PS2_DUMP_TEXTURES_DIR`) y extracción directa opt-in desde `INTER.BIN` del disco del
usuario (`scripts/upscale-textures.py --disc`), sin modificar la capa separada de texto
animado dibujada encima por la GS y manteniendo exactamente el límite de 8 storage buffers
en `gs.wgsl`.

#### Scenario: Extracción directa desde `INTER.BIN` con paridad exacta de hash

- **WHEN** el usuario ejecuta `scripts/upscale-textures.py --disc <disc>` sobre su disco
  extraído
- **THEN** el script extrae todas las ilustraciones de tarjetas de capítulo (`*title_bg`)
  desde `INTER.BIN` sin requerir un volcado previo jugando capítulo por capítulo, genera
  hashes idénticos a `hd_tex::content_hash()` (incluyendo `cf21b416cb699b86` para Capítulo 6
  y `427e4aa5a98b1a04` para Capítulo 7) y dimensiona las texturas `512×512` de forma que las
  448 líneas visibles alcancen resolución 1080p completa

#### Scenario: Reemplazo HD visible automáticamente tras generar el pack local

- **WHEN** el usuario genera las tarjetas HD en su carpeta `hd-textures` y activa
  `PS2_HD_TEXTURES=1`
- **THEN** al entrar a cualquier capítulo con tarjeta (`01title_bg` … `101title_bg`), el
  runtime carga la textura HD correspondiente y muestra la ilustración en alta resolución
  mientras el texto animado del título se dibuja encima sin artefactos

## ADDED Requirements

### Requirement: Rendimiento medido y optimizado en tarjetas de capítulo en Widescreen

El sistema SHALL evitar degradaciones desproporcionadas de FPS durante la carga y animación
de las tarjetas de capítulo (con texto animado en widescreen `16:9` safe y `--hud-wide`,
a `PS2_SCALE` 3× y 6×, con y sin `PS2_HD_TEXTURES=1`), documentando la línea base medida en
Windows (iGPU) y Linux (GPU dedicada Vulkan) y preservando la fidelidad visual de los fades
de entrada y salida.

#### Scenario: Diagnóstico reproducible en hardware objetivo

- **WHEN** se ejecuta la batería de perfilado de tarjetas (`state-ch6-card.state` /
  `state-ch7-card.state`) en `4:3`, `16:9 safe` y `16:9 --hud-wide` a `3×` y `6×`
- **THEN** se registran FPS, `ms/f`, desglose `PS2_GPU_BENCH` y `[batch]` antes y después
  de la optimización, verificando mejora medible en el caso más lento sin romper los fades
  ni el texto animado
