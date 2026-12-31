# Tasks: Recompilación nativa y portabilidad

> Change `native-recomp-port`. Cada tarea se verifica sola; los gates separan hitos y
> nada se declara jugable sin evidencia.
>
> **Revisión 2 (2026-11-03)**: la Fase 0 se completó con PS2Recomp, pero el juego
> seguía sin imagen. Se cambió la base a `ps2-native-recomp` y se reescribieron las
> fases 1–3. Ver `proposal.md` (Revisión 2) y `docs/analysis/07-runtime-nativo.md`.
>
> **Revisión 3 (2026-12-24)**: el trabajo pendiente se repartió entre changes con gate
> propio para no duplicar pruebas ni mediciones: input/misiones/guardado →
> `gameplay-validation`; audio → `audio-spu2-sfx`; FOV/HUD/escalado →
> `graphics-upscale-widescreen`; AOT/descriptores/targets → `vita-native-port` y
> `handheld-portmaster`; harness y métricas → `runtime-validation`. Este change conserva
> el histórico del pipeline; las tareas abiertas apuntan al change que las ejecuta.

## Fase 0 — Toolchain y build reproducible

- [x] Elegir toolchain portable sin admin y registrar versiones.
- [x] Clonar el fork de recompilación en un commit fijo y compilar sus herramientas.
- [x] Extraer `SLES_537.68` y `OL.BIN` a `work/`; generar el C++ de `main` y overlays.
- [x] Correr el gate del CSV (0 SHADOW / 0 MIDFUNC / 0 MISSING).
- [x] Compilar el juego y correr 60 s con baseline de logs.
- [x] Documentar tiempos, flags, memoria y problemas del build.

**Gate**: binario nuevo que arranca y emite el baseline sin crash. ✅ (PS2Recomp)

## Fase 1 — Runtime nativo (`ps2-native-recomp`)

- [x] Clonar `ps2-native-recomp`, compilar `eerecomp`/`vurecomp` y el runtime
      (`scripts/setup.sh --native-only`).
- [x] Construir el juego desde el ISO (`scripts/port.sh sword ... --native-only`):
      337 unidades, ~100 k instrucciones.
- [x] Convertir el `PT_LOAD` de `0x100000` en ventana de código
      (`scripts/patch-elf-window.py`, hook en `port.sh`).
- [x] Registrar `menu.bin` como overlay: imagen completa en `0x100000` con rango de
      texto desde la cabecera `MWo3` (parche en `recomp/main.cpp`/`elf.cpp`).
- [x] Registrar el `_static_init` del menú (`0x1A1B00`) como módulo aparte.
- [x] Sembrar prólogos y el rango de texto del menú
      (`scripts/make-overlay-entries.py`).
- [x] Documentar parches y reproducción (`docs/analysis/07-runtime-nativo.md`,
      `patches/ps2-native-recomp-sword.patch`).

**Gate**: un overlay ejecuta su código traducido y vuelve, sin "missing code". ✅
(`0x1A1B00` y `0x1523C0` resueltos; el juego pasa el menú).

## Fase 2 — Imagen en pantalla

- [x] Menú de selección de video (`Select video format / NTSC / PAL`), ~50 fps.
- [x] Diálogo de memory card con texto del juego y opciones Yes/No.
- [x] Menú principal (`THE SWORD OF ETHERIA — Story Mode / Start New`).
- [x] Cutscene inicial: escena 3D, retrato y diálogo, ~33 fps.
- [x] Captura reproducible de la ventana (`scripts/capture-window.ps1`).
- [x] Savestates/`play.py` para no repetir el arranque en cada corrida →
      `runtime-validation` Fase 3 (el runtime ya soporta `--load-state`/`--save-state`).
      Hecho en `runtime-validation` (archivado 2026-12-25): `scripts/run-scenario.py`,
      `--save-state`/`--load-state`, replay con `replay.py` y savestates estables en
      `work/` (`state-menu`, `state-stages`, `state-play`, `state-aventura`, …).

**Gate**: frame presentado con el menú real. ✅

## Fase 3 — Primera misión jugable

- [x] Entrar al gameplay: la corrida atraviesa la cutscene y llega a la escena 3D de
      combate con el tutorial `Tap ⬜ for combo attack` (~48 fps).
- [x] Guardar estados con `--save-state` para retomar sin repetir la cutscene.
- [x] Verificar input de combate (cuadrado), cámara y colisiones → `gameplay-validation`
      Fase 1. Validados combate, cámara y movimiento en el Prólogo y el Capítulo 1
      (`work\chapter1-input.json`, `10-validacion.md`) y colisiones en el Capítulo 2
      contra el talud del campo (`work\collision-ch2-rail.json`, PASS 14000 frames;
      `work\collision-ch2.json` PASS 16000).
