# Proposal: Upscale opt-in de FMV y HUD 2D en ejecución

## Problem

El runtime ya escala la resolución interna del GS (`PS2_SCALE` 1×–6×) y aplica un filtro
de presentación (`PS2_LOOK` entero, bilineal o CAS con Catmull-Rom + sharpening adaptativo
+ edge AA), pero **el FMV y el HUD/diálogos/menús 2D siguen limitados por sus texturas
originales**:

- **FMV `.PSS`**: el IPU decodifica 512×448 en una textura CT32 de 512×512 que se dibuja
  con 112 triángulos de 64×64 (`q=1`, path VU1, `TEX1 mmag 0/mmin 0` = **nearest**). El
  `PS2_SCALE` sólo la remuestrea a N× con el filtro PS2; no hay detalle nuevo y el video
  mantiene la nitidez de 512×448.
- **HUD, diálogos y menús**: primitivas 2D con `q=1/2` sobre texturas de 64–128 px en
  PSMT8/PSMT4/PSMT8/CT32 (subtítulos PSMT8 128×128 con bilineal; cajas PSMT8 64×64
  nearest; FMV CT32 512×512 nearest). `PS2_SCALE` las rasteriza a mayor resolución con el
  muestreo PS2 de siempre (nearest/bilinear), sin ganar nitidez en los bordes de textos e
  iconos.
- **3D**: la escena ya se ve más fina al subir `PS2_SCALE` (geometría) y con el filtro de
  presentación; no tiene el problema de resolución de las capas 2D/FMV.

Medido hoy (headless, FMV `state-movie` frame 8860): fps 27,4 / 24,7 / 16,0 / 12,1 / 8,7 /
6,4 para 1×–6× en esta Intel UHD 620; `PS2_GS=cpu` ignora `PS2_SCALE` (captura siempre
512×447). El launcher expone `scale`, `filter`, `fullscreen`, `widescreen`, `hud` y
`video`, pero **no tiene ninguna opción de upscale 2D/FMV** (`launcher/src/app.hpp`,
`main.cpp`, `config.cpp`, `platform.cpp`). La opción pedida por el usuario es un toggle
en el menú para ver todo upscaled o no; se elige la **opción A**: upscale en ejecución
por shader, sin tocar la extracción del ISO ni los assets.

## Proposed change

1. **Comportamiento opt-in y medible**: añadir un ajuste `upscale2d` (nombre visible
   «Upscale FMV y HUD», apagado por defecto) que activa un remuestreo de alta calidad de
   la capa 2D en ejecución. Con el ajuste apagado la salida debe ser **byte-idéntica** a la
   línea base actual; con `PS2_SCALE=1` o rasterizador CPU no hay resampleo interno que
   mejorar y el flag es un no-op documentado.
2. **Clasificación por primitiva**: en `runtime/src/gs/gs.cpp` (`kick()`) reutilizar la
   detección 2D existente (`q` uniforme → FMV `q=1`, HUD/diálogo/menú `q=1/2`; evaluar
   `q=0` discretos en la traza) para marcar las primitivas que deben usar el upscaler,
   **sin tocar** el squeeze 4:3, `hud_pillarbox()`, la cobertura 2D ni las copias que leen
   el framebuffer. Pasar el flag a `gpu::draw` (bit libre en `Setup.flags`; incluir el flag
   en la clave/caché del setup) y dejar el rasterizador CPU sin cambios.
3. **Remuestreo de alta calidad en `gs.wgsl`**: cuando el flag esté activo y
   `PS2_SCALE > 1`, sustituir nearest/bilineal en `sample()` por un filtro determinista de
   mayor orden (Catmull-Rom bicúbico 4×4 / Lanczos2 + sharpening adaptativo, elegido por
   medición; variantes más baratas si el coste en iGPU es alto). Las texturas con paleta
   (`PSMT4`/`PSMT8`) se expanden por CLUT antes de interpolar; se conservan wrap/clamp,
   canales alfa y `TEXA`. Evitar amplificar blocking/ringing del MPEG-2 (clamp adaptativo
   tipo CAS sin halos) y mantener la malla del FMV sin costuras (apoyarse en el fix
   `fix-fmv-stretched-lines`).
