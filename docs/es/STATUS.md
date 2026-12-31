# Estado del port

[ [English](../STATUS.md) | Español ]

> Reporte técnico generado a partir de [`status/port_status.json`](../status/port_status.json)
> y [`status/modules_tree.json`](../status/modules_tree.json). Los números de decomp salen de
> `decomp/modules.json` y `decomp/symbols/*.csv`. Regeneración:
> `python scripts/generate-status.py`. Dashboard: GitHub Pages (`site/`).

## Resumen

**El juego arranca y corre en nativo** sobre `ps2-native-recomp`: menú de vídeo, diálogo de
memory card, menú principal, cutscene, entrada al gameplay, Capítulos 1–20 (Capítulo 19
con tres entradas) y las etapas extra (`Soldados de OZ!`, `Caín`) desde el save 100 %,
japonés `Oz` (ventana y headless), música y efectos de sonido, más guardado/carga real en
memory card. El 16:9 usa Hor+ real con el HUD/diálogo 2D en área segura 4:3 (o modo de HUD
extendido), FMV/menús y tarjetas de capítulo con pillarbox negro limpio, y texturas HD 2D
opt-in para las ilustraciones de las tarjetas; el launcher expone el modo de HUD, un
upscale opt-in en ejecución del muestreo 2D de FMV/HUD y las texturas HD 2D (todo apagado
por defecto). Todavía no es jugable de punta a punta: faltan el cierre de misión, las
galerías restantes y los overlays de misión sin registrar.

| Métrica | Valor | Evidencia |
|---|---:|---|
| Funciones catalogadas | 13.740 | `decomp/symbols/` (8.815 `main` + 4.925 overlays) |
| Overlays `MWo` | 25 (24 con código) | `decomp/modules.json` |
| Cobertura de decomp en overlays | 98,81 % | `decomp/analysis/decompilation-summary.md` |
| `.text` cubierto | 8.017.984 B | `main` 5.667.968 + `OL.BIN` 2.350.016 |
| Plataformas publicadas | Windows x86-64, Linux x86-64 | release v1.0.5 |
| PS Vita | pendiente | `aspec/changes/archive/2026-12-26-vita-native-port/` |

## Por plataforma

| Plataforma | Estado | Evidencia |
|---|---|---|
| Windows x86-64 | funciona | `OverEtheria-1.0.5-windows-x86_64.zip` (v1.0.5) |
| Linux x86-64 | funciona | `OverEtheria-1.0.5-linux-x86_64.AppImage` (v1.0.5) |
| PS Vita | pendiente | requiere build 100 % AOT y overlays registrados |

CI: `.github/workflows/release.yml` construye y empaqueta las dos plataformas x86-64.

## Por subsistema del runtime

