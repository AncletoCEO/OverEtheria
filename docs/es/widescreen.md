# Guía de panorámico (16:9) y HUD

Cómo se presenta *The Sword of Etheria* en 16:9 con la opción **Panorámico (16:9)** del
launcher y los flags del runtime `--widescreen` / `--hud-wide`.

## Respuesta rápida

**Con la configuración 16:9 por defecto no se estira nada:** la escena 3D usa un **FOV
Hor+** más ancho, el HUD/diálogos 2D quedan en un **área segura 4:3 centrada**, y los FMV
y menús se ven en 4:3 con barras negras a los costados (pillarbox).

| Modo | Escena 3D / gameplay | HUD, diálogos y textos 2D | Frames puros 2D (menú principal, selección de etapa, FMV) |
|---|---|---|---|
| **4:3** (Panorámico desactivado) | 4:3 original | 4:3 original | 4:3 original |
| **16:9 + Capa de HUD `4:3 segura (centrada)`** (default al activar Panorámico) | Campo horizontal más ancho (Hor+ ×4/3), proporciones correctas | Área segura 4:3 centrada, proporciones correctas; las bandas laterales muestran la escena 3D | 4:3 centrado con barras negras limpias |
| **16:9 + Capa de HUD `Ancho completo`** (`--hud-wide`) | Mismo FOV Hor+ | Ocupa todo el ancho sin el squeeze 4:3 (puede estirarse horizontalmente) | Ocupa todo el ancho (puede estirarse horizontalmente) |

**21:9 no se ofrece** (deshabilitado, como permite la spec).

## Cómo activarlo

- **Launcher**: pestaña **Video**, activá **Panorámico (16:9)** y elegí **Capa de HUD**:
  - **4:3 segura (centrada)** — default recomendado, sin estirar (ver tabla).
  - **Ancho completo** — extiende la capa 2D a los bordes, sin el área segura 4:3.
  Se persiste en `launcher.ini` (`widescreen = 1`, `hud = safe|wide`).
  La casilla **Upscale FMV y HUD** (apagada por defecto) activa el upscale en ejecución del
  muestreo 2D descrito abajo; es independiente de panorámico y de la resolución/filtro.
- **Runtime directo**:
  - `--widescreen` activa el FOV Hor+ y el área segura 4:3 del HUD.
  - `--hud-wide` (solo con `--widescreen`) desactiva el área segura y usa ancho completo.
  - Sin `--widescreen` el juego conserva la presentación 4:3 original.

## Qué cambia por dentro

- **3D (Hor+)**: el C++ generado del juego se parchea para que la proyección de cámara
  reciba `FOV × 4/3` cuando `--widescreen` está activo (`scripts/patch-horplus.py`); no se
  toca el ELF extraído y el comportamiento 4:3 queda intacto. El frustum/culling lateral
  se probó con cámaras rotadas sin pop-in.
- **Área segura 2D**: la capa 2D (HUD, menús, diálogos, FMV) se detecta por su proyección
  con `q` uniforme y se comprime ×0,75 alrededor del centro del framebuffer de 512
  píxeles, para que la presentación 16:9 la deje con sus proporciones originales dentro
  de la ventana 4:3 centrada. Los overlays 2D a pantalla completa sobre una escena 3D
  (fundidos, brillos) no se comprimen; los frames puros 2D activan el pillarbox negro en
  el blit de ventana, lecturas GPU y rasterizador CPU.
- **Copias del framebuffer**: la capa 2D también dibuja tiles de pantalla que muestrean uno
  de los dos framebuffers de display (textura `PSMCT32` 512×512 cuyo `TBP` es `DISPFB1` o
  `DISPFB2`) para mezclar el cuadro. Esos tiles se quedan en sus posiciones de pantalla y
  no se comprimen: copian la imagen ya compuesta, así que comprimirlos volvería a comprimir
  el HUD 4:3 (una copia fantasma en `x·0,5625` y bandas laterales vacías).