4. **Launcher**: nuevo campo `upscale2d` en `Config` (`launcher.ini`: `upscale2d = 0|1`),
   checkbox en la pestaña **Video** con etiqueta y ayuda EN/ES, persistencia y paso de
   `PS2_UPSCALE2D=1` al runtime en `apply_environment` (sin argumento CLI nuevo). No cambia
   `scale`, `filter`, `hud` ni `widescreen`; el usuario combina el toggle con la
   resolución/filtro ya existentes. Tests `config_test` (default/roundtrip/alias) e
   `i18n_test`; actualizar scripts/docs de empaquetado/PortMaster si enumeran el entorno.
5. **Verificación**: línea base off vs on en 1×/2×/3× (y 4×/6× si el coste lo permite),
   4:3 y 16:9 (`safe` y `--hud-wide`), FMV/HUD/diálogo/menú/gameplay; métricas de nitidez
   (energía de bordes/Laplaciano, SSIM vs baseline, artefactos de bloqueo) y fps; capturas
   deterministas y de ventana en `work/`; sin regresiones de pillarbox/área segura/grietas
   del FMV; documentación en `docs/analysis/07-runtime-nativo.md`,
   `docs/widescreen.md`/`docs/es/widescreen.md`, README/STATUS; parche versionado y spec.

## Scope

**In of scope**

- Detección de capa 2D a nivel de primitiva en `runtime/src/gs/gs.cpp` y paso del flag a
  `gpu::draw` (`runtime/src/gs/gpu/gpu.cpp`), respetando la clasificación existente.
- Remuestreo de texturas 2D/FMV en `runtime/src/gs/gpu/gs.wgsl` (formatos CT32/CT24/CT16 y
  paletas PSMT4/PSMT8), sólo con el flag activo y `PS2_SCALE > 1`.
- Flag `PS2_UPSCALE2D`/config `upscale2d`, checkbox y textos EN/ES en el launcher,
  persistencia en `launcher.ini`, tests del launcher.
- Patch `patches/ps2-native-recomp-sword.patch`, documentación de video/widescreen y
  análisis con comandos y métricas.
- Specs delta de `graphics` y `launcher`.

**Out of scope**

- Upscale offline/AI de `.PSS` o texturas, reemplazo de assets o re-encode de video; el
  ISO extraído y el contenido del juego no se tocan.
- Cambiar el decodificador IPU o la resolución del video; pre-upscale de frames a VRAM.
- Aplicar un filtro de presentación global distinto del existente (`filter`) o cambiar
  los looks/los bits de `PS2_LOOK`; no se cambia el 3D (sigue con `PS2_SCALE` + filtro).
- Rasterizador CPU (`PS2_GS=cpu`), 21:9, interpolación de frames, HDR/CRT o pack de
  texturas HD.

## Risks

- **Coste GPU en FMV a pantalla completa**: un bicúbico 4×4 son hasta 16 lecturas de
  textura por píxel; a 3× ya se midió 16 fps headless en esta iGPU. *Mitigación*: medir
  variantes (3×3/dual, bilinear + realce adaptativo), aplicar sólo con `SCALE > 1`, dejar
  la opción apagada por defecto y documentar la escala recomendada/table de fps.
- **Texturas con paleta**: interpolar índices de paleta da colores incorrectos.
  *Mitigación*: expandir por CLUT a RGBA antes de filtrar cada tap; medir coste y cubrir
  PSMT4/PSMT8 con casos de HUD reales.
