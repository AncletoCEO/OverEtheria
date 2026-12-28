# Tasks: Upscale opt-in de FMV y HUD 2D en ejecución

> Contexto medido hoy: el launcher expone `scale` 1×–6×, `filter` entero/bilineal/CAS,
> `widescreen`/`hud`/`video` (`launcher/src/main.cpp:566-618`, `config.cpp`,
> `platform.cpp:168-177`), sin opción de upscale 2D/FMV. El FMV se dibuja con 112
> triángulos 64×64 sobre CT32 512×512, `q=1`, `TEX1` nearest; el HUD usa `q=1/2` con
> texturas PSMT4/8/32 de 64–128 px (subtítulos PSMT8 128×128 bilineal); el 3D usa `q`
> variable y ya se escala con `PS2_SCALE`. Referencia: `work\barkley-repro\trace-movie.log`,
> `ch2-stats.txt`, `fix4-movie-s*.json`; el fix de costuras del FMV está archivado en
> `aspec/changes/archive/2026-12-26-fix-fmv-stretched-lines/`.
> E2E no viable: aplicación nativa de escritorio (runtime C++/PS2 y launcher SDL/ImGui);
> no hay herramienta E2E web declarada en `PRODUCT.md` ni en la configuración del repo.

## Fase 0 — Línea base y clasificación

- [x] Definir y dejar escrito el contrato del toggle: nombre `upscale2d` en
      `launcher.ini` (`0|1`, default `0`), variable de entorno `PS2_UPSCALE2D=1`, textos
      EN/ES y comportamiento en `PS2_SCALE=1`/`PS2_GS=cpu`. No modifica `scale`, `filter`,
      `hud` ni `widescreen`.
- [x] Capturar la línea base determinista (sin la opción) en 1×, 2× y 3× de: FMV
      (`state-movie` frame 8860, 4:3 y `--hud-wide`), HUD de gameplay (`state-aventura`
      6905), diálogo de dos retratos (`state-modes` 10000 con pulsos), menú principal
      (4920) y stage select (7340); guardar PPM/PNG en `work/`, hashes y JSON de métricas
      de nitidez (energía de bordes/Laplaciano, SSIM/RMSE) y fps.
- [x] Trazar con `PS2_TRACE_DRAWS` una escena con HUD y una con FMV para confirmar la
      tabla de clasificación: FMV `q=1` CT32 512×512 nearest; HUD/diálogo `q=1/2`
      PSMT4/8/32 64–128 px y filtro `TEX1`; 3D `q` variable; decidir si se incluyen las
      primitivas 2D con `q=0`/discretas y excluir las copias que leen el framebuffer
      (`reads_framebuffer`, tiles de pantalla) para no volver a muestrear el cuadro.
- [x] Localizar en `launcher/src` y `scripts/` (incluido empaquetado/PortMaster) dónde se
      persisten los ajustes, se generan los textos EN/ES y se exportan las variables al
      runtime; listar los archivos que habrá que tocar.
- [x] Registrar la línea base en `docs/analysis/07-runtime-nativo.md`
      (§upscale FMV/HUD) con comandos reproducibles y la tabla de fps medida.

**Gate**: contrato del toggle, tabla de clasificación 2D/3D y capturas/hashes/métricas de
la línea base (1×, 2×, 3×) disponibles en `work/`.

## Fase 1 — Spike del filtro y coste

- [x] Prototipar el flag en la ruta GPU (sin cambiar el comportamiento apagado) y probar
      variantes de remuestreo de texturas 2D: (a) bicúbico Catmull-Rom 4×4, (b) Lanczos2,
      (c) bilinear 4 taps + sharpening adaptativo estilo CAS con clamp a vecinos; medir
      en GPU en FMV a pantalla completa y HUD/diálogo a 2× y 3×.
- [x] Resolver la expansión de paletas: expandir CLUT a RGBA antes de interpolar en
      PSMT4/PSMT8 (subtítulos/HUD reales), verificar colores/alfa sin cambios de paleta y
      medir el coste añadido frente a texturas CT32/CT16.
