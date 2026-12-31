# Tasks: Ejecución ordenada de los changes activos (AOT, rendimiento y menú in-game)

> Orquestador ejecutable con `/cleto-apply apply-active-changes-order`. Cada fase delega
> el trabajo técnico al change hijo correspondiente mediante `/cleto-apply <change>`,
> valida su gate (tests, parche limpio y `git status --short`) y lo archiva antes de
> avanzar a la siguiente fase.

## Fase 0 — Limpieza de tablero y normalización de numeración

- [x] 0.1 Archivar `aspec/changes/hd-titlecards-generator-and-perf` (ya completado `13/13` en `d93675f`): fusionar sus delta specs (`ancleto specs merge --change hd-titlecards-generator-and-perf`) si aún no se fusionaron y mover el change a `aspec/changes/archive/2026-12-31-hd-titlecards-generator-and-perf/`.
- [x] 0.2 Resolver la colisión de prefijo `16-` en `docs/analysis/` actualizando las rutas destino en los changes hijos antes de ejecutarlos:
      `aot-recomp-coverage` → `docs/analysis/15-aot-recomp-coverage.md`;
      `runtime-upgrade-and-vu1-aot` → `docs/analysis/16-runtime-upgrade-vu1-aot.md`;
      `full-game-perf-explore` → `docs/analysis/17-full-game-perf-explore.md`;
      `combat-gpu-stutters-and-cache` → `docs/analysis/18-combat-gpu-stutters.md`;
      `ingame-pc-menu-explore` → `docs/analysis/19-ingame-pc-menu-explore.md`.

## Fase 1 — Cobertura AOT de EE y protección `MWo3` (`aot-recomp-coverage`)

- [x] 1.1 Ejecutar `/cleto-apply aot-recomp-coverage` hasta completar todas sus tareas (`aspec/changes/aot-recomp-coverage/tasks.md`): protección `MWo3` en `ee_live.cpp::trim_overlays()`, `--heuristic-end` en `eerecomp`, contador `[vu1] interpret calls`, `register-overlay.py` + `seed-main-entries.py` + guardia PAL/JP en `prepare-game.{sh,ps1}`, `scripts/audit-recomp-coverage.py` y `docs/analysis/15-aot-recomp-coverage.md`.
- [x] 1.2 Verificar gate de salida de Fase 1: `audit-recomp-coverage.py --static --check` verde (`main.csv` 100 %, `0` `stop()` en `rodata`, 24/24 `MWo3`), `git apply --check` limpio sobre `patches/ps2-native-recomp-sword.patch`, tests Python/C++ y `node scripts/check-docs.mjs` verdes, y `git status --short` sin contenido del juego.
- [x] 1.3 Fusionar delta specs y archivar `aot-recomp-coverage` en `aspec/changes/archive/`.

## Fase 2 — VU1 AOT y actualización confiable del runtime (`runtime-upgrade-and-vu1-aot`)

- [x] 2.1 Ejecutar `/cleto-apply runtime-upgrade-and-vu1-aot` hasta completar todas sus tareas (`aspec/changes/runtime-upgrade-and-vu1-aot/tasks.md`): `scripts/register-vu1.py`, marcadores versionados finales (`overlays/.registered`, `vu1/.registered`, `.patch-hash`), detección y botón *Update runtime* en `launcher/src/` (EN/ES) y `docs/analysis/16-runtime-upgrade-vu1-aot.md`.
- [x] 2.2 Verificar gate de salida de Fase 2: instalación limpia con `0` compilaciones `[vu-live]` y `0` `[ee-live]` en escenas validadas, tests Python + launcher C++ (`config_test`, `i18n_test`) + runtime C++ + `node scripts/check-docs.mjs` verdes, y `git status --short` limpio.
- [x] 2.3 Fusionar delta specs y archivar `runtime-upgrade-and-vu1-aot` en `aspec/changes/archive/`.

## Fase 3 — Mapa de rendimiento del juego completo (`full-game-perf-explore`)

