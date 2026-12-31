# 16 — Actualización confiable del runtime/overlays y precompilación AOT de microprogramas VU1 desde `SLES_537.68`

> Fecha: 2026-12-31 · Entorno: Linux (EndeavourOS x86_64, 12 hilos, Clang, `ps2-native-recomp` en `263508314076fda7837b51434222578331047273`).

## Resumen

Este análisis documenta la implementación y medición del change `runtime-upgrade-and-vu1-aot`:

1. **Extracción AOT de microprogramas VU1 desde `SLES_537.68` (`scripts/register-vu1.py`)**:
   - Escanea las cadenas DMATag (`CNT`/`RET`/`END`) + VIF `MPG` (`cmd = 0x4A`) alineadas a 16 bytes dentro del ELF del usuario, reconstruye cada imagen VU1 de `16 KiB` y calcula el `program_key` FNV-1a exacto de `runtime/include/ps2/vu_ops.hpp` (`83/83` paridad exacta contra las capturas de gameplay).
   - Descubre la entrada `0x0000` y las sub-entradas mínimas no cubiertas tras instrucciones con E-bit (`hi & 0x40000000`) y saltos incondicionales/registro (`B`/`BAL`/`JR`/`JALR`).
   - En `SLES_537.68` extrae **`118` cadenas VIF `MPG` → `843` raíces VU1 únicas**, que al pasar por `vurecomp` (con su expansión interna de *jump targets*) producen **`2.510` programas VU1 compilados AOT** (`1.667` *jump targets*), cubriendo **`83/83` (100 %)** de los bloques grabados en gameplay real sin requerir jugar previamente.
   - Modo *best-effort*: ante ELFs sin cadenas VIF `MPG` reconocibles imprime aviso y sale con código `0` sin romper `prepare-game`.
2. **Marcadores versionados y hash de parche en `scripts/prepare-game.{sh,ps1}`**:
   - `overlays/.registered` ahora exige contenido literal `v2-all-mwo-24`, forzando automáticamente la actualización de instalaciones previas a `v1.0.1` (que tenían `.registered` vacío y sólo `2–4` overlays del menú) hacia los `24/24` overlays `MWo3` AOT.
   - `vu1/.registered` guarda `v1-elf-vu1-aot` tras correr `scripts/register-vu1.py`.
   - `build/native-<id>/.patch-hash` guarda el SHA-256 en hex minúsculas de `patches/ps2-native-recomp-sword.patch` al concluir el build.
3. **Detección de runtime desactualizado en el launcher (`launcher/src/`)**:
   - `oe::sha256_file()` (implementación pura C++20 sin dependencias externas) y `oe::runtime_update_needed(const Config &c)` comparan el SHA-256 del parche empaquetado contra `.patch-hash`.
   - Si difiere o falta `.patch-hash` en un juego ya compilado, la pestaña Juego muestra un aviso amarillo bilingüe (EN/ES) y cambia la etiqueta del botón a **Update runtime / Actualizar runtime** sin bloquear *Play*.

## Mediciones ANTES vs DESPUÉS (instalación limpia VU1 sobre `SLES_537.68`)

Comando reproducible:

```bash
rm -rf tools/ps2-native-recomp/games/sword/vu1
python3 scripts/register-vu1.py tools/ps2-native-recomp/games/sword/disc/SLES_537.68 tools/ps2-native-recomp/games/sword/vu1
cd tools/ps2-native-recomp
PS2_JOBS=12 PS2_ELF_WINDOW_PATCH="$(pwd)/../../scripts/patch-elf-window.py" \
  PS2_HORPLUS_PATCH="$(pwd)/../../scripts/patch-horplus.py" PS2_TEXT_HEURISTIC_END=0x8752D8 \
  bash scripts/port.sh sword games/sword/disc.iso --native-only --no-explore
```

| Métrica | Instalación limpia previa | Con `register-vu1.py` (VU1 AOT limpio) |
|---|---:|---:|
| Cadenas VIF `MPG` detectadas en `SLES_537.68` | — | **`118`** |
| Archivos `.bin` VU1 generados (`games/sword/vu1/`) | `48` (solo exploración de arranque) | **`843`** raíces únicas (sin jugar) |
| Cobertura de bloques VU1 grabados en gameplay real | `~48 / 83` (58 %) | **`83 / 83` (100 %)** |
| `Statically registered N compiled vector programs` | `48` (previo) / `366` (tras jugar) | **`2.510`** (`1.667` jump targets) |
| Instrucciones VU1 no soportadas (`unsupported_insn`) | `0` | **`0`** |
| Compilaciones `[vu-live]` en Arranque/Menú/Prólogo, Cap. 6 y Cap. 7 | hasta `38` (`0,6–4,0 s` c/u) | **`0`** |
| `[vu1] interpret calls` en Arranque/Menú/Prólogo, Cap. 6 y Cap. 7 | `> 0` durante compilación | **`0`** |
| Tiempo de compilación incremental `ps2run` (12 núcleos, Linux) | `2 m 10 s` (`366` VU1) | **`3 m 22 s`** (`2.510` VU1) |
| Tamaño de `ps2run` (Linux x86_64) | `99 MiB` (`366` VU1) | **`169 MiB`** (`2.510` VU1) |

## Validación en ejecución con caché `vu1-live` vacía

Ejecutado con `PS2_EE_LIVE=0`, `PS2_VU_LIVE=<dir_vacio>` y `PS2_AUDIT=1`:

| Escena | Frames | Programas VU1 AOT | `[vu-live]` compilados | `[vu1] interpret calls` | Resultado |
|---|---:|---:|---:|---:|---|
| Arranque → Menú → Cutscene → Prólogo | `0..2400` | `2.510` | `0` | **`0`** | `PASS` |
| Capítulo 6 (tarjeta + combate 3D) | `12050..12250` | `2.510` | `0` | **`0`** | `PASS` |
| Capítulo 7 (tarjeta + combate 3D) | `12050..12250` | `2.510` | `0` | **`0`** | `PASS` |

## Pruebas automatizadas verificadas

- Suite Python (`python3 -m unittest discover -s tests/python -v`): **60/60** en verde (incluyendo `tests/python/test_register_vu1.py` y los marcadores `v2-all-mwo-24`, `v1-elf-vu1-aot`, `.patch-hash` en `test_pipeline_scripts.py`).
- Launcher C++ (`ctest --test-dir work/launcher-build --output-on-failure`): **3/3** en verde (`i18n_catalog`, `config_roundtrip` con pruebas de `sha256_file` y `runtime_update_needed` para sin build / sin `.patch-hash` / coincidente / distinto, y `update_helpers`).
- Auditoría AOT (`python3 scripts/audit-recomp-coverage.py --static --check`): **`PASS`**.
- Documentación (`node scripts/check-docs.mjs` y `python3 scripts/generate-status.py --check`): en verde.
