# 15 — Cobertura AOT completa del código recompilado (`main`, 24 overlays `MWo3`, protección `ee-live` y gate estricto)

> Fecha: 2026-12-31 · Entorno: Linux (EndeavourOS x86_64, 12 hilos, Clang, `ps2-native-recomp` en `263508314076fda7837b51434222578331047273`).

## Resumen

Este análisis registra las mediciones ANTES y DESPUÉS del change `aot-recomp-coverage`:

1. **Protección de overlays `MWo3` en `runtime/src/ee_live.cpp::trim_overlays()`** (`runtime/src/ee_live_trim.hpp` + `tests/ee_live_trim.cpp`): paridad exacta con `scripts/windows.py`, eximiendo los archivos con cabecera `MWo3` de los límites LRU (`kOverlaysPerBase = 8`, `kOverlaysTotal = 32`, `kOverlayBytes = 16 MiB`).
2. **Aislamiento de `rodata` en `eerecomp`** (`--heuristic-end <hex>` en `recomp/main.cpp` y `recomp/analysis.{hpp,cpp}`, propagado desde `PS2_TEXT_HEURISTIC_END=0x8752D8` en `scripts/port.sh`): elimina `3.304` entradas falsas y `587` llamadas `stop("unsupported delay slot")` falsas sobre `0x8752D8..0x9F1880` mientras traduce limpiamente los 14 constructores estáticos MWCC post-rodata (`0x009F1880..0x009F2080`, tabla `.ctors` en `0x009F2980`).
3. **Corrección de delay-slot shadowing en `recomp/analysis.cpp` (`Explorer::walk`)**: durante la validación estricta `PS2_EE_LIVE=0` en arranque (`0x004D6864`, `ra 0x0051F0A8`) se detectó que un stub `jr ra` muerto (`0x004D685C`) marcaba su delay slot (`0x004D6860`) como `code = 1`, haciendo que `walk(0x004D6860)` saltara el cuerpo de la función real `0x004D6860`. Ahora los delay slots se marcan con `code = 2` (siguen siendo `is_code()` para codegen, pero `walk()` los atraviesa si son llamados/sembrados) y los scripts de sembrado filtran stubs `jr ra` muertos que preceden inmediatamente a una función o prólogo.
4. **Sembrado completo de `main` y de los 24 overlays `MWo3` (PAL y JP)**:
   - `scripts/seed-main-entries.py`: siembra `decomp/symbols/main.csv` (`8.815` funciones), huecos reales de `[0x4C0000, 0x8752D8)` (incluido `0x006C1D60` dentro de `0x006C1D5C..0x006C2528`) y la tabla `.ctors` post-rodata (`0x009F2980..0x009F29B4`, 14 constructores).
   - `scripts/register-overlay.py`: descubre prólogos y *return-starts* no-cero tras `jr ra` en huecos fuera de `decomp/symbols/*.csv` (cubriendo `0x15B090` en `mission20.bin` con `0` `stop()` falsos), y añade `--discover-gaps` para JP (`SLPM_660.33` / `oz`) sin aplicar símbolos PAL.
   - `scripts/prepare-game.{sh,ps1}`: aplica `seed-main-entries.py`, `PS2_TEXT_HEURISTIC_END=0x8752D8` y `--symbols-dir decomp/symbols` exclusivamente cuando el disco/ELF es PAL/UNDUB (`SLES_537.68`), y usa `--discover-gaps` en JP (`SLPM_660.33`).
5. **Telemetría `[vu1] interpret calls` y auditor reproducible (`scripts/audit-recomp-coverage.py`)**: `runtime/src/system.cpp` imprime el conteo atómico de llamadas interpretadas en VU1 al cierre cuando es `> 0` o bajo `PS2_VU_TIME=1`/`PS2_AUDIT=1` (coste cero en el camino rápido compilado).

## Mediciones ANTES vs DESPUÉS (`SLES_537.68` + `OL.BIN`)

Comando de auditoría:

```bash
python3 scripts/audit-recomp-coverage.py --static --check
```