| Subsistema | Estado | Medición / evidencia |
|---|---|---|
| Ventana de código `0x100000` | funciona | `[ee-live] switched in the library of window 0x00100000` (commit `5385d82`) |
| Cabecera `MWo3` | funciona | `menu.bin` cargado verbatim; sólo texto ejecutable (`5385d82`) |
| Prólogos como semillas | funciona | cada `addiu sp,sp,-N` sembrado como entrada (`5385d82`) |
| Traducción en vivo | funciona | 480 s sin `missing code`, 36–50 fps (`docs/analysis/07-runtime-nativo.md`) |
| Overlays de misión | funciona | 24/24 overlays `MWo` con código registrados AOT desde `OL.BIN` (35 `.bin`, 192.111 entradas); 7/7 escenas headless + swap `state-stages`→Cap. 2 PASS con `PS2_EE_LIVE=0` (`9e99179`, `11-rendimiento.md`) |
| Rendimiento del runtime nativo | funciona | 1×: `chapter1` 27,54→55,80 fps (2,03×), `chapter2` 35,35→63,67 fps, `play` 30,70→57,28 fps, `modes` 108,28→116,84 fps; 3× `UPSCALE2D=1`: `movie` 11,28→19,88 fps (1,76×), `chapter1` 7,75→12,34 fps; `ram_spin_watch` genérico −14 a −53 % CPU (`unit_0089` 12,7→1,7 % `ch1`, 25,0→1,1 % `modes`); 8/8 tests CI, 33/33 Python (`30311ed`, `9e99179`, `98a29cf`, `11-rendimiento.md`) |
| Boot y extracción del ISO | funciona | 87 archivos, 4,5 GB; el ISO se puede borrar (`c7e4f0c`) |
| Modo carpeta (`--disc`) | funciona | `read(lba,count)` desde el archivo que lo contiene (`c7e4f0c`) |
| Vídeo y presentación | funciona | escena 3D, retratos/diálogo; resolución interna 1×–6×, filtros entero/bilineal/CAS; 16:9 Hor+ con HUD área segura 4:3 / `--hud-wide`; FMV/menús con pillarbox; pillarbox 4:3 de FMV en `none`/`realtime`/`hd` (banda 512×320 medida, `PS2_TRACE_MOVIE`/`PS2_TRACE_BLIT`) y tarjetas de capítulo en 16:9 safe y `--hud-wide` (tarjetas 5/6/7, detector de cobertura 2D + prims2d); salto exacto de lectura VRAM en mezcla opaca (`gs.wgsl`) + poda de pasadas ocluidas por cobertura opaca (`gpu.cpp`, RX 6600 6× `27,9→4,97 ms` GPU = `7,7×` mejora neta, 0 hitches de ventana, paridad bit a bit); texturas HD 2D opcionales (`PS2_HD_TEXTURES`, hash canónico + `decoded` extendido, extractor directo desde `INTER.BIN` a `1234×1234` para 448 filas visibles, generador en un clic en launcher); upscale opt-in de FMV/HUD 2D (`PS2_UPSCALE2D`) y 3 modos de calidad de FMV (`PS2_FMV_MODE=none\|realtime\|hd`: deblock+EASU/RCAS desacoplando `2×–6×`, pipe HD `ffmpeg` con sync SCR + RCAS 4-tap y fallback) (`ce4c937`, `c8e70aa`, `f68b3cf`, `0bb09a4`, `fe09e7f`, `a168bc5`, `8aa858e`, `12-fmv-modes.md`, `13-fmv-pillarbox-titlecards.md`, `14-titlecards-generator-and-perf.md`) |
| Backend portable de render | pendiente | `docs/roadmap.md` fase 6 |
| Audio (SPU2) | funciona | música ADMA/efectos; fuga del release corregida, 23 → 1 voces atascadas; `PS2_TRACE_SPU2` + control `REVERB=0` PASS 10000 frames (`09-audio-spu2.md`, `abc243a`) |
| Input (pad / 26 acciones) | funciona | secuencia de botones medida; `keys.ini` (`5385d82`, `fa17b56`) |
| Memory card | funciona | tarjeta de 8 MB; `Load Game` + guardado/carga real sobre la card 100% (`3e96fc1`, `d9f14b1`) |
| Savestates | funciona | `--load-state` retoma en gameplay (`1d5ea75`) |
| Guardado post-tutorial | parcial | Modo Bonific.→Guardar: 99 páginas/9 borrados, ECC fine; `Load Game` muestra NO.01 36:03; faltan partida nueva/tutorial y JP |
| Cinco idiomas (EN/FR/DE/IT/ES) | funciona | texto y acentos renderizados (`5385d82`) |
| NTSC 60 Hz / PAL 50 Hz | funciona | `SetGsCrt mode 0x2` → 60 fps; `0x3` → ~50 fps |
| Versión japonesa (`Oz`) | funciona | 291 unidades / 3 overlays; ventana y headless hasta menú/prólogo/gameplay con combos; diferencias PAL/JA documentadas (`fe73c76`, `4c19cc0`) |
| Launcher | funciona | prepara/lanza desde ISO; selector ISO Linux; pestaña Video 1×–6× + filtro + HUD safe/wide + «Upscale FMV y HUD» + 3 modos FMV + generador del pack HD con `ffmpeg` en un clic (`--scale 2`) + texturas HD 2D opcionales (toggle, conteo de PNG, generador desde `INTER.BIN` en un clic con progreso/log, abrir/crear `hd-textures`, `PS2_HD_TEXTURES=1` + dir); wrap de textos + scroll; validación MD5 del ISO del usuario; progreso/error exacto; smoke tests CLI (`58834ce`, `c5bbd85`, `2c04dcb`, `13-fmv-pillarbox-titlecards.md`, `14-titlecards-generator-and-perf.md`) |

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

- **Misiones**: Prólogo, Aventura de secuaces, Capítulos 1–20 (Capítulo 19 con tres
  entradas) y las dos etapas extra (`Soldados de OZ!`, `Caín`) tienen gameplay medido;
  las 24 entradas de `Selecc. etapa` quedan validadas. Faltan los overlays de las demás
  misiones.
- **Cámara y fin de misión**: cámara (stick derecho), combate, tick 50/60 Hz,
  pausa/reanudación y estado de pausa en el log (`PS2_TRACK=00A27CF4,4`) medidos en
  Prólogo/Capítulos; colisiones medidas en Capítulo 2; falta el fin de misión y el
  HUD/etiqueta/finalización JP.
- **Validación del ISO**: `scripts/check-iso-md5.py` valida el MD5 del ISO del usuario
  (PAL, JP, UNDUB) antes de que `prepare-game` compile; el job `verify` de
  `release.yml` ejecuta la tabla y sus 6 tests y las notas del release publican los
  hashes.
- **Guardado**: verificados guardado real y recarga desde la card 100% (99 page writes,
  ECC fine, Load Game 36:03); faltan partida nueva/tutorial y guardado JP en card (la
  pantalla de `セーブ` JP quedó sólo con el logo, 0 writes).
- **Japonés**: boot/menú/prólogo/gameplay funcionan con ventana y headless sin `ee-live`
  ni `missing code`; las diferencias PAL/JA están en `07-runtime-nativo.md`.
- **DIFF conocido**: `vu/lower/efu` (13/223 líneas, últimos bits de aproximaciones EFU)
  queda aceptado en `KNOWN_DIFF`; 54 PASS, 1 DIFF, 0 HANG/FAIL en 55 autotests.
- **Port a Vita**: bloqueado por el compilador en vivo (`<dlfcn.h>`/`<spawn.h>`) y por
  overlays sin precompilar; ver `aspec/changes/archive/2026-12-26-vita-native-port/proposal.md`.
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
