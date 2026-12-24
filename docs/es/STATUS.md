# Estado del port

[ [English](../STATUS.md) | Español ]

> Reporte técnico generado a partir de [`status/port_status.json`](../status/port_status.json)
> y [`status/modules_tree.json`](../status/modules_tree.json). Los números de decomp salen de
> `decomp/modules.json` y `decomp/symbols/*.csv`. Regeneración:
> `python scripts/generate-status.py`. Dashboard: GitHub Pages (`site/`).

## Resumen

**El juego arranca y corre en nativo** sobre `ps2-native-recomp`: menú de vídeo, diálogo de
memory card, menú principal, cutscene, entrada al gameplay, música y efectos de sonido.
Todavía no es jugable de punta a punta: falta registrar las 25 misiones y pulir cámara y
fin de misión.

| Métrica | Valor | Evidencia |
|---|---:|---|
| Funciones catalogadas | 13.740 | `decomp/symbols/` (8.815 `main` + 4.925 overlays) |
| Overlays `MWo` | 25 (24 con código) | `decomp/modules.json` |
| Cobertura de decomp en overlays | 98,81 % | `decomp/analysis/decompilation-summary.md` |
| `.text` cubierto | 8.017.984 B | `main` 5.667.968 + `OL.BIN` 2.350.016 |
| Plataformas publicadas | Windows x86-64, Linux x86-64 | release v0.1.10 |
| PS Vita | pendiente | `aspec/changes/vita-native-port/` |

## Por plataforma

| Plataforma | Estado | Evidencia |
|---|---|---|
| Windows x86-64 | funciona | `OverEtheria-0.1.10-windows-x86_64.zip` (v0.1.10) |
| Linux x86-64 | funciona | `OverEtheria-0.1.10-linux-x86_64.AppImage` (v0.1.10) |
| PS Vita | pendiente | requiere build 100 % AOT y overlays registrados |

CI: `.github/workflows/release.yml` construye y empaqueta ambas plataformas.

## Por subsistema del runtime

| Subsistema | Estado | Medición / evidencia |
|---|---|---|
| Ventana de código `0x100000` | funciona | `[ee-live] switched in the library of window 0x00100000` (commit `5385d82`) |
| Cabecera `MWo3` | funciona | `menu.bin` cargado verbatim; sólo texto ejecutable (`5385d82`) |
| Prólogos como semillas | funciona | cada `addiu sp,sp,-N` sembrado como entrada (`5385d82`) |
| Traducción en vivo | funciona | 480 s sin `missing code`, 36–50 fps (`docs/analysis/07-runtime-nativo.md`) |
| Overlays de misión | pendiente | sólo `menu.bin` registrado |
| Boot y extracción del ISO | funciona | 87 archivos, 4,5 GB; el ISO se puede borrar (`c7e4f0c`) |
| Modo carpeta (`--disc`) | funciona | `read(lba,count)` desde el archivo que lo contiene (`c7e4f0c`) |
| Vídeo y presentación | funciona | escena 3D, retratos y diálogo (`5385d82`) |
| Backend portable de render | pendiente | `docs/roadmap.md` fase 6 |
| Audio (SPU2) | funciona | música ADMA y efectos; fuga del release corregida, 23 → 1 voces atascadas (`docs/analysis/09-audio-spu2.md`) |
| Input (pad / 26 acciones) | funciona | secuencia de botones medida; `keys.ini` (`5385d82`, `fa17b56`) |
| Memory card | funciona | tarjeta de 8 MB; el juego ofrece `Load Game` (`5385d82`) |
| Savestates | funciona | `--load-state` retoma en gameplay (`1d5ea75`) |
| Guardado post-tutorial | pendiente | el juego no guarda hasta terminar el tutorial |
| Cinco idiomas (EN/FR/DE/IT/ES) | funciona | texto y acentos renderizados (`5385d82`) |
| NTSC 60 Hz / PAL 50 Hz | funciona | `SetGsCrt mode 0x2` → 60 fps; `0x3` → ~50 fps |
| Versión japonesa (`Oz`) | funciona | compila (223 unidades) y attract «OZ» a 60 fps (`5f7efe4`) |
| Launcher | funciona | prepara y lanza desde el ISO (`fa17b56`) |

## Módulos `MWo`

Totales por módulo calculados desde `decomp/modules.json` + los CSV. Tabla completa en
[`status/modules_tree.json`](../status/modules_tree.json); treemap en
[`status/modules_status.svg`](../status/modules_status.svg).

| Módulo | Base | Funciones | Cobertura |
|---|---|---|---|
| `main` | `0x4c0000` | 8.815 | 62,6 % |
| `menu` | `0x100000` | 1.029 | 98,79 % |
| `prg_player_0` | `0x100000` | 269 | 98,75 % |
| `mission01` | `0x154000` | 29 | 100,0 % |
| `mission20` | `0x154000` | 564 | 96,75 % |
| `mission12` | `0x154000` | 322 | 96,91 % |
| `mission21` | `0x154000` | 314 | 96,69 % |
| `mission09` | `0x154000` | 271 | 99,52 % |
| `mission15`–`mission25` | `0x154000` | … | 96,7–100 % |
| `mission98` | `0x154000` | 0 | stub (192 B de ceros) |

La cobertura de cada overlay está en `decomp/analysis/decompilation-summary.md` y en el
`modules_tree.json` generado. `main` mide 62,6 % porque cubre 8.815 funciones sobre
9.318 descubribles; el resto son huecos de código de 50,8 KB. La medición de Ghidra de
`decomp/analysis/main-coverage.md` reporta 61,69 % para el mismo baseline (métrica distinta:
bytes descubiertos sobre `.text` del ELF).

## Huecos y problemas conocidos

- **Misiones**: sólo el inicio de misión es jugable; `mission01` es el único flujo con
  gameplay medido. Las 24 restantes no están registradas en runtime.
- **Fin de misión y cámara**: sin medir (`docs/roadmap.md` fase 4).
- **Guardado**: la tarjeta se detecta y `Load Game` aparece, pero falta el gate manual de
  guardar y recargar después del tutorial.
- **Port a Vita**: bloqueado por el compilador en vivo (`<dlfcn.h>`/`<spawn.h>`) y por
  overlays sin precompilar; ver `aspec/changes/vita-native-port/proposal.md`.
- **`main` a 61,69 %**: deuda de descubrimiento por referencias, no código perdido.

## Reproducción

```bash
# regenerar artefactos y verificar
python scripts/generate-status.py
python scripts/generate-status.py --check

# medición de la decomp
node scripts/summarize-decomp.mjs
node scripts/validate-decomp.mjs

# validación del runtime y del juego (tests unitarios, importación .psu, runner de escenarios)
# ver docs/analysis/10-validacion.md
```

Cada afirmación de este reporte referencia un commit o un documento con su comando; si el
`--check` falla, el reporte y el dashboard quedaron desactualizados respecto de las fuentes.
