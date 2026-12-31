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
  su banda vertical letterbox (`y0 = 64/448`, `y1 = 1.0`) sin estirarse verticalmente hacia
  `448` líneas

#### Scenario: Modo `4:3` sin barras dobles

- **WHEN** se reproduce un FMV en `4:3` (`--widescreen` apagado) en modo `none`, `realtime`
  o `hd`
- **THEN** el vídeo ocupa el cuadro `4:3` completo sin barras laterales añadidas y el mismo
  Pack HD `.mp4` funciona sin regenerarse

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

- **WHEN** se compara el diálogo de dos retratos en 16:9 con HUD seguro frente a la referencia 4:3
  y la referencia 4:3 contiene un haz o tira de 1 px del propio juego
- **THEN** esas líneas propias del juego no se cuentan como regresiones ni costuras añadidas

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

#### Scenario: Modo por defecto sin cambios

- **WHEN** `PS2_FMV_MODE` no está definido o vale `none`
- **THEN** el juego reproduce los FMVs con la salida de la línea base (`v1.0.1`), sin coste
  adicional de CPU ni de GPU

#### Scenario: Modo `realtime` desacopla `PS2_UPSCALE2D` desde `2×`

- **WHEN** el usuario activa `PS2_FMV_MODE=realtime` con `PS2_SCALE >= 2`
- **THEN** el deblocking corre en `ipu.cpp` y el escalado ocurre una vez por cuadro en `blit.wgsl`,
  mejorando FPS en `movie`/`menu` a `3×` y `6×` y reduciendo el *blocking* 8×8

#### Scenario: Reproducción HD y fallback seguro

- **WHEN** el usuario selecciona `PS2_FMV_MODE=hd`
- **THEN** si existe el `.mp4`/`.mkv`/`.webm` correspondiente y `ffmpeg`, se reproduce sincronizado
  a `ps2::frame_count()` y SCR; si falta, cae limpiamente a `realtime` sin bloquear ni cerrar el juego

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

### Requirement: Pasadas 2D de feedback en un solo batch

El sistema SHALL mantener las pasadas 2D de feedback sobre un buffer offscreen chico (dibujo
texturado que muestrea el mismo framebuffer que escribe) en un único batch de GPU con un
solo snapshot, sin partir el batch por tile, para que el modo de HUD a ancho completo
(`--hud-wide`) no pague cortes de batch y copias de snapshot por primitiva.

#### Scenario: Diálogo con HUD a ancho completo

- **WHEN** un diálogo dibuja sus pasadas de blur/glow `0x3F00`→`0x3F00` con `--widescreen --hud-wide`
- **THEN** los tiles de la pasada comparten batch (los cortes `drawn-under` del frame no
  crecen por tile y queda como mucho un snapshot por pasada) y el trabajo de chip del frame
  no incluye los despachos y snapshots extra por tile

#### Scenario: Resultado visual equivalente

- **WHEN** se comparan capturas del diálogo y del gameplay en 4:3 y en 16:9 `--hud-wide`
  antes y después
- **THEN** la región del blur/glow y el resto del frame son equivalentes dentro del umbral
  medido y no aparecen artefactos nuevos

#### Scenario: Otros modos y pases sin cambios

- **WHEN** se ejecutan menú, stage select, FMV, gameplay, 4:3 y 16:9 con HUD seguro y
  `PS2_GS=cpu`
- **THEN** el batching de los pases que no son self-feedback conserva el comportamiento
  anterior y las capturas de esos modos no regresan

#### Scenario: Coste medido

- **WHEN** se miden `PS2_GPU_BENCH` y los fps a 1×, 2× y 3× antes y después
- **THEN** se registra la tabla con la reducción de cortes/snapshots y fps y se documenta
  cuánto de la diferencia entre HUD seguro y ancho completo era intrínseca al fill 2D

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

### Requirement: Tarjetas de capítulo 2D en 4:3 en Widescreen

El sistema SHALL presentar las tarjetas de inicio de capítulo en su relación 4:3 centrada
con barras negras laterales cuando el widescreen `16:9` está activo (incluso cuando la
escena 3D de la misión se renderiza detrás de la malla 2D de la tarjeta y tanto con HUD 4:3
como con `--hud-wide`), evitando el estiramiento horizontal de las ilustraciones sin afectar
el HUD de combate ni los diálogos.

#### Scenario: Tarjetas de capítulo en 16:9 con HUD 4:3 y con `--hud-wide`

- **WHEN** el juego muestra una tarjeta de inicio de capítulo (p. ej. `Capítulo 6 / El nuevo OZ`
  o `Capítulo 7 / Theologia`) en `16:9`
- **THEN** la ilustración y las letras animadas del título conservan sus proporciones 4:3
  centradas con barras negras laterales limpias

### Requirement: Reemplazo opt-in de texturas 2D HD por hash (`hd-textures`)