- **Modo ancho completo**: `--hud-wide` desactiva el squeeze y el pillarbox; es opt-in y
  no re-ancla elementos individuales, así que la capa 2D se estira a todo el ancho 16:9. La
  composición 2D cubre 25 % más píxeles que el área segura 4:3; las pasadas chicas de blur
  128×128 de feedback quedan en un batch de GPU por pasada con un solo snapshot, así que el
  ancho completo cuesta ~1 ms/frame más de chip que el área segura en la GPU de prueba
  (análisis congelado: `docs/analysis/07-runtime-nativo.md`, §HUD a ancho completo: blur 2D
  en batch).
- **Malla del FMV**: el video `.PSS` se dibuja como 112 triángulos de 64×64 píxeles. Cuando
  la resolución interna es una escala que no es potencia de dos (3×, 5×, 6×), el
  rasterizador GS da una tolerancia mínima al triángulo dueño de cada arista compartida para
  que las muestras subpíxel de la diagonal no se pierdan (costuras) ni se dibujen dos veces;
  1×, 2× y 4× conservan la regla top-left original.
- **Upscale de FMV/HUD 2D** (`PS2_UPSCALE2D=1`, launcher `upscale2d = 1`): las primitivas
  de la capa 2D cuya textura es un asset (video y overlays del FMV, subtítulos, HUD,
  paneles de diálogo, menús; capa 2D `q` uniforme con TME) muestrean su textura con un
  Catmull-Rom 4×4 con clamp a los cuatro texeles más cercanos (anti-ringing) en lugar de
  nearest/bilineal; las texturas con paleta se expanden por CLUT antes de filtrar. Las
  copias del framebuffer de display y los buffers offscreen de glow/blur escritos en el
  mismo frame (0x3F00/0x3E00) quedan excluidos, la escena 3D no se toca, y la opción es
  no-op documentado a `PS2_SCALE=1` y con el rasterizador CPU. El video a pantalla completa
  cuesta GPU a escalas altas (ver el análisis congelado, §Upscale opt-in de FMV y HUD 2D).

## Mediciones

Comparaciones deterministas del área 4:3 (4:3 vs `--widescreen`, PAL):

| Escena | SSIM (área 4:3) | Bandas laterales |
|---|---:|---|
| Menú principal | 0,97437 | negras (máx. 0) |
| Selección de etapa | 0,96890 | negras (máx. 0) |
| FMV `.PSS` | 0,98276 | negras (máx. 0) |
| Diálogo de dos retratos | 0,95308 / 0,95345 | escena 3D |
| Gameplay con HUD | 0,86475 | escena 3D |
| Recorte HUD superior izquierdo | 0,89955 | — |

`--hud-wide` pasó 13120 frames en modo extendido (sin squeeze).

Chequeo de duplicado del HUD (`scripts/hud-ghost-metrics.py`, correlación de bordes ≥ 0,20
indica copia fantasma): los frames 16:9 seguros previos al fix del capítulo 1/2 y la arena
dan 0,36–0,55 (fantasma), los mismos frames tras el guard de copias de framebuffer dan
−0,10–0,12 (sin fantasma), y 4:3 / `--hud-wide` dan −0,05–0,03. El detalle técnico
completo, comandos de reproducción y capturas están en el documento de análisis
congelado: [`docs/analysis/07-runtime-nativo.md`](../analysis/07-runtime-nativo.md)
(§Widescreen Hor+ y capa 2D 4:3), y el change archivado es
[`aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/`](../../aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/).

## Límites

- Solo se expone 16:9; 21:9 sigue deshabilitado.
- El HUD ancho completo es un modo opt-in explícito: quita el área segura 4:3 en vez de
  re-anclar cada elemento del HUD a los bordes.
- El área segura 4:3 reproduce tal cual el arte 2D 4:3 del juego: las líneas que el juego
  dibuja en 4:3 (un haz de luz 3D visto a través del cuadro de diálogo translúcido, una tira
  de borde de 1 px de un panel) se ven idénticas en 16:9; el squeeze no las corrige ni añade
  costuras.
- El panorámico es independiente de la resolución interna (`1×–6×`), de los filtros de
  presentación (entero/bilineal/CAS) y de la opción **Upscale FMV y HUD** de la pestaña Video.
- **Upscale FMV y HUD** reconstruye las texturas 2D a la resolución interna; no inventa
  detalle ni reemplaza assets/video (el `.PSS` sigue siendo 512×448), y está apagado por
  defecto para conservar el aspecto PS2 original (apagado = byte-idéntico).
