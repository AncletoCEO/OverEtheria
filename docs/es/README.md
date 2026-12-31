# Documentación

[ [English](../README.md) | Español ]

## Mapa de idiomas

- **Inglés**: este índice no; el índice principal es [`../README.md`](../README.md),
  junto con [`../roadmap.md`](../roadmap.md) y los documentos de producto en la raíz
  (`README.md`, `PRODUCT.md`, `AGENTS.md`).
- **Español**: `docs/es/` replica la documentación de producto
  (`docs/es/roadmap.md`, `docs/es/README.md`); `README.es.md` en la raíz es la réplica
  española de `README.md`.
- **Español, congelado**: `docs/analysis/` y `docs/formats/` son **medición fechada con
  comandos de reproducción**. Se conservan en español a propósito: traducirlas rompería
  las referencias cruzadas y la cadena de evidencia. No son una traducción a medias.
- **Artifacts**: `aspec/` se escribe en el idioma de la conversación, según
  `AGENTS.md` §`LOCKED: artifacts-language`.

Todo lo que sigue está medido sobre el disco `Sword of Etheria.iso`
(MD5 `b9c5115b77b7f05fbf14a67df8d3f99d`) y los repos de `tools/`.
Cada documento incluye cómo reproducir la medición.

## Análisis

| Documento | Contenido |
|---|---|
| [`../analysis/00-resumen.md`](../analysis/00-resumen.md) | TL;DR, números clave y hallazgos |
| [`../analysis/01-disco.md`](../analysis/01-disco.md) | Contenido del ISO, tamaños y formatos |
| [`../analysis/02-ejecutable-y-overlays.md`](../analysis/02-ejecutable-y-overlays.md) | ELF, mapa de memoria, overlays `MWo` y `SIMB` |
| [`../analysis/03-intento-anterior.md`](../analysis/03-intento-anterior.md) | Qué logró el recomp previo, dónde se trabó y qué ya está refutado |
| [`../analysis/04-estrategia-decomp.md`](../analysis/04-estrategia-decomp.md) | Recompilar vs decompilar; qué es viable y en qué orden |
| [`../analysis/05-entorno.md`](../analysis/05-entorno.md) | Máquina, toolchain instalado/faltante y estimaciones |
| [`../analysis/06-herramientas.md`](../analysis/06-herramientas.md) | Veredicto por herramienta (REA, PS2Recomp, Ghidra, PCSX2) |
| [`../analysis/07-runtime-nativo.md`](../analysis/07-runtime-nativo.md) | Runtime nativo: build, parches, medición y reproducción |
| [`../analysis/09-audio-spu2.md`](../analysis/09-audio-spu2.md) | Audio del SPU2: efectos perdidos (issue #16), captura y análisis |
| [`../analysis/10-validacion.md`](../analysis/10-validacion.md) | Validación del runtime y del juego: tests unitarios, importación de save `.psu`, flujo Load Game y runner de escenarios |
| [`../analysis/12-fmv-modes.md`](../analysis/12-fmv-modes.md) | Modos de calidad de FMV (`none`/`realtime`/`hd`), pack HD y mediciones de rendimiento |
| [`../analysis/13-fmv-pillarbox-titlecards.md`](../analysis/13-fmv-pillarbox-titlecards.md) | Pillarbox 4:3 de FMV, tarjetas de capítulo y texturas HD 2D |
| [`../analysis/14-titlecards-generator-and-perf.md`](../analysis/14-titlecards-generator-and-perf.md) | Generador directo de tarjetas HD desde `INTER.BIN` y poda de pasadas ocluidas |
| [`../portmaster.md`](../portmaster.md) | Port handheld ARM64 / BananaOS / PortMaster (pausado): build, AOT, notas de dispositivo, mediciones y launcher anterior |
| [`widescreen.md`](../widescreen.md) ([Español](widescreen.md)) | Guía de 16:9: FOV Hor+, HUD en área segura 4:3, pillarbox y HUD ancho completo |

## Formatos

| Documento | Contenido |
|---|---|
| [`../formats/simb.md`](../formats/simb.md) | Contenedor `SIMB` (assets y overlays) |
| [`../formats/mwo.md`](../formats/mwo.md) | Header de overlay `MWo` |
| [`../formats/tyosd.md`](../formats/tyosd.md) | Archivo de audio `TYOSD` |

## Plan

- [`roadmap.md`](roadmap.md): fases, entregables y gates.

## Estado

- [`STATUS.md`](STATUS.md): reporte técnico por plataforma, subsistema y módulo.
- [`../status/port_status.json`](../status/port_status.json) y
  [`../status/milestones.json`](../status/milestones.json): fuente declarativa del dashboard.
  Los SVG y `../status/modules_tree.json` se generan con
  `python scripts/generate-status.py`.
