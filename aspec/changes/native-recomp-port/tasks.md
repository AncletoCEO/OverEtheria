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
- [ ] Confirmar que la misión se completa y termina → `gameplay-validation` Fases 0–2
      (con save 100 % y guardado real). Avance: save 100 % importado y validado, guardado
      real en Modo Bonific. + recarga desde `Load Game` verificados, y las 24 entradas de
      `Selecc. etapa` (Capítulos 1–20 y dos etapas extra) llegan a gameplay; falta el
      flujo de fin de misión.
- [x] Medir el tick y corregir el timing → `gameplay-validation` Fase 1. Medido:
      PAL 50 Hz vs NTSC 60 Hz, HUD +11 s/+9 s en 550 frames, 981.402 vs 983.040 ciclos
      (`work\tick-pal.*`/`tick-ntsc.*`, `07-runtime-nativo.md`, `10-validacion.md`).
- [ ] Registrar el resto de overlays `MWo` de misión → `vita-native-port` /
      `handheld-portmaster` Fase 1 (paquete AOT) y `runtime-validation`. Avance
      (2026-12-24): `mission12.bin` registrada tras el dump de RAM de Aventura de
      secuaces (`00154000_1821BC73.bin`, 36336 entradas, 377 unidades; ver
      `docs/analysis/10-validacion.md`); quedan los demás módulos. Avance
      (2026-12-25): las 24 entradas de `Selecc. etapa` se validaron hasta misión con
      ventanas en vivo (`games/sword/ee-live/`); el paquete AOT sigue en
      `vita-native-port`/`handheld-portmaster`.

**Gate**: una misión jugable de punta a punta (aunque sea sin audio). ⏳ se valida en
`gameplay-validation`.

## Fase 4 — Backends portables

- [ ] Definir interfaces de backend: render, audio, input, filesystem y tiempo →
      `native-runtime` spec; estado real en `runtime-validation`/`handheld-portmaster`.
- [ ] Implementar el backend de escritorio y un backend nulo/headless →
      `runtime-validation` (headless ya usado por `play.py`).
- [ ] Quitar rutas y decisiones hardcodeadas; configurar el ISO por archivo de config →
      `handheld-portmaster` Fase 2 (handheld) y `vita-native-port` Fase 2.
- [ ] Compilar en Windows y Linux; agregar CI de build → `runtime-validation` Fase 5;
      cross-build ARM64 en `handheld-portmaster` Fase 0/4.
- [ ] Gate de portabilidad: mismo binario lógico y mismos logs en ambos →
      `runtime-validation` Fase 3.

**Gate**: el core compila y corre sin conocer la plataforma. ⏳ repartido en
`vita-native-port`/`handheld-portmaster`.

## Fase 5 — Target de consola

- [ ] Elegir 1–2 targets por toolchain disponible y viabilidad legal (no asumir SDKs) →
      PS Vita en `vita-native-port`; handheld ARM64/PortMaster en `handheld-portmaster`.
- [ ] Portar el backend de render/audio/input al target → los dos changes anteriores.
- [ ] Empaquetar y probar boot + menú + misión → los dos changes anteriores.
- [ ] Documentar limitaciones y requisitos legales → los dos changes anteriores.

**Gate**: el juego arranca, muestra el menú y corre una misión en el target. ⏳
repartido.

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
- [ ] Cerrar el change → cuando los changes derivados cierren sus gates respectivos.

**Gate**: release reproducible, estado publicado sin contradicciones y change cerrado.
