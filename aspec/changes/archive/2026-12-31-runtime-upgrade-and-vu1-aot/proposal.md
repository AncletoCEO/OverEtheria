# Proposal: Actualización confiable del runtime/overlays y precompilación AOT de microprogramas VU1 desde `SLES_537.68`

## Problem

El análisis de feedback real en Windows (`ohmydays`, `v0.1.10`: *"dropping frames pretty drastically out of nowhere"*) y de logs de sesiones reales en una instalación nueva (`~/.local/share/OverEtheria/game.log` y `quick/logs/`) reveló tres causas directas de congelamientos y bajones bruscos que siguen afectando a usuarios nuevos y a usuarios que actualizan el launcher:

1. **Microprogramas VU1 sin precompilar AOT en instalaciones limpias**:
   - `port.sh` sólo captura **48 programas VU1** durante la exploración inicial de arranque, frente a los **366–455 programas VU1** que el juego ejecuta en gameplay real.
   - En la primera sesión real de combate (`game.log`), **`vu-live` disparó 38 compilaciones con `clang++` de `0,6–4,0 s` cada una** (p. ej. `24 new vector programs compiled in 4.0 s`) al aparecer enemigos, ataques o efectos nuevos. Mientras `clang++` compila en segundo plano (agravado en Windows por Defender escaneando cada `.obj`/`.dll`), los microprogramas corren en el intérprete CPU de VU1, causando caídas drásticas e intermitentes de FPS "de la nada".
   - **Medición directa sobre `SLES_537.68`**: **`83/83` (100 %)** de los bloques VU1 capturados en gameplay real viven **verbatim dentro de `SLES_537.68`** en el rango contiguo `0x37ECC0..0x49E0B0` (paquetes VIF `MPG` de RenderWare PS2).

2. **Bug en el marcador `overlays/.registered` al actualizar desde versiones previas a `v1.0.1`**:
   - Tanto `scripts/prepare-game.ps1` como `scripts/prepare-game.sh` omiten `register-overlay.py --all` si ya existe `overlays/.registered` con al menos 1 `.bin`.
   - En instalaciones creadas antes de `9e99179`, `overlays/` sólo tiene los 2–4 `.bin` del menú (`menu.bin`), dejando fuera los **24 overlays `MWo` de misión**. Al re-ejecutar `Prepare`, nunca se registran y el jugador sigue sufriendo congelamientos bloqueantes de `ee-live` de **2+ segundos** (`translating it now, the game waits`, medido en `f2366`, `00100000_9EBC0270`, con corte de audio).

3. **El launcher no detecta que `patches/ps2-native-recomp-sword.patch` cambió tras actualizarse**:
   - Tras usar el auto-updater o instalar un nuevo zip/AppImage, el launcher sigue mostrando **«Game ready / Juego listo»** y ejecutando el `ps2run(.exe)` viejo compilado con el parche anterior, sin aplicar ninguna mejora de rendimiento o bugfix hasta que el usuario re-ejecuta manualmente *Prepare* (y sin saber que hace falta hacerlo).

## Proposed change

1. **Extractor y registro AOT de microprogramas VU1 desde `SLES_537.68` (`scripts/register-vu1.py`)**:
   - Analizar la tabla/paquetes VIF `MPG` en `SLES_537.68` (`0x37ECC0..0x49E0B0`, más verificación equivalente en `SLPM_660.33` JP) para extraer las imágenes de memoria VU1 (`16 KiB` / rangos exactos) y generar los `.bin` que `port.sh` + `vurecomp` compilan AOT en `games/<id>/vu1/`.
   - Invocarlo desde `prepare-game.{ps1,sh}` con marcador versionado (`vu1/.registered`), eliminando las ráfagas de `vu-live` en instalaciones limpias.

2. **Marcador versionado de overlays y detección de parche desactualizado en el launcher**:
   - Versionar `overlays/.registered` (p. ej. `v2-all-mwo-24`) para que `prepare-game.{ps1,sh}` actualice automáticamente instalaciones viejas con <34 overlays a los 24/24 overlays `MWo` AOT.
   - Escribir el SHA-256 de `patches/ps2-native-recomp-sword.patch` en `<game>/build/native-<id>/.patch-hash` al terminar `prepare-game.{ps1,sh}`.
   - En el launcher (`launcher/src/`): comparar el SHA-256 del parche empaquetado contra `.patch-hash`; si difiere, mostrar un aviso claro en la pestaña Juego (EN/ES) con botón **Update runtime / Actualizar runtime** que re-aplica el parche, sincroniza overlays/VU1 si faltan y recompila `ps2run` incrementalmente sin volver a extraer los 4,5 GB del ISO.

## Out of scope

- Versionar binarios `.bin` extraídos de `SLES_537.68` o `OL.BIN` dentro del repositorio (todo se extrae en local desde el disco del usuario durante `prepare-game`).
- Optimización de pases GPU de combate 3D o caché `g_cache_ring` (cubiertos en `aspec/changes/combat-gpu-stutters-and-cache/`).

## Risks & open questions

1. **Disposición exacta de microprogramas VU1 en `SLES_537.68`**: los `83/83` bloques aparecen verbatim en `0x37ECC0..0x49E0B0`; hay que confirmar en Fase 1 cómo se delimitan los paquetes `MPG` y sus direcciones destino en VU1 (`0x0000..0x3FFF`) para no generar duplicados ni falsos positivos que disparen el tiempo de compilación de `vurecomp`.
2. **Impacto en tiempo de build de `prepare-game`**: medir cuántos programas VU1 únicos existen y cuánto agrega compilarlos AOT en Windows (`llvm-mingw`) y Linux (`clang++`).
3. **Versión japonesa (`SLPM_660.33`)**: verificar si los microprogramas VU1 en `Oz` siguen la misma estructura VIF `MPG` o si el extractor debe degradar limpiamente a modo best-effort sin fallar `prepare-game`.
