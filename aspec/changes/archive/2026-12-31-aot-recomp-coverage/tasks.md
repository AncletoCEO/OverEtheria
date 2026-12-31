# Tasks: aot-recomp-coverage

## Phase 1 — Protección de overlays `MWo3` y cota de `rodata` en el runtime/recompilador

- [x] 1.1 Eximir archivos con cabecera `MWo3` en `runtime/src/ee_live.cpp::trim_overlays()` (paridad con `scripts/windows.py`) y añadir test C++ que verifique que 24 overlays `MWo3` en `0x154000` nunca son expulsados al guardar ventanas dinámicas.
- [x] 1.2 Añadir flag opcional `--heuristic-end <hex>` en `recomp/main.cpp` y `recomp/analysis.{hpp,cpp}` para limitar el barrido heurístico (`whole_image`, `frame_starts`, `return_starts`) sin impedir que semillas explícitas fuera del rango (como `0x009F1880..0x009F2080`) se traduzcan, y conectarlo vía `PS2_TEXT_HEURISTIC_END` en `scripts/port.sh`.
- [x] 1.3 Añadir contador atómico ligero de llamadas en `ps2::vu::interpret()` para reportar `[vu1] interpret calls` al cierre cuando haya actividad (o bajo `PS2_VU_TIME=1`).
- [x] 1.4 Regenerar `patches/ps2-native-recomp-sword.patch` sobre el commit pineado `263508314076fda7837b51434222578331047273` y verificar que aplica limpio (`git apply --check`) y que pasan los tests C++ del runtime.

## Phase 2 — Sembrado completo de `main` y de los 24 overlays `MWo3` (PAL y JP)

- [x] 2.1 Extender `scripts/register-overlay.py` para descubrir y sembrar prólogos (`addiu/daddiu sp,-N`) y *return-starts* no-cero tras `jr ra` en los huecos de `.text` fuera de `decomp/symbols/*.csv` (y como modo compacto sin CSV para JP `oz`), cerrando las `3.670` palabras no-cero faltantes en los 20 overlays de misión sin inflar los `switch`.
- [x] 2.2 Implementar `scripts/seed-main-entries.py` para sembrar en `entries.txt` las `8.815` funciones de `decomp/symbols/main.csv`, los inicios de código en los huecos reales de `[0x4C0000, 0x8752D8)` (incluyendo `0x006C1D5C..0x006C2528`) y la isla post-rodata (`0x009F1880..0x009F2080`), de forma idempotente y sin duplicados.
- [x] 2.3 Actualizar `scripts/prepare-game.sh` y `scripts/prepare-game.ps1` para: (a) invocar `seed-main-entries.py` y exportar `PS2_TEXT_HEURISTIC_END=0x8752D8` cuando el ejecutable es `SLES_537.68`, y (b) pasar `--symbols-dir decomp/symbols` únicamente para `SLES_537.68`, usando descubrimiento agnóstico de símbolos para `SLPM_660.33` (`oz`).
- [x] 2.4 Añadir pruebas unitarias Python (`tests/python/test_seed_main_entries.py` y extensión de `tests/python/test_pipeline_scripts.py`) cubriendo `main` sintético, huecos `MWo3` sintéticos y guardia PAL vs JP.

## Phase 3 — Script de auditoría reproducible y verificación AOT estricta

- [x] 3.1 Implementar `scripts/audit-recomp-coverage.py` (`--static` y `--check`) que audite cobertura de `main` contra `main.csv` y prólogos, ausencia de `stop()`/entradas falsas en `rodata`, cobertura de los 24 `MWo3` + 10 `_static_init` y conteo de programas VU1 AOT.
- [x] 3.2 Reconstruir localmente `sword` (Linux) con el pipeline actualizado y ejecutar `audit-recomp-coverage.py --static --check`, midiendo el delta de cobertura, número de unidades `.cpp`, tiempo de compilación y tamaño de `ps2run`.
- [x] 3.3 Ejecutar las escenas validadas (menú, cutscene, Prólogo, Capítulos disponibles y *Aventura de Dorothy*) con **`PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`**, verificando `missing code = 0`, `[ee-live] = 0` y registrando el conteo real de `[vu1] interpret calls`.

## Phase 4 — Documentación y cierre

- [x] 4.1 Documentar todas las mediciones antes/después y sus comandos de reproducción en `docs/analysis/15-aot-recomp-coverage.md`.
- [x] 4.2 Actualizar `docs/STATUS.md`, `docs/es/STATUS.md` (y `scripts/generate-status.py --check` si aplica), correr `node scripts/check-docs.mjs` y toda la batería de tests Python/C++, y verificar `git status --short` limpio antes de commitear y archivar.
