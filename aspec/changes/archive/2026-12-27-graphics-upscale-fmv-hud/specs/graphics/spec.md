# Spec: graphics

## ADDED Requirements

### Requirement: Upscale opt-in de FMV y capa 2D en ejecución

El sistema SHALL ofrecer, desactivado por defecto, un modo de upscale en ejecución para la
capa 2D (FMV `.PSS`, HUD, diálogos y menús) que mejore la nitidez al muestrear sus texturas
mediante un filtro de mayor orden, sin modificar los assets ni la extracción del ISO y sin
alterar la escena 3D ni el encuadre.

#### Scenario: Modo apagado sin regresión

- **WHEN** el upscale 2D está desactivado
- **THEN** las capturas a 1×, 2× y 3× de FMV, HUD, diálogo, menú y gameplay coinciden byte
  a byte con la línea base, incluyendo el 3D, el filtro de presentación y el FMV sin
  costuras

#### Scenario: FMV y HUD más nítidos en ejecución

- **WHEN** el upscale 2D está activado con `PS2_SCALE` ≥ 2 y se reproduce un FMV o se
  dibuja HUD, diálogo o menú 2D
- **THEN** sus texturas (CT32/CT24/CT16 y paletas PSMT4/PSMT8 expandidas por CLUT antes de
  filtrar) se remuestrean con el filtro de alta calidad elegido: la métrica de nitidez
  (energía de bordes/Laplaciano) mejora en las texturas muestreadas bilinealmente
  (subtítulos, diálogo, HUD y textos de menú) y el bloqueo (blockiness) no aumenta en las
  muestreadas nearest (vídeo FMV, menú, miniaturas), sin halos ni grietas nuevas en el
  FMV; los buffers offscreen de glow/blur escritos en el frame y las copias del
  framebuffer de display no se re-muestrean

#### Scenario: Sin resampleo interno a 1× o en CPU

- **WHEN** `PS2_SCALE=1` o se usa el rasterizador CPU (`PS2_GS=cpu`) con el upscale 2D
  activado
- **THEN** el flag es un no-op documentado y la salida conserva la línea base (el CPU no
  aplica `PS2_SCALE`)

#### Scenario: Encuadre y capas intactos

- **WHEN** se prueba en 4:3, en 16:9 con HUD seguro y con `--hud-wide`, a 1×–6×
- **THEN** se conservan el área segura 4:3, el pillarbox, las proporciones de retratos y
  textos, la escena 3D y la ausencia de costuras de la malla del FMV

#### Scenario: Coste medido

- **WHEN** se comparan fps antes y después a 2× y 3× en FMV y gameplay con HUD
- **THEN** se registra la tabla de fps y se documenta la escala recomendada y cualquier
  limitación de coste