- [x] Medir calidad y artefactos en FMV (.PSS con blocking/ringing MPEG-2) y en textos/
      iconos: métricas de nitidez, SSIM/RMSE frente a la línea base, métrica de bloqueo y
      revisión de capturas ampliadas; descartar variantes con halos o que amplifiquen
      artefactos.
- [x] Medir fps de las variantes finalistas a 1×/2×/3× (FMV, gameplay con HUD) y decidir:
      algoritmo ganador, si sólo aplica con `PS2_SCALE > 1` (no-op a 1×/CPU), y si conviene
      una variante más barata automática por escala o advertencia de coste.
- [x] Elegir el mecanismo de paso del flag (`Setup.flags` bit libre, clave de cache del
      setup) y documentar la decisión en `proposal.md ## Decisiones` si cambia el diseño.

**Gate**: tabla de variantes con nitidez/SSIM/artefactos/fps y un algoritmo elegido con
margen medido; ninguna variante descartada queda en el código.

## Fase 2 — Runtime

- [x] Implementar en `runtime/src/gs/gs.cpp` (`kick()`) la detección de primitivas a
      upscalear (sin alterar squeeze 4:3, cobertura 2D, `hud_pillarbox` ni
      `reads_framebuffer`) y pasarla a `runtime/src/gs/gpu/gpu.cpp` (`draw`/`make_setup`/
      cache de setup) mediante un flag de setup libre.
- [x] Implementar en `runtime/src/gs/gpu/gs.wgsl` el muestreo de alta calidad para las
      primitivas marcadas: filtro elegido en Fase 1, expansión CLUT para paletas, respeto
      de wrap/clamp/alpha/`TEXA`, compatible con `PS2_SCALE` 2×–6× y con el fix de costuras
      del FMV; apagado/1× devuelve exactamente la ruta actual.
- [x] Leer `PS2_UPSCALE2D` en el runtime junto al resto de opciones de video (sin tocar los
      bits de `PS2_LOOK` ni el comportamiento del filtro de presentación) y documentar que
      el rasterizador CPU (`PS2_GS=cpu`) no aplica `PS2_SCALE` y queda como no-op.
- [x] Recompilar runtime/host, regenerar `patches/ps2-native-recomp-sword.patch` desde el
      commit pineado en un worktree limpio (incluyendo `gs.wgsl`, `gs.cpp`, `gpu.cpp` y
      las cabeceras que correspondan) y verificar `git apply --check`.
- [x] Ejecutar la comparación de regresión con la opción apagada y verificaciones básicas
      de sintaxis/compilación de tests del runtime.

**Gate**: con el flag apagado la salida es byte-idéntica a la línea base; con el flag
encendido funciona el filtro elegido a 2×/3× sin grietas en el FMV; el parche versionado
aplica limpio y compila.

## Fase 3 — Launcher

- [x] Añadir `upscale2d` a `oe::Config` (`launcher/src/app.hpp`) con default `false`, y
      lectura/escritura en `launcher/src/config.cpp` (`launcher.ini`: `upscale2d = 0|1`,
      aceptar alias/booleans coherentes con el resto) y en `save_config_file`.
- [x] Añadir en la pestaña Video (`launcher/src/main.cpp`) el checkbox «Upscale FMV y HUD»
      / «Upscale FMV & HUD» con texto de ayuda EN/ES explicando que es un upscale en
      ejecución de FMV/HUD 2D, que el 3D usa la resolución interna y que apagado conserva
      el aspecto original; añadir las claves a `i18n.hpp`/`i18n.cpp` (ambos catálogos).
- [x] Pasar `PS2_UPSCALE2D=1` en `apply_environment` (`launcher/src/platform.cpp`) sólo
      cuando el ajuste está activo (sin argumento CLI nuevo); actualizar los scripts/guías
      de empaquetado o PortMaster que listen variables de entorno si corresponde.
- [x] Actualizar `launcher/tests/config_test.cpp` (default `false`, roundtrip, alias/ley)
      e `i18n_test`; compilar y correr `ctest` en Windows/Linux (`config_roundtrip`,
      `i18n_catalog`).
