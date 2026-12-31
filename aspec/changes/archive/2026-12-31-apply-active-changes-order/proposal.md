# Proposal: Ejecución ordenada de los changes activos (AOT, rendimiento y menú in-game)

## Problem

Actualmente existen **7 changes activos** en `aspec/changes/` que tocan capas compartidas del repositorio (`patches/ps2-native-recomp-sword.patch`, `scripts/prepare-game.{sh,ps1}`, `runtime/src/gs/gpu/gpu.cpp`, `launcher/src/` y `docs/analysis/`):

1. `hd-titlecards-generator-and-perf` — ya completado (`13/13` tareas en `d93675f`), solo pendiente de archivo.
2. `aot-recomp-coverage` — cobertura AOT completa de `main` + 24 overlays `MWo3`, protección en `ee_live.cpp::trim_overlays()`, guardia PAL vs JP y cota de `rodata`.
3. `runtime-upgrade-and-vu1-aot` — extracción AOT de microprogramas VU1 desde `SLES_537.68`, marcadores versionados (`overlays/.registered`, `vu1/.registered`, `.patch-hash`) y aviso *Update runtime* en el launcher.
4. `full-game-perf-explore` — barrido sistemático de ~30 escenas con el save al 100 % para identificar etapas en Rojo/Amarillo/Verde.
5. `combat-gpu-stutters-and-cache` — optimización GPU en combate 3D (`g_cache_ring`, deduplicación cross-batch de `decode`, glow/`snapshot`, telemetría `SubmitReason`/`[perf-summary]`).
6. `ingame-pc-menu-explore` — exploración comparativa de menú in-game estilo PC (Dear ImGui vs `quickmenu+`), audio/video en vivo y persistencia compartida `launcher.ini`.
7. `native-recomp-port` — meta-change histórico paraguas cuyas tareas fueron delegadas a changes derivados (varios ya archivados).

Aplicar estos changes en un orden arbitrario provoca retrabajo y mediciones contaminadas:
- Ejecutar `runtime-upgrade-and-vu1-aot` antes que `aot-recomp-coverage` obliga a incrementar dos veces la versión de `overlays/.registered` y re-editar `prepare-game.{sh,ps1}` al cambiar el sembrado de `main` y de los 24 overlays.
- Ejecutar `full-game-perf-explore` antes de cerrar ambos changes AOT mezcla hitches reales de GPU/CPU con compilaciones en vivo `[ee-live]` y `[vu-live]`.
- Ejecutar `combat-gpu-stutters-and-cache` antes de `full-game-perf-explore` optimiza a ciegas sin las escenas **Rojo** del juego completo como banco A/B.
- Ejecutar `ingame-pc-menu-explore` antes de estabilizar `gpu.cpp`, `launcher/src/` y `patches/ps2-native-recomp-sword.patch` introduce conflictos directos de rebase y distorsiona el benchmark de overhead UI.
- Además existe una colisión de numeración en `docs/analysis/`: tanto `aot-recomp-coverage` como `combat-gpu-stutters-and-cache` reservan el prefijo `16-`.

## Proposed change

Crear un change orquestador (`apply-active-changes-order`) ejecutable paso a paso con `/cleto-apply apply-active-changes-order` que aplique, verifique y archive los changes activos en secuencia óptima:

1. **Fase 0 — Limpieza y numeración**: archivar `hd-titlecards-generator-and-perf` (ya completo) y normalizar los nombres destino en `docs/analysis/` (`15` a `19`) para eliminar la colisión `16-`.
2. **Fase 1 — `aot-recomp-coverage`**: aplicar y archivar la base EE AOT, protección `MWo3`, guardia PAL/JP, cota `rodata`, contador `vu::interpret` y auditoría estática.
3. **Fase 2 — `runtime-upgrade-and-vu1-aot`**: aplicar y archivar el extractor VU1 AOT, los marcadores versionados finales y la detección *Update runtime* en el launcher.
4. **Fase 3 — `full-game-perf-explore`**: (con micro-atajo opcional de telemetría `SubmitReason`/`[perf-summary]` de `combat-gpu-stutters-and-cache` Tarea `1.1`) aplicar y archivar el barrido completo de ~30 escenas para alimentar con evidencia real la Fase 4.
5. **Fase 4 — `combat-gpu-stutters-and-cache`**: aplicar y archivar las optimizaciones GPU sobre las escenas **Rojo** medidas, dejando `gpu.cpp` y `patches/ps2-native-recomp-sword.patch` estables.
6. **Fase 5 — `ingame-pc-menu-explore`**: aplicar y concluir la exploración de menú in-game (audio/video en vivo, ImGui vs `quickmenu+`, `launcher.ini` compartido) sobre el runtime ya AOT y optimizado.
7. **Fase 6 — Auditoría de `native-recomp-port` y cierre**: revisar el meta-change histórico contra los gates ya cumplidos, decidir su archivo con el usuario y cerrar este orquestador.

> **Nota sobre `specs/`**: este change es un plan de orquestación y no introduce requisitos de comportamiento propios; cada change hijo conserva, valida y fusiona sus propios delta specs en `aspec/changes/<hijo>/specs/`. Por ello se omite `specs/` en este change conforme a `ancleto-propose`.