El runtime SHALL soportar el reemplazo opt-in de texturas 2D de assets (incluidas las
ilustraciones de tarjetas de capítulo) mediante archivos PNG locales indexados por hash de
contenido (`PS2_HD_TEXTURES=1` y `PS2_HD_TEXTURES_DIR`), más un modo opt-in de volcado
(`PS2_DUMP_TEXTURES_DIR`) y extracción directa opt-in desde `INTER.BIN` del disco del
usuario (`scripts/upscale-textures.py --disc`), sin modificar la capa separada de texto
animado dibujada encima por la GS y manteniendo exactamente el límite de 8 storage buffers
en `gs.wgsl`.

#### Scenario: Reemplazo HD de una tarjeta de capítulo conservando el texto animado

- **WHEN** `PS2_HD_TEXTURES=1` está activo, existe el PNG HD correspondiente al hash de la
  ilustración de fondo en `PS2_HD_TEXTURES_DIR` (p. ej. 2× o 4× / `1234×1234`) y se ejecuta
  a `PS2_SCALE >= 2`
- **THEN** `gs.wgsl` muestrea la textura HD con caché LRU acotada en memoria GPU y el texto
  animado del capítulo continúa moviéndose encima con normalidad sin artefactos ni distorsión

#### Scenario: Extracción directa desde `INTER.BIN` con paridad exacta de hash

- **WHEN** el usuario ejecuta `scripts/upscale-textures.py --disc <disc>` sobre su disco
  extraído
- **THEN** el script extrae todas las ilustraciones de tarjetas de capítulo (`*title_bg*`,
  29 texturas únicas en el disco PAL) desde `INTER.BIN` sin requerir un volcado previo
  jugando capítulo por capítulo, genera hashes idénticos a `hd_tex::content_hash()`
  (incluyendo `cf21b416cb699b86` para `06title_bg_ufgis` y `427e4aa5a98b1a04` para
  `07title_bg`) y dimensiona las texturas `512×512` a `1234×1234` para que las 448 líneas
  visibles alcancen resolución 1080p completa preservando alfa `0x80`

#### Scenario: Volcado y generación local fuera del repositorio

- **WHEN** el usuario ejecuta el volcado con `PS2_DUMP_TEXTURES_DIR` o `--disc` y procesa
  las imágenes con `scripts/upscale-textures.py`
- **THEN** el script rechaza rutas dentro del repositorio, escribe un manifiesto reanudable
  en la carpeta de datos del usuario y soporta `span-ncnn-vulkan` (`2x_AniSD_G6i1_SPAN_215K`,
  1 o 2 pases hasta 1080p) con fallback `ffmpeg` (`-pix_fmt rgba` y alfa `0x80` exacto)

### Requirement: Rendimiento medido y optimizado en tarjetas de capítulo en Widescreen

El sistema SHALL evitar degradaciones desproporcionadas de FPS durante la carga y animación
de las tarjetas de capítulo (con texto animado en widescreen `16:9` safe y `--hud-wide`,
a `PS2_SCALE` 3× y 6×, con y sin `PS2_HD_TEXTURES=1`), documentando la línea base medida en
Windows (iGPU) y Linux (GPU dedicada Vulkan) y preservando la fidelidad visual bit a bit
tanto en cuadros opacos como en los fades de entrada y salida.

#### Scenario: Poda de pasadas ocluidas y paridad visual en fades

- **WHEN** se ejecuta la batería de perfilado de tarjetas (`state-ch6-card.state` /
  `state-ch7-card.state`) en `4:3`, `16:9 safe` y `16:9 --hud-wide` a `3×` y `6×`
- **THEN** la poda de pasadas ocluidas detrás de la tarjeta opaca (`cull_occluded_frame_work`,
  desactivable con `PS2_NO_OPAQUE_CULL=1`) y la omisión de lectura destino cuando `a == 128`
  reducen el trabajo GPU real de forma medible (`7,7×`–`7,9×` en RX 6600 a `6×`) con paridad
  bit a bit (`0` bytes de diferencia) y se desactivan automáticamente cuando el alfa de
  vértice baja de `0x80` en fade-in/fade-out

### Requirement: Prevención de partición mid-frame y deduplicación de decodificación GPU en combate 3D

El backend GPU (`gpu.cpp`) SHALL evitar particiones innecesarias de submits a mitad de
cuadro por envolvimiento de `g_cache_ring` y SHALL reutilizar decodificaciones de texturas
(`kDecode`) válidas entre batches consecutivos del mismo submit cuando ni las páginas de la
textura ni su CLUT hayan sido modificadas, preservando paridad exacta de píxeles en 3D,
glow, HUD, FMV y tarjetas de capítulo.

#### Scenario: Ráfaga de texturas y efectos en combate 3D sin submits mid-frame innecesarios

- **WHEN** el juego ejecuta combate 3D intenso con múltiples enemigos, partículas y pases
  de glow a `PS2_SCALE` `1×`, `3×` o `6×`
- **THEN** los submits GPU por cuadro se mantienen sin cortes innecesarios por
  `g_cache_ring`, disminuyen los dispatches redundantes de `kDecode` y mejoran `p95` y el
  conteo de hitches manteniendo salida visual idéntica bit a bit