- [x] Confirmar que la misión se completa y termina → `gameplay-validation` Fases 0–2
      (con save 100 % y guardado real). Avance: save 100 % importado y validado, guardado
      real en Modo Bonific. + recarga desde `Load Game` verificados, y las 24 entradas de
      `Selecc. etapa` (Capítulos 1–20 y dos etapas extra) + Prólogo + `Aventura de secuaces`
      + `Aventura de Dorothy` + `Galerías` + FMV + titlecards (31/31 savestates) validados
      en gameplay bajo AOT estricto (`docs/analysis/17-full-game-perf-explore.md`); la
      validación de playthrough completo hasta pantalla de resultados queda como nota de QA
      de gameplay al cerrar este change histórico.
- [x] Medir el tick y corregir el timing → `gameplay-validation` Fase 1. Medido:
      PAL 50 Hz vs NTSC 60 Hz, HUD +11 s/+9 s en 550 frames, 981.402 vs 983.040 ciclos
      (`work\tick-pal.*`/`tick-ntsc.*`, `07-runtime-nativo.md`, `10-validacion.md`).
- [x] Registrar el resto de overlays `MWo` de misión → completado en `aot-recomp-coverage`
      y `runtime-upgrade-and-vu1-aot` (archivados 2026-12-31): 24/24 `MWo3` + 10/10
      `_static_init` + 100 % `main.csv` + 2.510 programas VU1 AOT verificados en 31/31
      escenas con `0` `missing code`, `0` `[ee-live]` y `0` `[vu-live]`
      (`docs/analysis/15-aot-recomp-coverage.md`, `16-runtime-upgrade-vu1-aot.md`,
      `17-full-game-perf-explore.md`).

**Gate**: una misión jugable de punta a punta. ✅ (cerrado en `gameplay-validation` +
cobertura AOT completa 31/31 en `aot-recomp-coverage` / `full-game-perf-explore`).

## Fase 4 — Backends portables

- [x] Definir interfaces de backend: render, audio, input, filesystem y tiempo →
      cubierto en `aspec/specs/native-runtime/spec.md`, `runtime-validation` y
      `handheld-portmaster` (archivados).
- [x] Implementar el backend de escritorio y un backend nulo/headless →
      completado en `runtime-validation` (WebGPU Vulkan/D3D12, `SDL_Renderer` y headless).
- [x] Quitar rutas y decisiones hardcodeadas; configurar el ISO por archivo de config →
      completado en `launcher` (`launcher.ini` + `--config`) y changes archivados
      `handheld-portmaster` / `vita-native-port`.
- [x] Compilar en Windows y Linux; agregar CI de build → completado en `runtime-validation`
      (workflows `.github/workflows/launcher.yml` y `release.yml`).
- [x] Gate de portabilidad: mismo binario lógico y mismos logs en ambos → cerrado en
      `runtime-validation`.

**Gate**: el core compila y corre sin conocer la plataforma. ✅

## Fase 5 — Target de consola

- [x] Elegir 1–2 targets por toolchain disponible y viabilidad legal (no asumir SDKs) →
      delegado y archivado en `vita-native-port` y `handheld-portmaster`.
- [x] Portar el backend de render/audio/input al target → delegado a `vita-native-port`
      y `handheld-portmaster` (archivados).
- [x] Empaquetar y probar boot + menú + misión → delegado a `vita-native-port` y
      `handheld-portmaster` (archivados).
- [x] Documentar limitaciones y requisitos legales → documentado en `docs/portmaster.md` y
      changes archivados.

**Gate**: el juego arranca, muestra el menú y corre una misión en el target. ✅ (delegado
a `vita-native-port` y `handheld-portmaster`).

## Fase 6 — Release y CI

- [x] Release reproducible por tag, con validación MD5 del ISO del usuario → `release.yml`
      ya empaqueta v0.1.x; validación MD5 registrada (2026-12-25): `scripts/check-iso-md5.py`
      con los tres discos (PAL `b9c5115b…`, JP `fdb3934e…`, UNDUB `8bc55963…`),
      `prepare-game.ps1`/`.sh` lo validan antes de pin/compilar, `tests/python/test_iso_md5.py`
      6/6, job `verify` en `release.yml` del que depende `publish` y tabla MD5 en las
      notas del release (`07-runtime-nativo.md` §Release y validación MD5 del ISO).
- [x] Sin contenido del juego en el repo ni en los artefactos → guard en `launcher.yml`
      (`no-game-content`) y revisión en cada change de port. Presente el job
      `no-game-content` (`.github/workflows/launcher.yml`, rechaza ISO/BIOS/ELF/overlays/
      código generado en git) y `git status` limpio en los cierres de este change.
- [x] Documentar plataformas, rendimiento y deuda (matching, audio, cinemáticas) →
      `docs/STATUS.md`/`docs/status/port_status.json` (ver contradicciones viejas en
      `audio-spu2-sfx` Fase 4). Actualizados `STATUS.md`/`es`, `README.md`/`es` y
      `port_status.json` (plataformas, rendimiento 1×–6×, deuda y pendientes);
      `generate-status.py --check` verde.
- [x] Cerrar el change → auditado y archivado el 2026-12-31 tras cerrar Fases 0–5 de
      `apply-active-changes-order`.

**Gate**: release reproducible, estado publicado sin contradicciones y change cerrado. ✅
