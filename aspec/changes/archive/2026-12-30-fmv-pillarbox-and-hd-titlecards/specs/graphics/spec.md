# Delta Spec: graphics

## MODIFIED Requirements

### Requirement: Cinemáticas en 4:3 con pillarbox

El sistema SHALL presentar todos los videos `.PSS` en su relación original 4:3 con barras
laterales negras limpias cuando el widescreen (`16:9`) está activo, en los tres modos de
calidad de FMV (`none`, `realtime` y `hd`), tanto con HUD en área segura 4:3 como con
`--hud-wide`, sin estiramiento horizontal ni recorte de los bordes laterales. Los archivos
`.mp4` del Pack HD SHALL mantenerse sin barras negras quemadas para servir indistintamente
en `4:3` y en `16:9`.

#### Scenario: FMV en modo `hd` en pantalla panorámica 16:9

- **WHEN** se reproduce un FMV (`TITLE.PSS` `512×448` o `EPI00.PSS`) en `16:9` con
  `PS2_FMV_MODE=hd`
- **THEN** `blit.wgsl` pinta barras negras en `uv.x < 0.125` y `uv.x > 0.875` y remapea
  `u = (uv.x - 0.125) / 0.75` sobre el frame HD, mostrando el 100 % del ancho original en
  4:3 sin estiramiento ni recorte de bordes (el logo `THE SWORD OF ETHERIA` permanece íntegro)

#### Scenario: FMV en 16:9 con `--hud-wide` activo

- **WHEN** se reproduce un FMV en `16:9` con `--hud-wide` en modo `none`, `realtime` o `hd`
- **THEN** la cinemática se presenta centrada en 4:3 con barras negras laterales sin
  estirarse a 16:9, y al volver al gameplay 3D el HUD recupera el ancho completo configurado

#### Scenario: FMV en letterbox `512×320` en modo `hd` y en modos `none`/`realtime`

- **WHEN** se reproduce una cinemática `512×320` (p. ej. `M02_E1.PSS`) en `16:9`
- **THEN** conserva barras laterales negras 4:3 en todos los modos y en modo `hd` respeta
  su banda vertical letterbox sin estirarse verticalmente hacia `448` líneas

#### Scenario: Modo `4:3` sin barras dobles

- **WHEN** se reproduce un FMV en `4:3` (`--widescreen` apagado) en modo `none`, `realtime`
  o `hd`
- **THEN** el vídeo ocupa el cuadro `4:3` completo sin barras laterales añadidas y el mismo
  Pack HD `.mp4` funciona sin regenerarse

### Requirement: Modos seleccionables de calidad de FMV (`none`, `realtime`, `hd`)

El runtime y el launcher SHALL ofrecer tres modos excluyentes para la reproducción y escalado de
FMVs (`PS2_FMV_MODE=none|realtime|hd`), siendo `none` el valor por defecto:

- `none`: comportamiento base sin deblocking ni reemplazo de vídeo (con respeto de 4:3 en
  widescreen durante FMVs).
- `realtime`: *deblocking* ligero en los bordes internos 8×8 de luma en `ipu.cpp` (`kCsc`,
  apagable con `PS2_IPU_DEBLOCK=0`) y escalado en el *present pass* (`blit.wgsl`, 12 lecturas
  EASU anisotrópico + RCAS acotado + *deblock* 8×8 selectivo, ejecutado una vez por cuadro a
  resolución de ventana). Desacopla `PS2_UPSCALE2D` de `raster()` desde `PS2_SCALE >= 2`.
- `hd`: reemplazo opt-in en el host de `MOVIE/xx/*.PSS` por vídeos pre-upscaleados generados
  por el usuario en su carpeta de datos local exclusivamente mediante `ffmpeg`
  (`scripts/upscale-fmv.py` con soporte `--hw auto|qsv|cpu` y `--filter fast|anime`, sin
  barras negras quemadas), sincronizados vía timestamp SCR MPEG-2 PS (`00 00 01 BA`) y pipe
  binario de `ffmpeg`, con composición de franjas negras/subtítulos GS, pillarbox 4:3 en
  widescreen y fallback automático a `realtime` cuando falte el vídeo o `ffmpeg`.

#### Scenario: Modo `hd` con `ffmpeg` limpio

- **WHEN** el usuario genera el Pack HD con `scripts/upscale-fmv.py`
- **THEN** los `.mp4` se generan únicamente con `ffmpeg` en su resolución escalada limpia
  sin padding 16:9, y el runtime los presenta en 4:3 tanto en `4:3` como en `16:9`

## ADDED Requirements

### Requirement: Tarjetas de capítulo 2D en 4:3 en Widescreen

El sistema SHALL presentar las tarjetas de inicio de capítulo (pantallas 100 % 2D sin
geometría 3D) en su relación 4:3 centrada con barras negras laterales cuando el widescreen
`16:9` está activo, evitando el estiramiento horizontal de las ilustraciones.

#### Scenario: Tarjetas de capítulo en 16:9 con HUD 4:3 y con `--hud-wide`

- **WHEN** el juego muestra una tarjeta de inicio de capítulo (p. ej. `Capítulo 6 / El nuevo OZ`
  o `Capítulo 7 / Theologia`) en `16:9`
- **THEN** la ilustración y las letras animadas del título conservan sus proporciones 4:3
  centradas con barras negras laterales limpias

### Requirement: Reemplazo opt-in de texturas 2D HD por hash (`hd-textures`)

El runtime SHALL soportar el reemplazo opt-in de texturas 2D de assets (incluidas las
ilustraciones de tarjetas de capítulo) mediante archivos PNG locales indexados por hash de
contenido (`PS2_HD_TEXTURES=1` y `PS2_HD_TEXTURES_DIR`), más un modo opt-in de volcado
(`PS2_DUMP_TEXTURES_DIR`), sin modificar la capa separada de texto animado dibujada encima
por la GS y manteniendo exactamente el límite de 8 storage buffers en `gs.wgsl`.

#### Scenario: Apagado por defecto sin sobrecoste

- **WHEN** `PS2_HD_TEXTURES` no está definido o vale `0`
- **THEN** el runtime no escanea carpetas de texturas, no calcula hashes de contenido y
  produce una salida byte-idéntica a la línea base

#### Scenario: Reemplazo HD de una tarjeta de capítulo conservando el texto animado

- **WHEN** `PS2_HD_TEXTURES=1` está activo, existe el PNG HD correspondiente al hash de la
  ilustración de fondo en `PS2_HD_TEXTURES_DIR` (p. ej. 2× o 4× / `1440×1080`) y se ejecuta
  a `PS2_SCALE >= 2`
- **THEN** `gs.wgsl` muestrea la textura HD con caché LRU acotada en memoria GPU y el texto
  animado del capítulo continúa moviéndose encima con normalidad sin artefactos ni distorsión

#### Scenario: Volcado y generación local fuera del repositorio

- **WHEN** el usuario ejecuta el volcado con `PS2_DUMP_TEXTURES_DIR` y procesa las imágenes
  con `scripts/upscale-textures.py`
- **THEN** el script rechaza rutas dentro del repositorio, escribe un manifiesto reanudable
  en la carpeta de datos del usuario y soporta `span-ncnn-vulkan` (`2x_AniSD_G6i1_SPAN_215K`,
  1 o 2 pases hasta 1080p) con fallback `ffmpeg`
