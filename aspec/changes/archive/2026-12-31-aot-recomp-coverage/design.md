# Design: Cobertura AOT completa del código recompilado (`main`, overlays `MWo3`, protección `ee-live` y gate estricto)

## Context & measured baseline

Mediciones reproducidas sobre `SLES_537.68`, `OL.BIN` y `eerecomp` (commit runtime pineado `263508314076fda7837b51434222578331047273`):

- **`main` (`SLES_537.68`, sección única `RWX` `0x4C0000..0xA27C80`)**:
  - `.text` real `[0x4C0000, 0x8752D8)`: `971.958` palabras (`85.923` ceros, `886.035` no-cero = `3.461,1 KiB`).
  - `eerecomp` sin semillas: `891.469` instrucciones (`3.482,3 KiB`), `5.651` funciones, `77.469` entradas.
  - `eerecomp` con `decomp/symbols/main.csv` (`< 0x8752D8`, `8.810` semillas): `894.826` instrucciones (`3.495,4 KiB`, **`+3.357` insns reales**), **`8.815` funciones**, `77.858` entradas.
  - Con los 24 overlays `MWo3` presentes: `+128` entradas `called_out` descubiertas hacia `main`.
  - Hueco real no cubierto ni por Ghidra ni por `eerecomp`: `0x006C1D5C..0x006C2528` (`1.996 B`, `455` palabras no-cero, `1` prólogo, `3` `jr ra`, `entries=0, labels=0`), parte de los `129` huecos (`50,8 KB`) auditados en `decomp/analysis/main-coverage.md`.
  - Isla post-rodata (`0x009F1880..0x009F2080`): `5` funciones en `main.csv` (`12` `jr ra`, `5` prólogos). Al incluirlas sin cota de `whole_image`, `eerecomp` extiende `text_end` sobre `0x8752D8..0x9F1880` (`1,56 MiB` de rodata), produciendo **`3.326` entradas falsas y `587` `stop("unsupported delay slot")` falsos** en `unit_00E3..unit_014C` (frente a sólo `2` `stop(Tlbwi)` reales en `< 0x8752D8`).
- **24 overlays `MWo3` de `OL.BIN`**:
  - Total `.text`: `587.456` palabras (`2.294,75 KiB`) + `10` rutinas `_static_init` (todas ≤ `52 B`, dentro del slice `0x400`).
  - `--symbols-dir` actual: `582.666` instrucciones (`2.276 KiB`) vs `587.557` (`2.295 KiB`) en *full-words*.
  - Fuera de `decomp/symbols/*.csv` en los 20 overlays de misión hay `670` palabras cero y **`3.670` palabras no-cero (`14.680 B`, `31` prólogos)**.
- **VU1 (`vurecomp`)**:
  - `366` programas compilados actualmente tienen `0` instrucciones no soportadas, `366` `dispatch_jpc` y `1.029` salidas `fallout_next` a `vu::interpret(1, ...)`.

## Architecture

### 1. Protección de overlays `MWo3` en `runtime/src/ee_live.cpp`

En `trim_overlays()` (`runtime/src/ee_live.cpp:255-282`), antes de evaluar `fits` (`per_base < kOverlaysPerBase && kept < kOverlaysTotal && bytes + o.size <= kOverlayBytes`), inspeccionar los primeros 4 bytes del archivo (`o.file`):
- Si el archivo empieza por `"MWo3"`, se preserva **siempre** sin consumir cuota de `per_base`, `kept` ni `bytes` (paridad exacta con `scripts/windows.py:109-116`).
- Añadir un helper testeable (p. ej. en cabecera ligera o test dedicado en `tests/`) que pruebe un directorio con 24 archivos `MWo3` en `0x154000` + 10 ventanas dinámicas y confirme que `trim_overlays()` sólo recorta ventanas dinámicas y jamás elimina ningún `MWo3`.

### 2. Sembrado completo y agnóstico por región en `scripts/register-overlay.py`

Extender `register_one()` en `scripts/register-overlay.py` para cerrar las `3.670` palabras no-cero faltantes sin recurrir a *full-words* en los 24 overlays:

1. **Modo `--symbols-dir` enriquecido (PAL/UNDUB `SLES_537.68`)**:
   - Siembra las direcciones verificadas de `decomp/symbols/<stem>.csv` dentro de `[0x40, 0x40 + text)`.
   - Escanea los huecos del rango `.text` **no cubiertos** por los intervalos `[address, address + size)` del CSV buscando:
     - prólogos de pila (`addiu/daddiu sp, sp, -N`: `(w & 0xFFFF8000) in (0x27BD8000, 0x67BD8000)`), y
     - *return-starts*: la primera palabra no-cero tras `jr ra` (`0x03E00008`) + delay slot (+ padding en cero ≤ 36 B), que captura funciones cortas sin stack frame (*frameless*, como `0x15B090` en `mission20`).
   - Deja intacto el flag `--full-words-for` para `menu.bin,prg_player_0.bin,mission01.bin,mission12.bin` (o permite reducirlo tras medir con `eerecomp` que el modo enriquecido iguala la cobertura real de código).
2. **Modo sin símbolos (JP `SLPM_660.33` / `--game-id oz`)**:
   - Añadir opción `--discover-gaps` (o activar automáticamente prólogos + *return-starts* cuando no se pasa `--symbols-dir` y se pide sembrado compacto en lugar de full-words) para no sembrar 587k entradas ni offsets PAL erróneos en JP.
   - En `scripts/prepare-game.sh` y `scripts/prepare-game.ps1`: pasar `--symbols-dir "$repo/decomp/symbols"` **sólo** cuando el ejecutable del ISO sea `SLES_537.68` (o `game_id == "sword"` con ELF PAL/UNDUB), nunca cuando sea `SLPM_660.33` (`oz`).

### 3. Sembrado de `main` y cota de `rodata` en `eerecomp`

#### 3.1 `scripts/seed-main-entries.py`
Script puro Python (invocado por `prepare-game.{sh,ps1}` antes del build final cuando el ELF es `SLES_537.68`):
- Lee `decomp/symbols/main.csv` (`8.815` funciones) y extrae todas las direcciones alineadas a 4 bytes dentro de `main`.
- Ejecuta un escaneo ligero de los huecos de `[0x4C0000, 0x8752D8)` fuera de los intervalos de `main.csv` para sembrar inicios de función adicionales (prólogos y *return-starts* no-cero tras `jr ra`, cubriendo `0x006C1D5C..0x006C2528` y los demás huecos reales de los `50,8 KB`).
- Incluye la isla post-rodata (`0x009F1880..0x009F2080`, detectada por *return-starts* / `main.csv` en `[0x9F1800, 0x9F2400)`).
- Fusiona sin duplicados en `games/<id>/entries.txt`, preservando las entradas existentes (incluidas las de overlays).

#### 3.2 Aislamiento de `rodata` en `recomp/analysis.cpp` y `recomp/main.cpp`
Problema actual en `recomp/analysis.cpp:252-270`:
- `text_end` se calcula como el máximo PC alcanzado por `strong()` —si existe una semilla en `0x009F2080`, `text_end` sube a `0x009F2084` y el bucle `search.whole_image` prueba **cada palabra del segmento como candidato en `[0x4C0000, 0x009F2084)`**, invadiendo el `rodata` (`0x8752D8..0x9F1880`) y generando `3.326` falsas entradas y `587` `stop()` falsos.
Solución mínima y general en `eerecomp`:
- Añadir flag opcional `--heuristic-end <hex>` (o `--text-range <begin>:<end>`) en `recomp/main.cpp` propagado a `Search` en `recomp/analysis.hpp/.cpp`:
  - Las semillas fuertes (`extra_entries`, `entry`, `symbols`, `called_out`) siguen traduciéndose en cualquier dirección ejecutable del segmento (por lo que `0x009F1880..0x009F2080` se traduce al 100 % con sus llamadas y ramas).
  - El barrido heurístico (`whole_image`, `frame_starts`, `return_starts` y candidatos débiles) se limita a `[text_begin, heuristic_end)` cuando se especifica.
- En `tools/ps2-native-recomp/scripts/port.sh` (vía parche): para `SLES_537.68`, pasar `--heuristic-end 0x8752D8` (o leerlo de `PS2_TEXT_HEURISTIC_END` exportado por `prepare-game.{sh,ps1}`), evitando hardcodear lógica de un solo juego dentro de `eerecomp`.