- [x] Verificar que activar/desactivar y reiniciar el launcher conserva el ajuste y que el
      runtime recibe `PS2_UPSCALE2D=1` sólo cuando corresponde.

**Gate**: el checkbox aparece en ES/EN, persiste en `launcher.ini`, pasa al runtime y los
tests del launcher quedan en verde; default apagado.

## Fase 4 — Verificación

- [x] Matriz encendido/apagado: `PS2_SCALE=1,2,3` (y 4×/6× si el coste lo permite) × 4:3,
      16:9 seguro y `--hud-wide` × FMV, HUD de gameplay, diálogo de dos retratos, menú
      principal, stage select y gameplay 3D; capturas deterministas y de ventana en
      `work/`, con SSIM/hashes y métricas de nitidez/artefactos.
- [x] Confirmar que con la opción apagada todo queda byte-idéntico a la línea base y con
      la opción encendida ningún escenario 3D pierde calidad ni cambia fuera de lo
      esperado; que el área segura, el pillarbox, las proporciones 4:3 y la ausencia de
      costuras del FMV (`(x+y) mod 64·scale`) se mantienen.
- [x] Comprobar el caso CPU (`PS2_GS=cpu`) y `PS2_SCALE=1` (no-op) y que no hay errores ni
      crashes en arranque/ventana.
- [x] Medir fps antes/después en 2× y 3× (FMV y gameplay con HUD) y documentar la tabla,
      la escala recomendada y si el filtro se limita por coste.
- [x] Revisar regresiones con los changes activos de 2D (`fix-hud-duplicated-safe-area`,
      `fix-dialogue-textbox-seams`, `fix-transparency-checker-pattern`): HUD sin duplicado,
      cuadro de diálogo sin costuras y efecto de transparencia igual.

**Gate**: métricas y capturas A/B completas; off byte-idéntico; on mejora medible sin
artefactos nuevos; sin regresión en 3D, widescreen, HUD, diálogo ni FMV; fps medidos.

## Fase 5 — Documentación y cierre

- [x] Documentar el flag, algoritmo, mediciones, tabla fps, límites (off/1×/CPU, no
      inventa detalle, no toca assets) y comandos en `docs/analysis/07-runtime-nativo.md`.
- [x] Actualizar `docs/widescreen.md`/`docs/es/widescreen.md`, `README.md`/`README.es.md`,
      `docs/STATUS.md`/`docs/es/STATUS.md` y `docs/portmaster.md` si aplica.
- [x] Sincronizar los specs `graphics` y `launcher` (`ancleto specs merge`) y archivar el
      change en `aspec/changes/archive/`.
- [x] Revisar `git status --short`: sin contenido del juego ni capturas (van en `work/`),
      parche actualizado y sin archivos temporales de worktrees.

**Gate**: documentación reproducible, specs sincronizados, change archivado y `git status`
limpio de contenido.

## Cierre (2026-12-27)

**Fase 0**: contrato del toggle en `launcher.ini`/`PS2_UPSCALE2D`/launcher (video); línea
base 1×/2×/3× de FMV 4:3 y `--hud-wide`, diálogo, menú, etapas y HUD 6905 en
`work/upscale2d/baseline/` (18/18 PASS, hashes y fps): tabla y comandos en
`docs/analysis/07-runtime-nativo.md` §Upscale opt-in de FMV y HUD 2D. Trazas
`work/upscale2d/trace-{fmv,hud,menu,stages,tutorial}.log`: 2D = uniform q ≥ 0,9 con TME
(FMV q=1, HUD/diálogo/menú q=1/2), excluidas las copias del framebuffer (`reads_framebuffer`),
los buffers offscreen de glow/blur `0x3F00`/`0x3E00` y los sprites `q=0` sin TME. Archivos
localizados: launcher (`app.hpp`, `config.cpp`, `platform.cpp`, `main.cpp`, `i18n.*`),
`docs/portmaster.md` (script).