- **Artefactos del MPEG-2 amplificados**: el sharpening puede resaltar blocking/ringing
  del video. *Mitigación*: sharpening adaptativo con clamp a vecinos (tipo CAS), medir
  métrica de bloqueo y comparar capturas antes/después; si empeora, reducir sharpening o
  limitar el modo a FMV con clamp más conservador.
- **Regresión con la opción apagada o escalas potencia de dos**: el cambio de
  clasificación/cache podría alterar el orden o el setup de primitivas. *Mitigación*:
  off y 1×/2×/4× deben ser byte-idénticos; incluir el flag en la clave de cache y comparar
  hashes en cada escena.
- **Conflictos con changes activos**: `fix-hud-duplicated-safe-area`,
  `fix-dialogue-textbox-seams` y `fix-transparency-checker-pattern` tocan la clasificación
  2D en `gs.cpp`. *Mitigación*: integrar sobre la foto con esos fixes, no duplicar
  predicados y verificar sus escenarios (HUD, costura central, transparencias).
- **Paridad entre backends**: DXC/FMA y otros compiladores pueden diferir en el filtro.
  *Mitigación*: medir D3D12 y Vulkan, fijar la estructura con `EXPLICIT_FMA`/operaciones
  estables y comparar capturas.
- **Licencias si se copia un upscaler conocido (FSR/Anime4K)**: el runtime es GPLv3 y no
  se copia código de PCSX2. *Mitigación*: implementar el filtro desde descripciones
  públicas/derivación propia (como el CAS actual de `blit.wgsl`) o usar sólo código con
  licencia compatible y atribución.
- **Expectativa de "upscale"**: el shader reconstruye y realza, no inventa detalle ni
  reemplaza el video 512×448. *Mitigación*: documentar el límite en la ayuda del launcher
  y en `docs/widescreen.md`.

## Decisiones

### upscale-fmv-hud-runtime-shader

- **memory_key**: `upscale-fmv-hud-runtime-shader`
- **Elección**: hacer el upscale de FMV y HUD 2D **en ejecución** dentro del rasterizador
  GPU (`gs.wgsl`), por primitiva 2D, sin tocar la extracción del ISO ni los assets.
- **Descartado**: upscale offline/AI al extraer el ISO o reemplazar `.PSS`/texturas; pre-upscale
  de frames IPU a VRAM; limitarlo sólo al filtro de presentación de la ventana.
- **Justificación**: el usuario pidió un toggle en el menú que se pueda activar/apagar sin
  reextraer nada; el runtime ya clasifica la capa 2D y el shader puede muestrear mejor sus
  texturas cada frame; el 3D ya tiene su propio escalado.
- **Refs**: `runtime/src/gs/gpu/gs.wgsl`, `runtime/src/gs/gs.cpp`, `runtime/src/gs/gpu/gpu.cpp`,
  trazas de FMV (`work\barkley-repro\trace-movie.log`).
- **Estado**: propuesta (2026-12-26).

### upscale-fmv-hud-scope

- **memory_key**: `upscale-fmv-hud-scope`
- **Elección**: el toggle cubre FMV + HUD + diálogos + menús 2D; la escena 3D sigue con
  `PS2_SCALE` + filtro de presentación. El toggle es independiente y no modifica
  `scale`/`filter`/`hud`/`widescreen`.
- **Descartado**: cambiar automáticamente la resolución interna/filtro al marcarlo (modo
  maestro), aplicar filtros de mayor orden a todas las texturas 3D, o limitarlo a FMV
  solamente.
- **Justificación**: el 3D ya se upscala con la resolución interna y CAS; separar el flag
  evita romper preferencias existentes y permite comparar encendido/apagado; cubrir HUD y
  FMV con el mismo mecanismo responde al pedido.
- **Refs**: `launcher/src/main.cpp` pestaña Video, `runtime/src/gs/gpu/blit.wgsl`,
  `aspec/specs/graphics/spec.md` §Escalado interno del GS.
- **Estado**: propuesta (2026-12-26).

### upscale-fmv-hud-default-off