### 4. Telemetría de `vu::interpret` y auditoría reproducible

#### 4.1 Contador ligero de `vu::interpret`
- En el intérprete VU (`runtime/src/vu/` donde se implementa `ps2::vu::interpret(int unit, std::uint32_t pc)`):
  - Incrementar un contador `std::atomic<std::uint64_t>` y registrar el último PC interpretado (opcionalmente top PCs si `PS2_VU_TIME=1`).
  - Al finalizar el proceso (junto a las estadísticas de VU1 ya impresas en `stderr`), emitir una única línea `[vu1] interpret calls: <N>` cuando `N > 0` (o siempre bajo `PS2_VU_TIME=1` / `PS2_AUDIT=1`).
  - Coste en el camino compilado: **cero**.

#### 4.2 `scripts/audit-recomp-coverage.py`
Herramienta reproducible de auditoría (sin modificar el repo ni dejar artefactos rastreados):
- Modo `--static`: ejecuta `eerecomp` en seco (sin `--out`) sobre el ELF + `entries.txt` + `overlays/`, y audita los `.cpp` generados en `generated/<id>/` reportando en JSON/Markdown:
  - Total de instrucciones/entradas/funciones en `main` (`< 0x8752D8` vs `>= 0x8752D8`),
  - Cobertura contra `decomp/symbols/main.csv` (objetivo: `8.815/8.815` = `100 %`) y prólogos estrictos (`100 %`),
  - Conteo de `stop()` en `.text` real (objetivo: `≤ 2`, sólo los dos `Tlbwi`) y en `rodata` (objetivo: **`0`**),
  - Cobertura por cada uno de los 24 overlays `MWo3` frente a sus palabras no-cero de `.text` y verificación de los `10` `_static_init`,
  - Cantidad de programas VU1 compilados AOT en `vu1_table.cpp` y cantidad de `unsupported_insn` en `vu1_*.cpp`.
- Modo `--check`: devuelve código distinto de 0 si alguna compuerta regresa (p. ej. falta algún `MWo3`, aparecen `stop()` en rodata, o baja la cobertura de `main.csv`).

## Validation plan

1. **Tests unitarios (CI sin ISO)**:
   - `tests/python/test_seed_main_entries.py`: pruebas con ELF sintético + CSV sintético verificando fusión idempotente sin duplicados, detección de huecos `jr ra` + prólogos e isla post-rodata.
   - `tests/python/test_register_overlay.py` (o extensión de `test_pipeline_scripts.py`): pruebas del sembrado enriquecido de huecos en `MWo3` sintético, guardia `SLES_537.68` vs `SLPM_660.33` (`oz`) en `prepare-game.{sh,ps1}`.
   - Test C++ del runtime (`tests/`): verifica que `trim_overlays()` preserva 24 archivos `MWo3` y sólo expulsa ventanas dinámicas.
   - Test de `eerecomp` con `--heuristic-end`: verifica que semillas explícitas fuera del rango heurístico se traducen mientras que datos intermedios no generan falsas entradas ni `stop()`.
2. **Medición real en local (Linux, `SLES_537.68` + `OL.BIN`)**:
   - Correr `python3 scripts/audit-recomp-coverage.py --static --check` antes y después y registrar la tabla comparativa en `docs/analysis/15-aot-recomp-coverage.md`.
   - Confirmar:
     - `main.csv` cubierto al **100 % (`8.815/8.815`)** y `0x006C1D5C..0x006C2528` traducido,
     - `stop()` en `rodata` reducido de **`587` → `0`** y entradas falsas en `rodata` de **`3.326` → `0`**,
     - 24/24 overlays `MWo3` + 10 `_static_init` con ~100 % de palabras de código no-cero cubiertas,
     - `ps2run` ejecutado con **`PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`** (combinado con los programas VU1 AOT disponibles) sobre menú, cutscene, Prólogo, Capítulos validados y *Aventura de Dorothy* sin `missing code`, sin `[ee-live]` y midiendo `[vu1] interpret calls`.
3. **Higiene git**:
   - `git status --short` confirma 0 binarios del juego, `.bin`, `.state`, `.ps2` ni `generated/` rastreados.
   - `node scripts/check-docs.mjs` y suite completa de pruebas en verde.
