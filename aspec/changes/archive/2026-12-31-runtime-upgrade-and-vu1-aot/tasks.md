# Tasks: runtime-upgrade-and-vu1-aot

## Phase 1 — Análisis de paquetes VU1 en `SLES_537.68` y `vurecomp`

- [x] 1.1 Inspeccionar `tools/ps2-native-recomp/runtime/src/vu_micro.cpp`, `vu_live.cpp` y `recomp/vurecomp.cpp` para documentar el formato exacto de `games/<id>/vu1/*.bin` (`<hash16>_<pc>.bin`) y el modo en que `port.sh` los compila AOT.
- [x] 1.2 Analizar el rango `0x37ECC0..0x49E0B0` de `SLES_537.68` (paquetes VIF `MPG` / cadenas DMA de RenderWare) y medir cobertura frente a los 83 bloques VU1 grabados en gameplay real (y verificar `SLPM_660.33` si aplica).

## Phase 2 — Extractor VU1 AOT y marcadores versionados en `prepare-game`

- [x] 2.1 Implementar `scripts/register-vu1.py` (puro Python) para extraer los microprogramas VU1 desde el ELF del usuario hacia `games/<id>/vu1/` con deduplicación exacta y tests sintéticos en `tests/python/test_register_vu1.py`.
- [x] 2.2 Versionar `overlays/.registered` (`v2-all-mwo-24`), añadir `vu1/.registered` (`v1-elf-vu1-aot`) y grabar `build/native-<id>/.patch-hash` (SHA-256 de `patches/ps2-native-recomp-sword.patch`) en `scripts/prepare-game.ps1` y `scripts/prepare-game.sh`, con tests en `tests/python/test_pipeline_scripts.py`.
- [x] 2.3 Medir en una instalación limpia sobre Linux (RX 6600) que `Statically registered N compiled vector programs` sube de `48` a cobertura completa y que `[vu-live]` cae a `0` compilaciones en gameplay de Cap. 1/2/6/7, registrando el delta de tiempo de build y tamaño de binario.

## Phase 3 — Detección de runtime desactualizado en el launcher (EN/ES)

- [x] 3.1 Implementar `runtime_update_needed(const Config &c)` en `launcher/src/app.hpp` y `platform.cpp` comparando `.patch-hash` con el SHA-256 de `patches/ps2-native-recomp-sword.patch`.
- [x] 3.2 Mostrar aviso bilingüe y botón **Update runtime** / **Actualizar runtime** en `launcher/src/main.cpp` + claves EN/ES en `launcher/src/i18n.{hpp,cpp}`, actualizando `config_test` e `i18n_test`.

## Phase 4 — Verificación y documentación

- [x] 4.1 Correr toda la batería de pruebas (`tests/python/`, launcher C++, runtime C++, `node scripts/check-docs.mjs`) y registrar mediciones en `docs/analysis/16-runtime-upgrade-vu1-aot.md`.
- [x] 4.2 Sincronizar `README.md`, `README.es.md`, `launcher/README.md`, `docs/STATUS.md` y `docs/es/STATUS.md`, y verificar `git status` limpio antes de commitear y archivar.
