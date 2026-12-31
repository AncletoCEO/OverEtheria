# Proposal: Cobertura AOT completa del código recompilado (`main`, overlays `MWo3`, protección `ee-live` y gate estricto)

## Problem

La auditoría medida directamente sobre `SLES_537.68`, `OL.BIN`, `eerecomp`, `vurecomp`, `prepare-game.{sh,ps1}` y `runtime/src/ee_live.cpp` reveló cinco brechas concretas que impiden alcanzar cobertura AOT ~100 % del código recompilado y que además introducen fallos silenciosos en instalaciones reales:

1. **Evicción silenciosa de overlays `MWo3` AOT en `ee_live.cpp::trim_overlays()`**:
   - `scripts/windows.py` fue parcheado (`9e99179`) para no expulsar archivos `.bin` con cabecera `MWo3`, pero `runtime/src/ee_live.cpp` (`trim_overlays()`, líneas 255–282) mantiene el límite duro `kOverlaysPerBase = 8, kOverlaysTotal = 32` **sin excepción para `MWo3`**.
   - Como el juego registra **22 overlays `MWo3` compartiendo base `0x154000`** (34 archivos en `overlays/`), en cuanto `[ee-live]` capture y guarde cualquier ventana nueva durante una partida, `trim_overlays()` borrará silenciosamente más de la mitad de los overlays `MWo3` AOT del disco.
2. **Símbolos PAL aplicados a la versión japonesa (`--game-id oz`)**:
   - `scripts/prepare-game.sh` y `scripts/prepare-game.ps1` pasan `--symbols-dir decomp/symbols` de forma incondicional a `register-overlay.py --all`, incluso cuando el usuario prepara `Oz` (`SLPM_660.33`).
   - Los CSV de `decomp/symbols/*.csv` contienen direcciones de la versión **PAL (`SLES_537.68`)**, por lo que sembrarlos sobre el `OL.BIN` japonés inyecta offsets erróneos en los 20 overlays de misión JP y deja sin cubrir funciones sin marco de pila (*frameless*).
3. **`3.670` palabras no-cero (`14.680 B`, `31` prólogos) sin cubrir en los 20 overlays de misión**:
   - Con `--symbols-dir`, `eerecomp` traduce `582.666` instrucciones (`2.276 KiB`) frente a `587.557` (`2.295 KiB`, 100 % del `.text`) con *full-word seeding*: una brecha de `4.891` palabras (`670` ceros de alineación y **`3.670` palabras no-cero** fuera de `decomp/symbols/*.csv`), concentrada en `mission20.bin` (`1.436` palabras / `5.744 B`, `14` prólogos, `9` `jr ra`), `mission21.bin` (`869` palabras / `3.476 B`), `mission25.bin` (`536` palabras / `2.144 B`) y `mission09.bin` (`156` palabras / `624 B`).
4. **Cobertura incompleta de `main` (`SLES_537.68`) y contaminación del bloque `rodata`**:
   - En un build limpio, `prepare-game` no siembra `decomp/symbols/main.csv` (`8.815` funciones): `eerecomp` sólo descubre `891.469` instrucciones (`5.651` funciones) frente a `894.826` instrucciones (`+3.357` reales / `+13,1 KiB`, `8.815` funciones) al sembrar `main.csv` dentro de `[0x4C0000, 0x8752D8)`. En el build local actual hay **40 funciones** de `main.csv` fuera de la tabla de entradas (34 sin siquiera etiqueta `L_` en el C++ generado).
   - Además, persisten huecos de código real que ni Ghidra ni `eerecomp` alcanzan —el mayor medido es `0x006C1D5C..0x006C2528` (`1.996 B`, `455` palabras no-cero, `1` prólogo, `3` `jr ra`, `entries=0, labels=0`).
   - En paralelo, la isla de constructores estáticos MWCC post-rodata (`0x009F1880..0x009F2080`) hace que `eerecomp` (`analysis.cpp`) extienda `text_end` por encima de los `1,56 MiB` de rodata (`0x8752D8..0x9F1880`), traduciendo datos como código y generando **`3.326` entradas falsas y `587` `stop("unsupported delay slot")` falsos** en `unit_00E3..unit_014C`.
5. **Ausencia de auditoría automatizada de cobertura AOT y de telemetría de `vu::interpret`**:
   - Aunque los 366 programas VU1 compilados tienen `0` instrucciones no soportadas, contienen `366` salidas `dispatch_jpc` y `1.029` salidas `fallout_next` hacia `vu::interpret(1, ...)`; hoy no sabemos cuántas se ejecutan realmente en combate.
   - No existe un comando único reproducible que audite la cobertura recompilada (`main` + 24 `MWo3` + ausencia de falsos `stop()` en rodata + ejecución estricta `PS2_EE_LIVE=0` y `PS2_VU_LIVE=0`).

## Proposed change

1. **Proteger overlays `MWo3` en `runtime/src/ee_live.cpp` (`trim_overlays`)**:
   - Eximir los archivos `.bin` que comienzan con `MWo3` del recorte `kOverlaysPerBase`/`kOverlaysTotal`/`kOverlayBytes` (paridad exacta con `scripts/windows.py`), versionado en `patches/ps2-native-recomp-sword.patch` y cubierto por test C++ del runtime.