## Scope

**In scope**
- Orquestación secuencial (`/cleto-apply` + verificación de gates + archivo) de los 5 changes de trabajo activos y el archivo inmediato de `hd-titlecards-generator-and-perf`.
- Normalización de la numeración correlativa en `docs/analysis/15..19`.
- Control de higiene git (`git status --short`, cero contenido del juego rastreado) y suites de validación entre cada fase.
- Revisión final del estado de `native-recomp-port`.

**Out of scope**
- Modificar el alcance técnico interno o los requisitos de negocio de cada change hijo (salvo resolver la colisión de numeración `16-` en `docs/analysis/` y retroalimentar las escenas Rojo en Fase 3 → Fase 4 como ya prevé `full-game-perf-explore`).
- Duplicar las tareas detalladas o los delta specs que ya viven en cada change hijo.
- Versionar contenido del juego (`.iso`, `.psu`, `.ps2`, `.state`, `.bin`, capturas PNG o `work/`).

## Risks

- **Prerrequisito local de `BESLES-53768OZSAV.psu` en Fase 3**: si el archivo del save al 100 % todavía no se copió a `work/save/` en Linux, la Fase 2–3 de `full-game-perf-explore` se bloquea. *Mitigación*: ejecutar la Fase 1 de `full-game-perf-explore` (harness/catálogo/tests, sin save) y, si el `.psu` aún no está presente, pausar para solicitarlo o avanzar temporalmente `combat-gpu-stutters-and-cache` sobre `state-play`/`state-ch6-card`/`state-ch7-card` y re-validar tras importar el save.
- **Deriva en `patches/ps2-native-recomp-sword.patch` entre fases**: cuatro changes tocan el runtime o su parche. *Mitigación*: exigir `git apply --check` limpio sobre el commit pineado `263508314076fda7837b51434222578331047273` y commit limpio al cierre de cada fase antes de iniciar la siguiente.
- **Regresiones cruzadas entre AOT, GPU y UI**: cambios en `gpu.cpp` o `prepare-game.{sh,ps1}` pueden romper tests previos. *Mitigación*: ejecutar la batería de tests Python/C++ y `node scripts/check-docs.mjs` como gate de salida de cada fase.
- **Sesiones largas de `/cleto-apply`**: ejecutar 5 changes seguidos excede una sola ventana de contexto. *Mitigación*: el avance queda persistido en los checkboxes de `tasks.md` de este orquestador y de cada change hijo, permitiendo pausar y retomar limpiamente por fase.

## Decisiones

### active-changes-execution-order

- **memory_key**: `active-changes-execution-order`
- **Elección**: ejecutar en el orden `hd-titlecards (archivar)` → `aot-recomp-coverage` → `runtime-upgrade-and-vu1-aot` → `full-game-perf-explore` → `combat-gpu-stutters-and-cache` → `ingame-pc-menu-explore`, dejando `native-recomp-port` como auditoría de cierre.
- **Descartado**: iniciar por `runtime-upgrade-and-vu1-aot` (doble bump de `overlays/.registered`), iniciar por `combat-gpu-stutters-and-cache` (optimizar sin mapa completo del juego) o mezclar `ingame-pc-menu-explore` en paralelo con cambios en `gpu.cpp` y `launcher/src/`.
- **Justificación**: minimiza conflictos en `patches/ps2-native-recomp-sword.patch`, `prepare-game.{sh,ps1}`, `gpu.cpp` y `launcher/src/`, y asegura que las mediciones de rendimiento se tomen sobre un runtime 100 % AOT (EE + VU1) sin ruido de compilaciones en vivo.
- **Refs**: `aspec/changes/aot-recomp-coverage/proposal.md`, `aspec/changes/runtime-upgrade-and-vu1-aot/proposal.md`, `aspec/changes/full-game-perf-explore/proposal.md`, `aspec/changes/combat-gpu-stutters-and-cache/proposal.md`, `aspec/changes/ingame-pc-menu-explore/proposal.md`.
- **Estado**: aceptada (2026-12-31).

### docs-analysis-sequential-numbering

- **memory_key**: `docs-analysis-sequential-numbering`
- **Elección**: asignar numeración correlativa sin colisiones en `docs/analysis/`: `15-aot-recomp-coverage.md`, `16-runtime-upgrade-vu1-aot.md`, `17-full-game-perf-explore.md`, `18-combat-gpu-stutters.md`, `19-ingame-pc-menu-explore.md`.
- **Descartado**: mantener `16-aot-recomp-coverage.md` y `16-combat-gpu-stutters.md` compartiendo prefijo `16-`.
- **Justificación**: preserva el orden cronológico y unívoco de la serie de evidencias `docs/analysis/00..19` y evita referencias ambiguas al archivar los changes.
- **Refs**: `docs/analysis/14-titlecards-generator-and-perf.md`, `aspec/changes/aot-recomp-coverage/tasks.md`, `aspec/changes/combat-gpu-stutters-and-cache/tasks.md`.
- **Estado**: aceptada (2026-12-31).
