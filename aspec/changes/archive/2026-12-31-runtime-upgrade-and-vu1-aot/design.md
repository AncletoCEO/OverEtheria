# Design: Actualización confiable del runtime/overlays y VU1 AOT desde `SLES_537.68`

## 1. Extracción AOT de microprogramas VU1 (`scripts/register-vu1.py`)

### 1.1 Evidencia medida
- En `~/.local/share/OverEtheria/runtime/ps2-native-recomp/games/sword/vu1/` se observaron 83 archivos `.bin` de `16.384` bytes (`<hash16>_<pc_hex>.bin`).
- Búsqueda exacta de los primeros 64 bytes de cada `.bin` contra `SLES_537.68` (`6.457.864` B): **`83/83` (100 %) encontrados verbatim** en offsets `0x37ECC0..0x49E0B0`.

### 1.2 Formato de salida compatible con `ps2-native-recomp`
- Inspeccionar en `tools/ps2-native-recomp/runtime/src/vu_micro.cpp` y `recomp/vurecomp.cpp` exactamente cómo se calcula el `<hash16>`, el `<pc_hex>` y cómo se arma cada imagen de 16 KiB en `games/<id>/vu1/` (combinación de microprograma base + sub-bloques cargados por `MPG`, o cadenas DMA VIF1 de RenderWare PS2).
- `scripts/register-vu1.py <SLES_537.68> <out_vu1_dir>`:
  - Escanea los paquetes VIF `MPG` (`cmd = 0x4A`, `imm = addr_qwords`, `num = qwords`) y/o cadenas DMAtag dentro del ELF.
  - Reconstruye cada imagen VU1 válida y escribe `<hash16>_<pc>.bin` en `games/<id>/vu1/` (deduplicando por hash).
  - Si no encuentra programas válidos (p. ej. ELF desconocido), sale con código 0 y mensaje informativo (best-effort; nunca rompe `prepare-game`).
  - Pruebas unitarias con fixture sintético en `tests/python/test_register_vu1.py`.

## 2. Versionado de marcadores en `prepare-game.{ps1,sh}`

- **Overlays (`overlays/.registered`)**:
  - Escribir el contenido literal `v2-all-mwo-24` en `overlays/.registered`.
  - Al verificar si ya están registrados, exigir que el archivo contenga `v2-all-mwo-24` **y** existan `.bin` en `overlays/`. Si el marcador es vacío (instalación pre-`v1.0.1`), re-ejecutar `register-overlay.py --all --symbols-dir decomp/symbols` y reconstruir.
- **VU1 (`vu1/.registered`)**:
  - Escribir `v1-elf-vu1-aot` tras correr `register-vu1.py` y compilar con `port.sh`.
- **Hash del parche (`build/native-<id>/.patch-hash`)**:
  - Calcular el SHA-256 en hex minúsculas de `patches/ps2-native-recomp-sword.patch` y guardarlo en `<game>/build/native-<id>/.patch-hash` al completar `prepare-game.{ps1,sh}` exitosamente.
  - Añadir modo `--update-runtime` (o reutilizar el flujo idempotente actual) que re-aplica el parche, sincroniza overlays/VU1 si sus marcadores son viejos, recompila `libps2runtime.a` + relinka `ps2run` y salta la extracción de `data/game/disc` si `.extracted` ya existe.

## 3. Detección de runtime desactualizado en el launcher (`launcher/src/`)

- En `app.hpp` / `platform.cpp`:
  - `bool runtime_update_needed(const Config &c)`: devuelve `true` si `game_built(c)` es verdadero pero `<game>/build/native-<id>/.patch-hash` no existe o difiere del SHA-256 actual de `<repo>/patches/ps2-native-recomp-sword.patch`.
- En `main.cpp` / `i18n.{hpp,cpp}`:
  - En la barra de estado / pestaña Juego, si `runtime_update_needed(config)` es `true`, mostrar aviso amarillo bilingüe (EN/ES): *"A runtime update is available (performance & bug fixes). Click «Update runtime» to rebuild without re-extracting the ISO."* y cambiar la etiqueta del botón a **Update runtime / Actualizar runtime** (sin bloquear el botón *Play* si el usuario quiere jugar igual).
  - Test unitario en `launcher/tests/config_test.cpp` (hash faltante → update needed; hash coincidente → up to date; hash distinto → update needed) y actualización de `i18n_test`.
