# Proposal: Validación robusta del runtime y del juego

## Problem

La verificación actual depende de corridas manuales y scripts ad hoc, y no protege las
decisiones tomadas:

- El runtime vive en el clon pineado `tools/ps2-native-recomp` (ignorado). Sus tests
  unitarios (`ps2vuregtest`, `ps2savetest`, `ps2thbasetest`, `ps2sifcmdtest`,
  `ps2iopboundstest`, `ps2discinputtest`, `ps2padtest`) están declarados
  `EXCLUDE_FROM_ALL` y ningún job de CI los compila ni ejecuta.
- Nuestros parches solo tienen una transcripción Python de la envolvente SPU2
  (`scripts/spu2-envelope-check.py`). No hay test C++ que falle contra el código sin el
  fix ni cubra el reciclaje de voces o el modo carpeta del disco.
- `scripts/play-sword.ps1` y `scripts/capture-window.ps1` usan `Start-Sleep` con tiempos
  de pared y pulsos por frames fijos; una regresión visual o de comportamiento se detecta
  mirando capturas a mano.
- El guardado real no se podía probar porque el juego no guarda hasta terminar el
  tutorial, que es largo. Existe un save al 100 % del usuario en
  `OneDrive/barkley/sword_of_etheria_pal.zip` (`BESLES-53768OZSAV.psu`, 159.232 B, 14
  archivos: `icon.sys`, `slime1.ico`, datos del juego y `save0001`…`save0011`, 6.460 B
  cada uno), pero el tool solo trae `mcformat.py` (crea y verifica tarjetas) y no un
  importador PSU.
- El CI actual (`launcher.yml`, `decomp.yml`, `pages.yml`) cubre launcher, i18n, decomp y
  el sitio; el comportamiento del juego (menú, cutscene, misión, audio, video) no se
  ejerce en automatización.
- El tool upstream ya trae un harness maduro que no estamos explotando: `autotests.py`
  (suite `ps2autotests` ISC), `play.py` (movimientos por frame + savestates + frames),
  `replay.py` (`--record`/`.inputs`, reproducción headless con checkpoints cada 15
  frames), `test_memcard.py` (casos de escritura segura de tarjeta), `test_live_image.py`,
  `soundcheck.py`, `wavcheck.py`, `speedcheck.py`.

## Proposed change

Construir un harness de validación en capas, reutilizando lo que ya existe en el tool
pineado y agregando lo específico de este repo:

1. **Línea base y reutilización**: correr los tests unitarios del runtime y un
   subconjunto de `ps2autotests` para medir qué cubren hoy y documentar los huecos.
2. **Save 100 % e importador PSU**: script `scripts/mc-import-psu.py` que convierte un
   `.psu` (cabecera + entradas de 512 B + datos alineados a 1024 B) en una memory card
   `.ps2` formateada y válida; verificación con `mcformat.py check`; savestates de
   referencia para entrar a misión(es), menú y escena 3D sin repetir el tutorial.
3. **Tests unitarios del código propio**: targets C++ añadidos por el parche
   (`ps2spu2test`, `ps2disctest`) y tests Python para los scripts del repo, con fixtures
   sintéticos y sin contenido del juego.
4. **Escenarios deterministas**: runner `scripts/run-scenario.py` que usa `--frames`,
   `--rtc` fijo, `--press`/`--axis` por frame, `--frames-dir`/`--frame-at`,
   `--memcard`, `--save-state`/`--load-state` y modo headless; validaciones por log,
   estado y métricas, sin `Start-Sleep`.
5. **Regresión por replay**: grabar sesiones con `--record` por hito y reproducirlas con
   `replay.py` headless como gate de comportamiento.
6. **Métricas visuales y de audio**: resolución, píxeles no vacíos, histograma, hash
   perceptual/SSIM contra una referencia y umbrales; RMS/bandas con los scripts del tool.
   Las imágenes y WAV quedan en `work/`; a git solo van métricas y comandos.
7. **CI**: job `runtime.yml` que compila y corre los tests unitarios, tests Python,
   `mcformat.py --selftest` y un subconjunto de `ps2autotests` sintéticos; los escenarios
   con ISO/save del usuario quedan opt-in locales.

## Scope

**In of scope**

- Importador PSU → memory card `.ps2` y tests con fixtures sintéticos.
- Tests C++ del runtime mediante `patches/ps2-native-recomp-sword.patch`.
- Tests Python de `scripts/patch-elf-window.py`, `register-overlay.py`,
  `make-overlay-entries.py`, `extract-disc.py` y el importador PSU.
- Runner de escenarios deterministas y adaptadores sobre `play.py`/`replay.py`.
- Métricas de frames y audio con umbrales documentados para los gates de gráficos y audio.
- Job de CI sin contenido del juego y documentación en `docs/analysis/10-validacion.md`.

**Out of scope**

- Versionar ISO, save 100 %, memory cards, capturas, WAV o código generado.
- Correr el juego completo en CI público.
- Reescribir el harness upstream (se usa lo existente con adaptadores mínimos).
- Cambiar el comportamiento del juego o del launcher.
- Pruebas de rendimiento en hardware handheld (van en `handheld-portmaster`).