- **memory_key**: `upscale-fmv-hud-default-off`
- **Elección**: `upscale2d` apagado por defecto; off debe ser byte-idéntico a la línea
  base; con `PS2_SCALE=1` o `PS2_GS=cpu` es un no-op documentado.
- **Descartado**: activarlo por defecto o hacerlo actuar también a 1×/CPU sin resampleo
  interno.
- **Justificación**: preserva la fidelidad PS2 y las capturas de regresión; el upscale es
  opt-in y su coste GPU sólo se paga cuando el usuario lo pide; el rasterizador CPU no
  aplica `PS2_SCALE` (medido: `PS2_GS=cpu` + `PS2_SCALE=3` → 512×447).
- **Refs**: mediciones de `PS2_SCALE` 1×–6× (`work\barkley-repro\fix4-movie-s*`),
  `work\barkley-repro\cpu-scale3-movie`.
- **Estado**: propuesta (2026-12-26).

### upscale-fmv-hud-algorithm

- **memory_key**: `upscale-fmv-hud-algorithm`
- **Elección**: filtro determinista por shader (Catmull-Rom/Lanczos + sharpening
  adaptativo con clamp a vecinos, variante elegida por métricas de nitidez y fps),
  expandiendo CLUT en texturas con paleta; sin IA ni pesos externos.
- **Descartado**: FSR/Anime4K/IA por peso, o un bicúbico naive sin medir blocking/ringing
  del MPEG-2.
- **Justificación**: la guardrail exige medición y licencias limpias; el filósofo actual
  del repo ya implementa sharpening adaptativo propio en `blit.wgsl` desde la descripción
  pública; hay que evitar halos y artefactos del video comprimido.
- **Refs**: `runtime/src/gs/gpu/blit.wgsl` (`sharp_scene`), trazas HUD/FMV
  (`work\barkley-repro\trace-movie.log`), `AGENTS.md` (licencias/medición).
- **Estado**: propuesta (2026-12-26).

### upscale-fmv-hud-launcher-config

- **memory_key**: `upscale-fmv-hud-launcher-config`
- **Elección**: persistir el ajuste en `launcher.ini` como `upscale2d = 0|1`, exponer un
  checkbox en la pestaña Video con textos ES/EN y pasar `PS2_UPSCALE2D=1` al runtime en
  `apply_environment`.
- **Descartado**: argumento CLI nuevo de `ps2run`, o una variable global de presentación
  dentro de `PS2_LOOK`.
- **Justificación**: sigue el patrón actual del launcher (`Config`, `load/save_config`,
  `apply_environment`) y mantiene el upscale 2D separado del filtro de presentación;
  `config_test`/`i18n_test` pueden cubrirlo sin tocar el protocolo de argumentos.
- **Refs**: `launcher/src/app.hpp`, `launcher/src/config.cpp`,
  `launcher/src/platform.cpp`, `launcher/tests/config_test.cpp`,
  `launcher/tests/i18n_test.cpp`.
- **Estado**: propuesta (2026-12-26).

### upscale-fmv-hud-classification

- **memory_key**: `upscale-fmv-hud-classification`
- **Elección**: flag = `Setup.flags` bit 17 (`kFlagUpscale2D` en `gpu.cpp`, `F_UPSCALE2D`
  en `gs.wgsl`). En `gs.cpp::kick()` una primitiva es candidata si `is_2d_layer` (q
  uniforme 0.9–4096), `textured` (TME), `!reads_framebuffer` y `!samples_frame_target`
  (su TEX0.TBP no es un framebuffer base `(FBP & 0x1FF)*32` dibujado en el frame). El flag
  entra en la condición de rebuild de `g_setup_cache` (`cache.upscale`), no en `cache.key`
  (clave de batch) para no partir los batches: texturados y no texturados 2D alternan en el
  frame y meterlo en la clave multiplicaba `raster` 1→6, añadía snapshots y cambiaba
  píxeles de borde; el setup ya es por primitiva (`b.setups`).