**Fase 1** (`work/upscale2d/variant-table.json`): Catmull-Rom 4×4, Lanczos2,
bilinear+realce (nearest k=0,5/0,3 y medio k=0,5) y Catmull+tap32 medidos en FMV 2×/3×
(borde/Laplaciano/blockiness/SSIM/RMSE/fps). Ganador: Catmull-Rom 4×4 + clamp anti-ringing
al min/max de los 4 texeles más cercanos; Lanczos2 empata con el mismo coste (descartado
por coherencia con `blit.wgsl`); bilinear+realce es más barato (1,4×) pero con bordes en
escalera visibles (descartado); tap32 idéntico sin mejora de fps. Paleta: expansión CLUT
por tap en `convert()`; verificado color/alfa en subtítulos (SSIM 0,9944/RMSE 5,48) y
coste (`PS2_GPU_BENCH` diálogo 3× 209,5→255,3 ms; FMV CT32 53,3→95,4 ms). Mecanismo: bit
17 de `Setup.flags`, `cache.upscale` en la invalidación del setup (no en la clave de
batch); decisión documentada en `proposal.md` §Decisiones
(`upscale-fmv-hud-classification`, `upscale-fmv-hud-filter`).

**Fase 2**: `gs.cpp` (`kick`, `samples_frame_target`, `note_frame_target`), `gpu.cpp`
(`g_upscale2d`, `make_setup`, `draw`), `gs.wgsl` (`F_UPSCALE2D`, `sample_upscale`); runtime
y host recompilados; `patches/ps2-native-recomp-sword.patch` regenerado (28 archivos,
`git apply --check` y apply OK sobre `2635083` en worktree limpio); tests del runtime 8/8
en build CPU-only; regresión off byte-idéntica.

**Fase 3**: `Config.upscale2d`, `config.cpp` (load/save, alias), `platform.cpp`
(`PS2_UPSCALE2D=1|0`), checkbox «Upscale FMV y HUD»/«Upscale FMV & HUD» + ayuda, claves i18n
EN/ES, `docs/portmaster.md` (`OVERETHERIA_UPSCALE2D`), `config_test` 39 PASS (default,
roundtrip, alias, `apply_environment`) e `i18n_test` (126 claves), `ctest` 3/3.

**Fase 4** (`work/upscale2d/matrix-summary.json`): matrix 108 corridas PASS (6 escenas ×
3 encuadres × niveles 1×/2×/3× × on/off) + FMV 4×/6× (on/off). Off = línea base byte a
byte (18/18 4:3; referencias 16:9/wide y 4×/6×) e 1× on = off 18/18; CPU on = off.
Métricas: FMV edge +4,6 % (3×)/+4,9 % (2×), subtítulos +14 %, Laplaciano +16 %, bloqueo
1,352→1,224, SSIM 0,99992/RMSE 0,82; diálogo edge +5,6 %; HUD ch1 ROI +3,1 %; escenas
nearest (menú/etapas) bloqueo estable y bordes suaves. Grietas `--seams`: 0 en 43/wide a
1×–6× y en 16:9 seguro; píxeles 0 en on todos sobre contenido oscuro (ninguno en fondo
brillante). Ghost HUD 16:9 0,099 (<0,20); tutorial 4556 3× glow ≤3 LSB sin damero.
Coste: FMV 4:3 on vs off 27,0→12,4 fps (2×), 17,3→7,0 (3×), +42 ms/%Δ GPU bench; gameplay
ch1 −1 %/−7 % fps y +7 % chip; diálogo 6,63→5,51 (2×), 3,83→2,95 (3×); menú 9,39→8,00 (3×).

**Fase 5**: documentación en `docs/analysis/07-runtime-nativo.md`,
`docs/widescreen.md`/`docs/es/widescreen.md`, `README.md`/`README.es.md`,
`docs/STATUS.md`/`docs/es/STATUS.md`, `docs/status/port_status.json` (+SVG), `launcher/README.md`;
specs `graphics` y `launcher` sincronizados; change archivado; `git status` sin contenido
del juego ni capturas (`work/` ignorado).