## Risks

- **Fixtures con contenido del juego**: el save 100 % y las imágenes derivan del juego.
  *Mitigación*: viven solo en `work/`; los tests versionados usan datos sintéticos;
  `.gitignore` y revisión previa a cada commit.
- **Determinismo frágil**: el juego usa reloj y entradas; dos corridas pueden divergir.
  *Mitigación*: `--rtc` fijo, pulsos por frame, headless, savestate de arranque y
  `replay.py` para comparar checkpoints.
- **Multiplicación de scripts**: el tool ya hace casi todo. *Mitigación*: adaptadores
  finos; no duplicar lógica de `play.py`, `replay.py` ni `mccheck`.
- **CI sin contenido no prueba el juego**: un verde de CI no implica jugable.
  *Mitigación*: separar explícitamente gates de CI (unitarios/sintéticos) y gates
  locales con ISO/save documentados con comando.
- **Umbrales visuales/audio ruidosos**: diferencias de compilador o timing. *Mitigación*:
  métricas estructurales (proporción, barras negras, RMS por ventana) y márgenes
  medidos, no comparación binaria de imágenes.
- **El parche crece**: tests dentro del clon ignorado se aplican vía parche. *Mitigación*:
  mantener los tests en archivos nuevos del parche y revisarlos al re-pinear el commit.

## Decisions

### harness-reuses-upstream

- **memory_key**: `harness-reuses-upstream`
- **Elección**: reutilizar `autotests.py`, `play.py`, `replay.py`, `test_memcard.py` y
  `mcformat.py` del commit pineado, con adaptadores propios mínimos.
- **Descartado**: escribir un runner de pruebas de juego desde cero.
- **Justificación**: ya implementan movimientos por frame, savestates, replay con
  checkpoints, ECC/FS de memory card y la suite ps2autotests.
- **Refs**: `tools/ps2-native-recomp/scripts/`, `tools.lock.toml`.
- **Estado**: propuesta (2026-12-24).

### frame-based-determinism

- **memory_key**: `frame-based-determinism`
- **Elección**: los escenarios usan frames, `--rtc` fijo, entradas `--press`/`--axis`,
  savestates y modo headless; nunca `Start-Sleep`.
- **Descartado**: temporizadores de pared y capturas manuales como único gate.
- **Justificación**: hace reproducibles las corridas y comparables los resultados entre
  Windows y Linux.
- **Refs**: `scripts/play-sword.ps1`, `host/main.cpp` (flags `--frames`, `--press`,
  `--save-state`, `--load-state`, `--rtc`, `--record`, `--replay`).
- **Estado**: propuesta (2026-12-24).

### psu-import-local-only

- **memory_key**: `psu-import-local-only`
- **Elección**: implementar `scripts/mc-import-psu.py` en el repo (MIT) y mantener el
  `.psu` del usuario y la tarjeta generada únicamente en `work/`.
- **Descartado**: versionar la memory card o el save, o depender de una herramienta
  externa de terceros.
- **Justificación**: el save es obra derivada/contenido del juego y no puede publicarse;
  el formato ya está diseccionado (14 archivos, datos alineados a 1024 B).
- **Refs**: `OneDrive/barkley/sword_of_etheria_pal.zip` (local),
  `tools/ps2-native-recomp/scripts/mcformat.py`.
- **Estado**: propuesta (2026-12-24).

### unit-tests-through-patch

- **memory_key**: `unit-tests-through-patch`
- **Elección**: los tests C++ del runtime se agregan mediante
  `patches/ps2-native-recomp-sword.patch` y se compilan con ninja.
- **Descartado**: tests fuera del clon o confiar solo en transcripciones Python.
- **Justificación**: el código parcheado (SPU2, disco) debe probarse contra el binario
  real y sobrevivir al re-pin del commit.
- **Refs**: `patches/ps2-native-recomp-sword.patch`, `tools/ps2-native-recomp/CMakeLists.txt`.
- **Estado**: propuesta (2026-12-24).

### ci-game-agnostic

- **memory_key**: `ci-game-agnostic`
- **Elección**: el CI público corre solo tests sintéticos/sin contenido del juego; los
  escenarios con ISO y save 100 % son opt-in locales documentados.
- **Descartado**: descargar el juego o subir fixtures derivados al CI.
- **Justificación**: guardrail del repo y licencias; además el build completo del juego
  requiere el ISO del usuario.
- **Refs**: `AGENTS.md` §Guardrails, `.github/workflows/launcher.yml`.
- **Estado**: propuesta (2026-12-24).

### metrics-not-screenshots

- **memory_key**: `metrics-not-screenshots`
- **Elección**: versionar JSON de métricas y comandos de reproducción; las capturas,
  frames y WAV se quedan en `work/`.
- **Descartado**: golden images o WAV en git.
- **Justificación**: son contenido derivado del juego y frágiles entre plataformas.
- **Refs**: `.gitignore`, `scripts/generate-status.py` (patrón de métricas verificables).
- **Estado**: propuesta (2026-12-24).
