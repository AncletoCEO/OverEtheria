# Delta Spec: native-runtime

## MODIFIED Requirements

### Requirement: Soporte de overlays `MWo`

El sistema SHALL registrar los módulos `MWo` de `OL.BIN` en su dirección de carga y
servir su código traducido cuando el juego salta a él, incluidos sus inicializadores
estáticos y las funciones cortas (*frameless*) o no listadas en los CSV de símbolos
dentro del rango `.text` del overlay. Tanto las herramientas offline (`windows.py`)
como el runtime en vivo (`ee_live.cpp::trim_overlays`) SHALL preservar los archivos
`.bin` con cabecera `MWo3` sin expulsarlos por límites de ventanas dinámicas.

#### Scenario: Preservación de overlays `MWo3` en `ee_live.cpp::trim_overlays()`

- **WHEN** `games/<id>/overlays/` contiene los 24 overlays `MWo3` (incluidos los 22 que
  comparten base `0x154000`) y `[ee-live]` guarda una ventana dinámica nueva
- **THEN** `trim_overlays()` sólo recorta ventanas dinámicas no-`MWo3` y ninguno de los
  24 overlays `MWo3` registrados AOT es eliminado

#### Scenario: Cobertura de huecos en overlays de misión sin inflar con full-words

- **WHEN** `register-overlay.py --all --symbols-dir decomp/symbols` registra los 24
  overlays `MWo3` de `OL.BIN`
- **THEN** además de las entradas de `decomp/symbols/*.csv`, siembra prólogos y
  *return-starts* no-cero tras `jr ra` en los huecos no cubiertos de `.text`, cerrando
  las palabras de código reales faltantes (incluidas funciones *frameless* como `0x15B090`
  en `mission20.bin`) sin exigir sembrado palabra-a-palabra en los 24 módulos

#### Scenario: Registro agnóstico de símbolos para la versión japonesa (`SLPM_660.33`)

- **WHEN** `prepare-game.{sh,ps1}` prepara un ISO japonés (`SLPM_660.33` / `--game-id oz`)
- **THEN** no aplica `decomp/symbols/*.csv` (direcciones PAL) sobre el `OL.BIN` japonés y
  siembra los overlays JP mediante descubrimiento directo sobre el binario extraído

## ADDED Requirements

### Requirement: Cobertura AOT completa de `main` sin contaminación de `rodata`

El pipeline de preparación y `eerecomp` SHALL cubrir las funciones verificadas de
`decomp/symbols/main.csv`, los huecos de código reales dentro del `.text` principal de
`SLES_537.68` y las rutinas de inicialización post-rodata (`0x009F1880..0x009F2080`),
sin ejecutar barrido heurístico sobre el bloque de datos `rodata` (`0x8752D8..0x9F1880`).

#### Scenario: Sembrado de `main` con cota heurística sobre `rodata`

- **WHEN** `eerecomp` traduce `SLES_537.68` con las entradas sembradas por
  `seed-main-entries.py` y `--heuristic-end 0x8752D8`
- **THEN** las `8.815` funciones de `decomp/symbols/main.csv`, el hueco
  `0x006C1D5C..0x006C2528` y las rutinas en `0x009F1880..0x009F2080` quedan traducidas y
  registradas como entradas, y el rango `0x8752D8..0x9F1880` produce `0` entradas falsas
  y `0` `stop()` falsos

### Requirement: Auditoría reproducible de cobertura recompilada y telemetría de `vu::interpret`

El proyecto SHALL proveer un auditor reproducible (`scripts/audit-recomp-coverage.py`)
que verifique la cobertura AOT estática (`main`, 24 overlays `MWo3`, ausencia de `stop()`
en `rodata` y tabla VU1) y el runtime SHALL contabilizar las llamadas reales al
intérprete VU1 (`vu::interpret`) sin penalizar el camino compilado.

#### Scenario: Verificación AOT estricta sin compiladores en vivo

- **WHEN** se ejecuta `audit-recomp-coverage.py --static --check` sobre un build
  preparado y luego se corren las escenas validadas con `PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`
- **THEN** la auditoría estática pasa con 100 % de `main.csv` y 24/24 overlays `MWo3`,
  las escenas terminan con `missing code = 0` y el log informa el conteo exacto de
  `[vu1] interpret calls`