| Métrica | Antes (build previo) | Después (`aot-recomp-coverage`) | Gate |
|---|---:|---:|---|
| Cobertura `decomp/symbols/main.csv` | `8.781 / 8.815` (99,61 %) | **`8.815 / 8.815` (100,00 %)** | 100 % |
| Prólogos estrictos en `main` | `6.805 / 6.805` | **`6.805 / 6.805` (100,00 %)** | 100 % |
| Hueco `0x006C1D60` (`0x6C1D5C..0x6C2528`) | NO | **Sí** | Sí |
| Entradas post-rodata (`>= 0x9F1880`) | `22` (arrastrando rodata) | **`18`** (14 `.ctors` + sub-entradas) | `> 0` |
| Entradas falsas en `rodata` (`0x8752D8..0x9F1880`) | `3.304` (`5.258` labels) | **`0`** (`0` labels) | `0` |
| `stop()` falsos en `rodata` | `587` | **`0`** | `0` |
| `stop()` en `.text` de `main` | `2` (`Tlbwi`) | **`8` (solo COP0 TLB: `Tlbwi`/`Tlbwr`/`Tlbr`/`Tlbp`)** | `0` no-TLB |
| Instrucciones traducidas en `main` (`eerecomp`) | `895.280` (`3.497 KiB`, `5.701` fns) | **`904.200` (`3.532 KiB`, `10.907` fns)** | — |
| Unidades `.cpp` de `main` | `313` | **`229`** (`-84` unidades) | — |
| Overlays `MWo3` registrados / generados | `2 / 2` | **`24 / 24`** | `24 / 24` |
| Slices `_static_init` registrados / generados | `1 / 1` | **`10 / 10`** | `>= 10` |
| Instrucciones traducidas en ventanas/overlays | `193.937` (`757 KiB`, `4` imágenes) | **`636.736` (`2.487 KiB`, `35` imágenes)** | — |
| Unidades `.cpp` totales (`generated/sword`) | `392` | **`410`** (`+18` neto incluyendo 24 `MWo3` + 10 init) | — |
| Tamaño de `ps2run` (Linux x86_64) | `78 MiB` | **`99 MiB`** | — |
| Tiempo de compilación `ps2run` (12 núcleos) | — | **`2 m 10 s`** completo (`40 s` incremental) | — |
| Programas VU1 AOT en `vu1_table.cpp` | `366` (`0` unsupported) | **`366`** (`0` unsupported) | `0` unsupported |
| Estado del gate `audit-recomp-coverage.py --check` | `FAIL` | **`PASS`** | `PASS` |

### Verificación de overlays de misión críticos (sin `stop()` falsos)

| Módulo | Palabras `.text` | Palabras no-cero | Unidades `.cpp` | Labels | `stop()` | `0x15B090` |
|---|---:|---:|---:|---:|---:|---|
| `mission09.bin` (`00154000_00A8D9B4`) | `35.632` | `31.887` | `9` | `5.832` | `0` | — |
| `mission20.bin` (`00154000_997D2164`) | `48.816` | `43.373` | `12` | `7.904` | `0` | **Sí** |
| `mission21.bin` (`00154000_2B5DF308`) | `29.968` | `27.033` | `8` | `5.308` | `0` | — |
| `mission25.bin` (`00154000_1BF411BE`) | `21.904` | `19.754` | `6` | `4.262` | `0` | — |

## Validación estricta en ejecución (`PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`)

Comandos reproducibles (con `PS2_AUDIT=1` para reportar `[vu1] interpret calls` incluso cuando es `0`):

```bash
PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_AUDIT=1 tools/ps2-native-recomp/build/native-sword/ps2run \
  tools/ps2-native-recomp/games/sword/disc/SLES_537.68 --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --frames 2400 --press 180:cross --press 360:cross --press 650:cross --press 900:cross \
  --press 1200:cross --press 1500:cross --press 1800:cross

PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_AUDIT=1 tools/ps2-native-recomp/build/native-sword/ps2run \
  tools/ps2-native-recomp/games/sword/disc/SLES_537.68 --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --load-state /ruta/local/state-ch6-card.state --frames 12250 \
  --press 12150:square --press 12170:square --press 12190:triangle

PS2_EE_LIVE=0 PS2_VU_LIVE=0 PS2_AUDIT=1 tools/ps2-native-recomp/build/native-sword/ps2run \
  tools/ps2-native-recomp/games/sword/disc/SLES_537.68 --disc "$HOME/.local/share/OverEtheria/game/disc" \
  --load-state /ruta/local/state-ch7-card.state --frames 12250 \
  --press 12150:square --press 12170:square --press 12190:triangle
```

| Escena | Frames | `missing code` | `[ee-live]` | `[vu-live]` | `[vu1] interpret calls` | Resultado |
|---|---:|---:|---:|---:|---:|---|
| Arranque → Menú → Cutscene → Prólogo | `0..2400` | `0` | `0` | `0` | **`0`** | `PASS` (`frame limit reached`) |
| Capítulo 6 (tarjeta + combate 3D) | `12050..12250` | `0` | `0` | `0` | **`0`** | `PASS` (`frame limit reached`) |
| Capítulo 7 (tarjeta + combate 3D) | `12050..12250` | `0` | `0` | `0` | **`0`** | `PASS` (`frame limit reached`) |

## Pruebas automatizadas verificadas

- Runtime C++ (`tools/ps2-native-recomp/build/runtime`): **10/10** en verde (`ps2thbasetest`, `ps2savetest`, `ps2sifcmdtest`, `ps2vuregtest`, `ps2discinputtest`, `ps2iopboundstest`, `ps2spu2test`, `ps2disctest`, `ps2hdtextest`, **`ps2eetrimtest`**).
- Regresión `eerecomp`: `tests/analysis_heuristic_end.py` y `tests/analysis_tailcall.py` en verde.
- Suite Python (`python3 -m unittest discover -s tests/python -v`): **58/58** en verde (incluidos `test_seed_main_entries.py` y las nuevas pruebas de `register-overlay.py` y guardia PAL/JP en `prepare-game.{sh,ps1}`).
- Parche runtime (`patches/ps2-native-recomp-sword.patch`): `git apply --check` limpio sobre `263508314076fda7837b51434222578331047273`.