- **Descartado**: marcar por `path` GIF (el FMV de este juego llega por VU1 path 1);
  incluir copias del framebuffer de display; re-muestrear los buffers offscreen de
  glow/blur `0x3F00`/`0x3E00` (self-feedback y composición) — cambiaría el efecto de
  transparencia y encarece el gameplay ~40 ms/frame en la iGPU; incluir `q=0`/discretas
  (son sprites `prim 6` de fundido sin TME).
- **Justificación**: trazas `PS2_TRACE_DRAWS` (`work/upscale2d/trace-*.log`): sólo las
  texturas asset (CT32 512×512 del vídeo, PSMT4/PSMT8 64–256 px) cambian; la 3D
  (q≈0,02 uniforme o variable) no se toca; apagado y 1×/CPU son byte-idénticos
  (`work/upscale2d/matrix-summary.json`: 18/18 off = línea base, 18/18 1× on = off, CPU
  on = off).
- **Refs**: `runtime/src/gs/gs.cpp` (`kick`, `samples_frame_target`, `note_frame_target`),
  `runtime/src/gs/gpu/gpu.cpp` (`make_setup`, `draw`, `g_upscale2d`),
  `runtime/src/gs/gpu/gs.wgsl` (`F_UPSCALE2D`).
- **Estado**: implementada (2026-12-27).

### upscale-fmv-hud-filter

- **memory_key**: `upscale-fmv-hud-filter`
- **Elección**: Catmull-Rom bicúbico 4×4 sobre centros de texel (`u - 0.5`, la alineación
  del muestreo bilineal) con clamp anti-ringing al min/max de los cuatro texeles más
  cercanos; cada tap pasa por `fetch()`/`convert()` (wrap/clamp, expansión de CLUT
  PSMT4/PSMT8, TEXA/alfa igual que nearest/bilineal). Sólo con `PS2_UPSCALE2D=1` y
  `PS2_SCALE > 1` en GPU (no-op a 1× y con `PS2_GS=cpu`).
- **Descartado**: Lanczos2 4×4 (empata en nitidez — 2,274 vs 2,272 de borde en FMV 3×,
  18,65 vs 18,67 en subtítulos — con el mismo coste de 16 taps; se elige Catmull-Rom por
  su Laplaciano de subtítulos 16,05 vs 15,72 y por el mismo polinomio que `blit.wgsl`);
  bilinear 4 taps + realce adaptativo con clamp (variantes de 5 taps, 1,4× en vez de 2,2×
  de coste pero bordes duros/en escalera visibles a 5× y Laplaciano de subtítulos 27,7 vs
  13,5; descartadas); camino rápido `tap32` para 16 taps (idéntico píxel a píxel, sin
  mejora de fps en D3D12/UHD 620); sin clamp (borde 2,308 vs 2,272 con el resto igual; el
  clamp evita el sobrepulso junto a bordes de alto contraste).
- **Justificación**: FMV 3× (`work/upscale2d/variant-table.json`): borde 2,171→2,272,
  subtítulos 16,39→18,67, Laplaciano subtítulos 13,48→16,05, SSIM 0,99992/RMSE 0,82,
  bloqueo MPEG (grilla de juego) 1,352→1,224; fps emparejados (UHD 620) 27,0→12,4 (2×) y
  17,3→7,0 (3×) y coste de chip 53,3→95,4 ms (+79 %) a 3×; gameplay con HUD +7 % de chip y
  −1/−7 % fps; diálogo palette-heavy 209,5→255,3 ms (`PS2_GPU_BENCH`). Filtro y coste en
  `docs/analysis/07-runtime-nativo.md` §Upscale opt-in de FMV y HUD 2D.
- **Refs**: `runtime/src/gs/gpu/gs.wgsl` (`sample_upscale`), `work/upscale2d/`,
  `scripts/upscale-metrics.py`.
- **Estado**: implementada (2026-12-27).