- [x] 3.1 (Opcional recomendado) Adelantar únicamente la tarea `1.1` de `combat-gpu-stutters-and-cache` (`SubmitReason` + línea final `[perf-summary]` en `gpu.cpp`, solo telemetría sin alterar render ni caché) para obtener el desglose de submits mid-frame durante el barrido de 30 escenas.
- [x] 3.2 Confirmar disponibilidad local de `BESLES-53768OZSAV.psu` (o `work/memcard-100.ps2`) bajo `work/save/` (fuera de git). Si aún no está presente, ejecutar solo la Fase 1 de `full-game-perf-explore` (harness/catálogo/tests) y pausar para decidir con el usuario si importar el save o adelantar la Fase 4 con los savestates locales existentes.
- [x] 3.3 Ejecutar `/cleto-apply full-game-perf-explore` hasta completar todas sus tareas (`aspec/changes/full-game-perf-explore/tasks.md`): `scripts/perf-scenes-full.json`, `scripts/build-perf-states.py`, extensión de `scripts/perf-bench.py`, barrido completo + `--deep-top 5`, `docs/analysis/17-full-game-perf-explore.md` y registro de escenas **Rojo** como gates en `combat-gpu-stutters-and-cache`.
- [x] 3.4 Verificar gate de salida de Fase 3: `tests/python/test_perf_full_catalog.py` y `node scripts/check-docs.mjs` verdes, `git status --short` sin `.psu`/`.ps2`/`.state`/`.png`/`work/`, fusionar delta specs y archivar `full-game-perf-explore`.

## Fase 4 — Optimización GPU de combate 3D (`combat-gpu-stutters-and-cache`)

- [x] 4.1 Ejecutar `/cleto-apply combat-gpu-stutters-and-cache` hasta completar todas sus tareas (`aspec/changes/combat-gpu-stutters-and-cache/tasks.md`) usando las escenas **Rojo** de Fase 3 como banco A/B: telemetría `SubmitReason`/`[perf-summary]` (si no se adelantó en `3.1`), eliminación de splits mid-frame en `g_cache_ring`, caché cross-batch de `decode`, optimizaciones medidas de glow/`snapshot` y `docs/analysis/18-combat-gpu-stutters.md`.
- [x] 4.2 Verificar gate de salida de Fase 4: paridad visual SHA-256 (`PS2_PRESENT_DUMP` / `cmp -s`) en combate 3D, diálogos, FMV y titlecards, `9/9` tests de runtime C++, `git apply --check` limpio sobre `patches/ps2-native-recomp-sword.patch`, `node scripts/check-docs.mjs` verde y `git status --short` limpio.
- [x] 4.3 Fusionar delta specs y archivar `combat-gpu-stutters-and-cache` en `aspec/changes/archive/`.

## Fase 5 — Exploración de menú in-game estilo PC (`ingame-pc-menu-explore`)

- [x] 5.1 Ejecutar `/cleto-apply ingame-pc-menu-explore` hasta completar todas sus tareas (`aspec/changes/ingame-pc-menu-explore/tasks.md`): auditoría `WGPUStringView`/ImGui y `PS2_SPU2_MIX_AUDIT=1`, contrato `SettingsBridge`, banco de audio y video en vivo (más spike de escala `1×–6×`), comparativa Prototipo A (ImGui) vs Prototipo B (`quickmenu+`), persistencia compartida `--config launcher.ini` y `docs/analysis/19-ingame-pc-menu-explore.md`.
- [x] 5.2 Verificar gate de salida de Fase 5: tests unitarios de `launcher/tests/config_test.cpp` y mezcla SPU2 en verde, comparativa A vs B documentada con recomendación explícita, `git status --short` limpio, y archivar `ingame-pc-menu-explore` (o dejar acordado el change definitivo de producción con el usuario).

## Fase 6 — Auditoría de `native-recomp-port` y cierre

- [x] 6.1 Auditar las tareas pendientes de `aspec/changes/native-recomp-port/tasks.md` contra los gates cerrados en Fases 1–5 y los changes ya archivados (`gameplay-validation`, `audio-spu2-sfx`, `runtime-validation`, `vita-native-port`, `handheld-portmaster`), y acordar con el usuario su archivo o actualización.
- [x] 6.2 Ejecutar verificación global final (suite Python, tests C++ de launcher y runtime, `node scripts/check-docs.mjs`, `git status --short` sin contenido del juego) y archivar `apply-active-changes-order`.