2. **Sembrado completo y portable de los 24 overlays `MWo3` (`scripts/register-overlay.py` + `prepare-game.{sh,ps1}`)**:
   - Añadir descubrimiento automático de huecos de código (prólogos `addiu/daddiu sp,-N` y *return-starts* no-cero tras `jr ra` + delay slot) sobre las regiones de `.text` no cubiertas por `decomp/symbols/*.csv`, cerrando las `3.670` palabras no-cero faltantes sin inflar los `switch` al tamaño de *full-words*.
   - Corregir `prepare-game.sh` y `prepare-game.ps1` para pasar `--symbols-dir decomp/symbols` **únicamente** cuando el ELF/disco es PAL o UNDUB (`SLES_537.68`), y usar el modo agnóstico de símbolos (prólogos + *return-starts* sobre el `OL.BIN` del disco) para JP (`SLPM_660.33` / `oz`).
3. **Sembrado completo de `main` + aislamiento del bloque `rodata` en `eerecomp`**:
   - Crear `scripts/seed-main-entries.py` (invocado en `prepare-game.{sh,ps1}` para `SLES_537.68`) que siembra en `entries.txt` las funciones verificadas de `decomp/symbols/main.csv`, los inicios de código descubiertos en los 129 huecos (`50,8 KB`, incluido `0x006C1D5C..0x006C2528`) y la isla post-rodata (`0x009F1880..0x009F2080`).
   - Añadir en `recomp/main.cpp` + `recomp/analysis.cpp` (vía parche del runtime) soporte para acotar el barrido heurístico `whole_image` al rango de texto principal (`--text-end <hex>` o detección automática de bloques de rodata) para que las semillas explícitas de `0x009F1880..0x009F2080` se traduzcan limpiamente sin escanear `0x8752D8..0x9F1880` ni generar las `3.326` entradas falsas / `587` `stop()` falsos.
4. **Telemetría de `vu::interpret` y script de auditoría reproducible (`scripts/audit-recomp-coverage.py`)**:
   - Instrumentar un contador atómico ligero en el runtime para reportar al cierre cuántas llamadas a `vu::interpret(1, ...)` se ejecutaron en la sesión (coste cero en el camino rápido compilado).
   - Implementar `scripts/audit-recomp-coverage.py` para medir de forma reproducible (en seco sobre `eerecomp` y sobre una corrida `PS2_EE_LIVE=0` + `PS2_VU_LIVE=0`): cobertura de `main` frente a `main.csv` y prólogos, cobertura de los 24 `MWo3`, `0` `stop()` en rodata, `0` `missing code` y conteo de `vu::interpret`.

## Out of scope

- Extracción AOT de microprogramas VU1 desde `SLES_537.68` (`scripts/register-vu1.py`), versionado de `overlays/.registered` y aviso «Update runtime» en el launcher (cubiertos en `aspec/changes/runtime-upgrade-and-vu1-aot/`).
- Optimización de pases GPU/combate y `g_cache_ring` (cubiertos en `aspec/changes/combat-gpu-stutters-and-cache/`).
- Campaña completa de rendimiento sobre las 30 escenas del save al 100 % (cubierta en `aspec/changes/full-game-perf-explore/`, que consumirá el gate estricto de este change).
- Recompilación estática de módulos IOP (`.IRX`): los 12 `.IRX` continúan ejecutándose en el intérprete R3000A + HLE de `ps2-native-recomp`.
- Versionar binarios del juego, `.bin` extraídos, C++ generado ni saves en git.

## Risks & open questions

1. **Impacto en tamaño de binario y tiempo de compilación al sembrar `main.csv` + huecos de overlays**: medir antes y después el número de unidades `.cpp`, tiempo de `eerecomp`/`ninja` y tamaño de `ps2run(.exe)`. Al eliminar las `3.326` entradas falsas de `unit_00E3..unit_014C` (rodata), el efecto neto en tiempo de build y tamaño debería ser neutral o incluso más pequeño.
2. **Falsos positivos en *return-starts* dentro de los 20 overlays de misión**: validar en los 24 `MWo3` de `OL.BIN` que las entradas descubiertas tras `jr ra` pasan el filtro `tentative()` de `eerecomp` y no introducen `stop()` falsos ni entradas sobre tablas inline de salto.
3. **Versión japonesa (`SLPM_660.33`)**: verificar que el modo agnóstico (sin `--symbols-dir` PAL) no pierde ninguna entrada en arranque/menú/prólogo/gameplay de `Oz` con `PS2_EE_LIVE=0`, y documentar si `SLPM_660.33` tiene un bloque `rodata` equivalente antes de activar `--text-end` sólo cuando corresponda.
4. **Coordinación de parche `patches/ps2-native-recomp-sword.patch`**: los cambios en `ee_live.cpp`, `recomp/analysis.cpp`, `recomp/main.cpp` y el contador de `vu::interpret` deben regenerar limpiamente `patches/ps2-native-recomp-sword.patch` sobre el commit pineado `263508314076fda7837b51434222578331047273`.
