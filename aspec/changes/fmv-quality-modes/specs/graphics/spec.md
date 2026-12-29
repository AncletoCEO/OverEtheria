## ADDED Requirements

### Requirement: Modos seleccionables de calidad de FMV (`none`, `realtime`, `hd`)

El runtime y el launcher SHALL ofrecer tres modos excluyentes para la reproducción y escalado de
FMVs (`PS2_FMV_MODE=none|realtime|hd`), siendo `none` el valor por defecto:

- `none`: comportamiento base sin deblocking ni reemplazo de vídeo, byte-idéntico a `v1.0.1`.
- `realtime`: *deblocking* MPEG-2 en `ipu.cpp` acotado por `quantizer_scale` por macrobloque y
  escalado en el *present pass* (`blit.wgsl`, ejecutado una vez por frame a resolución de
  ventana), evitando penalizar `raster()` en escalas internas altas (`4×–6×`).
- `hd`: reemplazo opt-in en el host de `MOVIE/xx/*.PSS` por vídeos pre-upscaleados generados
  por el usuario en su carpeta de datos local, con composición de subtítulos/overlays 2D del GS
  encima y fallback automático cuando falte un archivo HD.

#### Scenario: Modo por defecto sin cambios

- **WHEN** `PS2_FMV_MODE` no está definido o vale `none`
- **THEN** el juego reproduce los FMVs con la salida byte-idéntica de la línea base (`v1.0.1`),
  sin coste adicional de CPU ni de GPU

#### Scenario: Modo `realtime` en escala interna alta (`6×`)

- **WHEN** el usuario activa `PS2_FMV_MODE=realtime` con `PS2_SCALE=6`
- **THEN** el deblocking corre en `ipu.cpp` y el escalado ocurre en `blit.wgsl` a resolución de
  ventana (sin forzar Catmull-Rom 4×4 en `raster()`), reduciendo visiblemente el *blocking*
  MPEG-2 y manteniendo diálogos, titlecards y FMVs muy por encima del rendimiento de
  `PS2_UPSCALE2D=1` a `6×`

#### Scenario: Fallback seguro en modo `hd`

- **WHEN** el usuario selecciona `PS2_FMV_MODE=hd` pero un archivo `.PSS` no tiene equivalente
  HD en la carpeta de datos del usuario o falla su decodificación
- **THEN** el runtime registra un aviso y reproduce automáticamente ese FMV con el pipeline
  nativo (`realtime` o `none`) sin bloquear ni cerrar el juego

#### Scenario: Subtítulos y pausa en modo `hd`

- **WHEN** se reproduce un FMV con reemplazo HD activo y el juego dibuja subtítulos, fades o
  entra en pausa/skip
- **THEN** los subtítulos/overlays 2D permanecen visibles sobre el vídeo HD y la pausa o el
  skip detienen/cierran el vídeo sincronizados con el estado del juego
