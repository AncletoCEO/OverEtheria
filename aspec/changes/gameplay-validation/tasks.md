# Tasks: Validación de gameplay y guardado

> Usa el harness de `runtime-validation` y el save al 100 % del usuario (`.psu` en
> `OneDrive/barkley/`, solo local; nunca en git) para entrar a misiones y menús sin
> repetir el tutorial. Las corridas usan frames deterministas y savestates, no tiempos
> de pared.

## Fase 0 — Save 100 % y accesos

- [x] Importar `BESLES-53768OZSAV.psu` a `work/memcard-100.ps2` con
      `scripts/mc-import-psu.py` y validar la tarjeta con `mcformat.py check`
      (`RESULT: fine`).
- [x] Arrancar con la tarjeta, entrar a `Load Game`, ver `01/12` con `NO.01 — Desde el
      principio — 36:02`, seleccionarlo y comprobar que lleva al menú de modos y al
      Prólogo (ver `docs/analysis/10-validacion.md`).
- [x] Crear savestates deterministas: `state-menu.state` (4900), `state-loadlist.state`
      (5150), `state-modes.state` (5350), `state-win.state` (11950),
      `state-play.state` (19900, combate del Prólogo), `state-stages.state` (7300,
      `Selecc. etapa` del Modo Bonific.), `state-chapter1.state` (13000, misión del
      Capítulo 1), `state-chapter2.state` (13000, misión del Capítulo 2) y
      `state-aventura.state` (6900, Aventura de secuaces) en `work/`;
      documentados en `10-validacion.md`. Ruta determinista Cap. 2:
      `state-stages` → `down` 7500 → `cross` 7700 (nivel Normal) → `cross` 8000 →
      `cross` 8800 (Fiel) → `cross` 9600 (Galumn) → `cross` 10400 (OK) → misión;
      Cap. 1: `cross` 7500/8000 → `cross` 8800/9600/10400 → misión (`ALMIRA`,
      `TIEMPO 00:00:04`, «Misión», frames 11000); `state-chapter1.state` en 13000 y
      `work\chapter1.json` **PASS** (13500 frames, 31,98 fps). `ee-live` tradujo el
      módulo nuevo de Cap. 2 en `0x0015E000` (114 entries, 76k instrucciones). Aventura de secuaces: el
      dump `ram-aventura.bin` identificó `mission12.bin` en `0x154000`; registrada con
      `register-overlay.py` (`00154000_1821BC73.bin`, 36336 entradas), recompilado
      (377 unidades) y verificada hasta gameplay (`state-aventura.state`). Aventura de
      Dorothy entra a gameplay con traducción en vivo de `0x15B090` (`work\dorothy-entry`
      **PASS**, 10500 frames); Galerías abre su menú (`work\mode-gallery.json`).
- [x] Registrar en `docs/analysis/10-validacion.md` que el PSU y la tarjeta son locales
      (sin versionar) con su SHA-256 y comando.

**Gate**: partida al 100 % carga desde el título, el Prólogo entra a gameplay,
`state-chapter1.state`/`state-chapter2.state` retoman las misiones de los Capítulos 1 y 2,
`state-aventura.state` retoma Aventura de secuaces y `state-play.state` retoma el combate
del Prólogo sin repetir tutorial. ✅ (Capítulos 3+, Aventura de Dorothy/Galerías quedan
para Fase 1–3.)

## Fase 1 — Combatir y moverse

- [x] Probar cuadrado (combo), cámara (stick derecho) y movimiento (stick izquierdo) en la
      misión inicial, con capturas deterministas de cada estado. Verificado en el combate
      del Prólogo desde `state-play.state` (frames 20000–21150, `work/input-test`) y en
      la misión PAL del Capítulo 1 desde `state-chapter1.state` (13000→13800; `square`
      13060/13120/13180, `lx 255` 13300, `lx 0` 13440, `rx 255` 13600): **PASS** 13800
      frames, 22,42 s, 35,68 fps; frames 13200/13380/13700 (`work\chapter1-input\`)
      con SSIM 0,45045/0,35167/0,10365 frente al frame previo.
- [ ] Verificar colisiones y pausa (start), y el cambio de estado observable en el log.
      Avance: pausa y reanudación verificadas en `state-play.state` (start en 20050 →
      menú PAUSA; cross en 20200 → vuelve al combate; HUD 1:52→1:57 en 450 frames con
      ~150 en pausa, coherente con 50 Hz; `work/pause-test.json`,
      `work/pause-resume.json`). **Estado de pausa en el log verificado** con
      `PS2_TRACK=00A27CF4,4`: `work/pause-state.json` **PASS** 20400 frames (38,53 s)
      registra `[track] frame 20052 00A27CF4 00000001` y `frame 20230 00A27CF4
      00000000` (`--require`, `work\pause-state.log`). **Colisiones (abierto)**:
      Capítulo 1 desde `state-chapter1.state` con `ly=255` 500/900/1450 frames
      (`work\collision-test*.json` PASS 13500/14000/14500, 31,19/38,38/40,47 fps) y
      con `lx=0` 2400 frames (`work\collision-ch1-left.json` PASS 15500, 68,75 s,
      36,36 fps, SSIM 0,54–0,69) cruzan/rotan sin choque inequívoco; la corrida larga
      headless falla por `missing code at 0x0015A400` (`work\collision-long.json` FAIL,
      ese savestate necesita `--window`); arena de `state-aventura.state` con `ly=255`
      1200/4000 frames (`work\collision-arena.json` PASS 8100, 48,9 s, 24,54 fps;
      `work\collision-arena2.json` PASS 11000, 189,48 s, 21,64 fps; SSIM 0,46–0,58) y
      Prólogo desde `state-play.state` con `ly=255`/`ly=0` (`work\collision-play.json`
      PASS 23400, 106,5 s, 32,86 fps; `work\collision-play-back.json` PASS 22400,
      69,58 s, 35,93 fps) llegan a un disparador de diálogo con León (~21900), no a un
      muro. Falta una medición de colisión contra un límite inequívoco
      (`10-validacion.md` §Colisiones).
- [x] Medir el tick del juego (frames/segundo emulados y fps reales) y compararlo con
      50/60 Hz; documentar el método. Desde `state-chapter1.state` (13000), 600 frames
      con `--window` + `--pal` vs `--ntsc` y capturas 13050/13600: HUD `00:00:38` →
      `00:00:49` (+11 s = 50,0 Hz PAL) vs `00:00:47` (+9 s = 60 Hz NTSC); diferencia de
      ciclos PAL−NTSC 588.841.260 / 600 = 981.402 vs 983.040 teórico (99,83 %); fps
      reales 34,95 (PAL, 17,17 s) y 34,48 (NTSC, 17,40 s). Fórmula
      `frame_cycles()=kEeClock/(pal?50:60)`; evidencia `work\tick-pal.*`/`tick-ntsc.*`
      y `10-validacion.md`.
- [x] Repetir el recorrido con el savestate de misión y con el save 100 % en al menos una
      misión tardía. Hecho en Capítulo 1 desde `state-chapter1.state` y en **Capítulo 3
      (`Tierra sagrada`)** desde `state-stages.state` + save 100 %: `work\chapter3.json`
      **PASS** 13500 frames (118,4 s, 52,36 fps; frames 8000/9000/13000 con selección de
      Cap. 3 y personajes) y `work\chapter3d.json` **PASS** 14200 frames (139,9 s,
      49,32 fps) entra a la misión (frame 12000 HUD `TIEMPO 00:00:00`; frame 14200
      `00:00:37`, `x 30`, `+10` tras `square`/`lx`/`rx`; SSIM 0,66397→0,42553). También
      **Capítulo 4 (`El líder de los Enviados`)** desde `state-stages.state`: `down`
      7500/7600/7700 + `cross` 7900/8200/9000/9800/10600/10900 →
      `work\chapter4.json` **PASS** 14500 frames (150,95 s, 47,70 fps); frame 8000 con
      Cap. 4 + `Normal`, frames 13000/14500 en misión (`TIEMPO 00:00:15→00:00:40`,
      `x 0`, contador 12). También **Capítulo 5 (`Oraciones olvidadas`)**: `down`
      7500/7600/7700/7800 + `cross` 8000/8300/9100/9900/10700/11000 →
      `work\chapter5.json` **PASS** 14600 frames (157,14 s, 46,46 fps); frame 8100
      Cap. 5 + Normal, 8400/9300 Fiel/Galumn, 12000 tarjeta `Capítulo 5 / Oraciones
      olvidadas`, frames 13000/14600 en misión con HUD `TIEMPO 00:00:13→00:00:40`,
      `x 0`, objetivo `8 Niño(s)` y minimapa (`work\chapter5\`, 6 capturas). También
      **Capítulo 6 (`El nuevo OZ`)**: `down` 7500/7600/7700/7800/7900 + `cross`
      8100/8400/9200/10000/10800/11100 → `work\chapter6.json` **PASS** 14700 frames
      (162,37 s, 45,57 fps); frame 8200 Cap. 6 + Normal, 8500/9400 Fiel/Galumn, 12100
      tarjeta `Capítulo 6 / El nuevo OZ`, frames 13100/14700 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0`, enemigos y minimapa (`work\chapter6\`, 6
      capturas). También **Capítulo 7 (`Theologia`)**: `down`
      7500/7600/7700/7800/7900/8000 + `cross` 8200/8500/9300/10100/10900/11200 →
      `work\chapter7.json` **PASS** 14800 frames (159,14 s, 47,13 fps); frame 8300
      Cap. 7 + Normal, 8600/9500 Fiel/Galumn, 12200 tarjeta `Capítulo 7 / Theologia`,
      frames 13200/14800 en misión con HUD `TIEMPO 00:00:13→00:00:40`, `x 0`, contador
      24 y minimapa (`work\chapter7\`, 6 capturas). También **Capítulo 8
      (`Manifestación`)**: `down` 7500/7600/7700/7800/7900/8000/8100 + `cross`
      8300/8600/9400/10200/11000/11300 → `work\chapter8.json` **PASS** 14900 frames
      (168,51 s, 45,10 fps); frame 8400 Cap. 8 + Normal, 8700/9600 Fiel/Galumn, 12300
      tarjeta `Capítulo 8 / Manifestación`, frames 13300/14900 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0`, enemigos y minimapa (`work\chapter8\`, 6
      capturas). También **Capítulo 9 (`Un paseo por el Purgatorio`)**: `down`
      7500/7600/7700/7800/7900/8000/8100/8200 + `cross` 8400/8700/9500/10300/11100/11400
      → `work\chapter9.json` **PASS** 15000 frames (154,15 s, 49,95 fps); frame 8500
      Cap. 9 + Normal, 8800/9700 Fiel/Galumn, 12400 tarjeta `Capítulo 9 / Un paseo por
      el Purgatorio`, frames 13400/15000 en misión con HUD `TIEMPO 00:00:02→00:00:45`,
      `x 0`, etiqueta `Buscar y dest…` y minimapa (`work\chapter9\`, 6 capturas).
      También **Capítulo 10 (`Experimentos`)**: `down`
      7500/7600/7700/7800/7900/8000/8100/8200/8300 + `cross`
      8500/8800/9600/10400/11200/11500 → `work\chapter10.json` **PASS** 15100 frames
      (157,66 s, 49,47 fps); frame 8600 Cap. 10 + Normal, 8900/9800 Fiel/Galumn, 12500
      tarjeta `Capítulo 10 / Experimentos`, frames 13500/15100 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0` y minimapa (`work\chapter10\`, 6 capturas).
      También **Capítulo 11 (`Objetivo confirmado`)**: `down`
      7500/7600/7700/7800/7900/8000/8100/8200/8300/8400 + `cross`
      8600/8900/9700/10500/11300/11600 → `work\chapter11.json` **PASS** 15200 frames
      (172,53 s, 45,79 fps); frame 8700 Cap. 11 + Normal, 9000/9900 Fiel/Galumn, 12600
      tarjeta `Capítulo 11 / Objetivo confirmado`, frames 13600/15200 en misión con HUD
      `TIEMPO 00:00:14→00:00:40`, `x 0`, objetivo `31 unid. Vidas` y minimapa
      (`work\chapter11\`, 6 capturas). También **Capítulo 12 (`Amigo perdido`)**:
      `down` 7500/7600/7700/7800/7900/8000/8100/8200/8300/8400/8500 + `cross`
      8700/9000/9800/10600/11400/11700 → `work\chapter12.json` **PASS** 15300 frames
      (168,21 s, 47,56 fps); frame 8800 Cap. 12 + Normal, 9100/10000 Fiel/Galumn, 12700
      tarjeta `Capítulo 12 / Amigo perdido`, frames 13700/15300 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0` y minimapa (`work\chapter12\`, 6 capturas).
      También **Capítulo 13 (`Ilusiones que se desmoronan`)**: `down` 7500…8600
      (12 presses) + `cross` 8800/9100/9900/10700/11500/11800 →
      `work\chapter13.json` **PASS** 15400 frames (171,84 s, 47,14 fps); frame 8900
      Cap. 13 + Normal, 9200/10100 Fiel/Galumn, 12800 tarjeta `Capítulo 13 / Ilusiones
      que se desmoronan`, frames 13800/15400 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0` y minimapa (`work\chapter13\`, 6 capturas).
      También **Capítulo 14 (`Laberinto`)**: `down` 7500…8700 (13 presses) + `cross`
      8900/9200/10000/10800/11600/11900 → `work\chapter14.json` **PASS** 15500 frames
      (190,13 s, 43,13 fps); frame 9000 Cap. 14 + Normal, 9300/10200 Fiel/Galumn, 12900
      tarjeta `Capítulo 14 / Laberinto`, frames 13900/15500 en misión con HUD
      `TIEMPO 00:00:14→00:00:40`, `x 0→x 50`, contador 8, vida bajando y combate activo
      (`work\chapter14\`, 6 capturas). También **Capítulo 15 (`Fin de la corriente
      oscura`)**: `down` 7500…8800 (14 presses) + `cross` 9000/9300/10100/10900/11700/12000
      → `work\chapter15.json` **PASS** 15600 frames (177,34 s, 46,80 fps); frame 9100
      Cap. 15 + Normal, 9400/10300 Fiel/Galumn, 13000 tarjeta `Capítulo 15 / Fin de la
      corriente oscura`, frames 14000/15600 en misión con HUD `TIEMPO 00:00:13→00:00:39`,
      etiqueta `Misión`, `x 0`, combate activo y prompt `¡AHORA!` (`work\chapter15\`, 6
      capturas). También **Capítulo 16 (`Venganza y redención`)**: `down` 7500…8900
      (15 presses) + `cross` 9100/9400/10200/11000/11800/12100 →
      `work\chapter16.json` **PASS** 15700 frames (176,23 s, 47,66 fps); frame 9200
      Cap. 16 + Normal, 9500/10400 Fiel/Galumn, 13100 tarjeta `Capítulo 16 / Venganza y
      redención`, frames 14100/15700 en misión con HUD `TIEMPO 00:00:12→00:00:39`,
      etiqueta `Misión`, `x 0` y minimapa (`work\chapter16\`, 6 capturas). También
      **Capítulo 17 (`El ataque de la nada`)**: `down` 7500…9000 (16 presses) + `cross`
      9200/9500/10300/11100/11900/12200 → `work\chapter17.json` **PASS** 15800 frames
      (197,08 s, 43,13 fps); frame 9300 Cap. 17 + Normal, 9600/10500 Fiel/Galumn, 13200
      tarjeta `Capítulo 17 / El ataque de la nada`, frames 14200/15800 en misión con HUD
      `TIEMPO 00:00:13→00:00:40`, `x 0`, combate activo y minimapa
      (`work\chapter17\`, 6 capturas). También **Capítulo 18 (`Las ofrendas de los
      puros`)**: `down` 7500…9100 (17 presses) + `cross` 9300/9600/10400/11200/12000/12300
      → `work\chapter18.json` **PASS** 15900 frames (192,32 s, 44,72 fps); frame 9400
      Cap. 18 + Normal, 9700/10600 Fiel/Galumn, 13300 tarjeta `Capítulo 18 / Las ofrendas
      de los puros`, frames 14300/15900 en misión con HUD `TIEMPO 00:00:13→00:00:40`,
      `x 0`, objetivo `000`, enemigos y minimapa (`work\chapter18\`, 6 capturas).
      También **Capítulo 19 (`Canción de destrucción`)**: `down` 7500…9200 (18 presses) +
      `cross` 9400/9700/10500/11300/12100/12400 → `work\chapter19.json` **PASS** 16000
      frames (207,14 s, 42,0 fps); frame 9500 Cap. 19 + Normal, 9800/10700 Fiel/Galumn,
      13400 tarjeta `Capítulo 19 / Canción de destrucción`, frames 14400/16000 en misión
      con HUD `DOROTHY`, `TIEMPO 00:00:12→00:00:39`, `x 0` y minimapa
      (`work\chapter19\`, 6 capturas). La lista tiene 24 entradas y termina en tres
      `Capítulo 19` (`Canción de destrucción`, `El último deseo`, `Dorothy`), `Capítulo
      20 / Viento de luz` y dos `Etapa extra` (`Soldados de OZ!`, `Caín`): sondeos
      `work\stage-tail-probe.json` (21 `down` → `Viento de luz`),
      `work\stage-wrap-probe.json` (24 `down` → `Capítulo 1`) y
      `work\stage-total-probe.json` (30 `down` → `Capítulo 7`), todos PASS.
      También **Capítulo 19 (`El último deseo`)**: `down` 7500…9300 (19 presses) +
      `cross` 9500/9800/10600/11400/12200/12500 → `work\chapter19b.json` **PASS** 16200
      frames (208,94 s, 42,6 fps); frame 9600 Cap. 19 (`El último deseo`) + Normal,
      9900/10800 Fiel/Galumn, 13500 tarjeta `Capítulo 19 / El último deseo`, frames
      14500/16200 en misión con HUD `PRAESTIGIATORES`, `TIEMPO 00:00:13→00:00:41`,
      `x 0` y minimapa (`work\chapter19b\`, 6 capturas). Quedan `Capítulo 19 /
      Dorothy`, Capítulo 20 y las etapas extra.
      También **Capítulo 19 (`Dorothy`)**: `down` 7500…9400 (20 presses) + `cross`
      9600/9900/10700/11500/12300/12600 → `work\chapter19c.json` **PASS** 16300 frames
      (202,38 s, 44,47 fps); frame 9700 Cap. 19 (`Dorothy`) + Normal, 10000/10900
      Fiel/Galumn, 13600 tarjeta `Capítulo 19 / Dorothy`, frames 14600/16300 en misión
      con HUD `PRAESTIGIATORES`, `TIEMPO 00:00:13→00:00:41`, `x 0`, combate activo y
      minimapa (`work\chapter19c\`, 6 capturas). Quedan Capítulo 20 y las etapas extra.
      También **Capítulo 20 (`Viento de luz`)**: `down` 7500…9500 (21 presses) + `cross`
      9700/10000/10800/11600/12400/12700 → `work\chapter20.json` **PASS** 16400 frames
      (220,57 s, 41,26 fps); frame 9800 Cap. 20 + Normal, 10100/11000 Fiel/Galumn, 13700
      tarjeta `Capítulo 20 / Viento de luz`, frames 14700/16400 en misión con HUD
      `ATHEUS`, `TIEMPO 00:00:13→00:00:41`, `x 0`, prompt `¡AHORA!` y minimapa
      (`work\chapter20\`, 6 capturas). Quedan las dos etapas extra.
      También **Etapa extra (`Soldados de OZ!`)**: `down` 7500…9600 (22 presses) +
      `cross` 9800/10100/10900/11700/12500/12800 → `work\extra-soldados.json` **PASS**
      16500 frames (188,3 s, 48,86 fps); frame 9900 `Etapa extra / Soldados de OZ!` +
      Normal, 10200/11100 Fiel/Galumn, 13800 tarjeta `¡Soldados de OZ, el escuadrón
      asesino!`, frames 14800/16500 en misión con HUD `TIEMPO 00:00:14→00:00:42`,
      `x 0→20`, prompt `¡AHORA!`, estrellas, enemigos y minimapa
      (`work\extra-soldados\`, 6 capturas). Queda la etapa extra `Caín`.
      También **Etapa extra (`Caín`)**: `down` 7500…9700 (23 presses) + `cross`
      9900/10200/11000/11800/12600/12900 → `work\extra-cain.json` **PASS** 16600 frames
      (197,42 s, 47,11 fps); frame 10000 `Etapa extra / Caín` + Normal, 10300/11200
      Fiel/Galumn, 13900 tarjeta `Etapa extra / Caín`, frames 14900/16600 en misión con
      HUD `TIEMPO 00:00:13→00:00:41`, `x 0`, combate activo, estrellas y minimapa
      (`work\extra-cain\`, 6 capturas). Las 24 entradas de la lista quedan validadas
      (Capítulos 1–20, con tres en Cap. 19, y las dos etapas extra).

**Gate**: el jugador se mueve, ataca y recibe daño en la primera misión (y en una tardía
desde el save 100 %), con evidencia automatizada/determinista.

## Fase 2 — Guardado real

- [x] Localizar el primer punto de guardado (tutorial o desde el save 100 %) y guardar en
      la memory card; comprobar que el archivo cambia (mtime/tamaño) y que el log del
      runtime cuenta páginas escritas. Hecho desde el save 100 % en **Modo Bonific. →
      Guardar** (copia `work\memcard-save-test.ps2`): `down` 5450/5700 → menú,
      `down` 6100/6200/6300/6400 → Guardar, `cross` 6600/7200 → sobreescribir, `left`
      7500 (Sí) + `cross` 7700 → «Guardar completado.» (frame 8600). `work\save-confirm.json`
      **PASS** 8800 frames (25,72 s, 134,15 fps); `card_use` 1715 reads, **99 page writes,
      9 block erases**; archivo mismo tamaño 8.650.752 B, SHA-256 cambió
      `694afd4a…`→`dd3c11a9…` y mtime nuevo.
- [x] Reiniciar el juego y cargar la partida nueva desde `Load Game`, verificando el
      estado guardado. Nuevo proceso con `work\memcard-save-test.ps2` y
      `state-menu.state` (4900): `cross` 4950 abre la lista y `cross` 5150 carga;
      frame 5100 muestra `NO.01 — Desde el principio` actualizado a fecha
      `2026.12.25 13:49` y tiempo **36:03** (antes 36:02) y frame 5450 el menú de modos;
      `work\save-load.json` **PASS** 5800 frames (6,12 s, 147,18 fps), 1035 reads / 0
      writes / 0 erases (`work\save-load\`).
- [x] Verificar además el guardado desde la tarjeta importada del save 100 % sin
      corromper las entradas existentes (`mcformat.py check` antes/después). Antes y
      después del guardado sobre la copia: `RESULT: fine`, 2 directorios, 14 archivos,
      157 clusters (sin entradas perdidas).
- [x] Automatizar la parte de runtime con `scripts/test_memcard.py` (casos de flush y
      tarjeta dañada) y documentar los casos manuales restantes. `test_memcard.py
      --game sword` completo (casos 1–9, con ventana/Ctrl+Break/crash y checker)
      → **RESULT: all passed**: escritura al frame limit/halt, cambio de una sola página,
      tmp bloqueado deja la card intacta, timer de 50 frames, cierre de ventana,
      Ctrl+Break, crash deja `card.crash.ps2`, ECC/FAT 8/8. Manuales restantes
      documentados en `10-validacion.md`: guardado real en Modo Bonific. y recarga en
      `Load Game` (ya hechos) y guardado desde partida nueva/tutorial (pendiente).

**Gate**: partida guardada y recargada desde el título, tanto nueva como derivada del save
100 %, con la tarjeta verificada por ECC/FS.

## Fase 3 — Versión japonesa

- [x] Re-verificar el arranque/attract de `Oz` (`SLPM_660.33`, `Oz (Japan).iso`) con
      ventana + `--ntsc` + memory card vacía (`work\memcard-oz.ps2`): **PASS** 2400
      frames (42,17 s, 56,91 fps, 4 capturas, sin `missing code`); frames 1200/2400 con
      «PRESS START BUTTON / OZ Over Zenith» (`work\oz-boot-card/`). Sin `--memcard` la
      pantalla queda negra; `run-scenario.py` ahora expone `--ntsc`/`--pal`.
- [x] Confirmar el menú principal de `Oz` (después del attract): `start` en 2800 →
      `New Game` / `Load Game` (frames 3000/4000, `work\oz-menu\`; `Load Game` atenuado
      con tarjeta vacía); en JP confirmar es `circle` (`cross` cancela y vuelve al
      attract demo, frame 5000 de `work\oz-newgame\`). `start` 2800 + `up` 3300 +
      `circle` 3900 → menú de modo (frames 4200–6000, `work\oz-newgame3\`:
      `ストーリーモード`/`セーブ`/`ゲーム終了` y dos `??????????`); `circle` 4500 → submenú
      Story Mode con `新しく始める` seleccionado (frames 5000–7200, `work\oz-story\`,
      corrida PASS 7200 frames, 59,14 fps, sin `missing code`).
- [x] Verificar que la primera misión/escena jugable japonesa carga y responde a input
      (registrar los overlays que necesite si falta código). Secuencia reproducible con
      ventana + `--ntsc` + `work\memcard-oz.ps2`: `circle` 5200 sobre `新しく始める`
      entra al prólogo (`???` / `凄いな…`, `△ 早送り` / `START スキップ`); savestate
      `work\oz-prologue.state` (frame 7800). Desde ahí, `start` en el diálogo avanza la
      escena 3D; `start` dentro de la escena 3D abre **PAUSA** (`ゲームに戻る`,
      `ステージ最初からリトライ`, `タイトル画面へ`, frame 9200 `work\oz-advance\`).
      Varios `start` (7900/8150/8400/8650) llegan a la escena jugable con tutorial
      `□ 連打で連続攻撃` (frame 10000 `work\oz-mission\`); `square` cada ~150 frames
      (9300–10200) produce combos/efectos visibles (frames 9800/10200/10800,
      `work\oz-input\`), corrida PASS 10800 frames (87,21 s, 34,40 fps) sin
      `missing code`, y savestate `work\oz-gameplay.state` (frame 10400).
      **Headless JP resuelto**: reconstruido `native-oz` con las entradas actuales
      (`games/oz/entries.txt` ya tenía `7f2dd8`/`7f76c0`; el exe era viejo): 400 frames
      PASS (3,5 s, 114,31 fps, sin `ee-live`; `work\oz-headless-test.json`); 3000
      frames con `start` 2800 → **PASS** 22,4 s, 133,9 fps, frames 1200/2400/3000
      (2400 `PRESS START BUTTON / OZ Over Zenith`, 3000 menú `New Game`/`Load Game`;
      `work\oz-headless-flow.json`). Gameplay headless: primer fallo `0x154530` →
      `PS2_DUMP=work\oz-ram-play.bin` mostró `mission01.bin` en `0x154000`
      (`MWo3` text `0x2bc0`/data `0x4900`); registrado `00154000_CD9FC54C.bin`
      (29.952 B) + 2800 entradas; luego fallo `0x136BC0` → dump mostró
      `prg_player_0.bin` en `0x100000` (text `0x37dc0`/data `0x19000`); registrado
      `00100000_27F9F503.bin` (331.264 B) + 57.200 entradas (total 147.503); `eerecomp`
      291 unidades/3 overlays/147.440 instrucciones; rebuild `native-oz`. Corrida
      `work\oz-headless-play.json` **PASS** 10800 frames desde `oz-gameplay.state`
      (10400→10800, `square` 10500/10600/10700), 28,74 s (13,92 fps), capturas
      10600/10800 (`work\oz-headless-play\`, dHash `692a3e36…`→`6d2b3a2e…`), sin
      `missing code` ni `ee-live`.
- [x] Documentar diferencias (texto, audio, nombres, guardado) respecto a PAL.
      Tabla comparativa en `docs/analysis/07-runtime-nativo.md` §Diferencias PAL vs JP:
      título/copyright y selector de 5 idiomas PAL vs arranque directo `OZ Over Zenith`;
      menús JP (`New Game`/`Load Game`, `ストーリーモード`, `セーブ`, `ゲーム終了`, dos
      filas `??????????` con card vacía) vs PAL (`Nueva part`, `Salir/Guardar/Modo
      Historia/Modo Bonific./Aventura de secuaces`); tutorial/diálogo/pausa JP
      (`□ 連打で連続攻撃`, `凄いな…`, `ゲームに戻る`, `△ 早送り`); `circle` confirma y
      `cross` cancela en JP vs `cross` confirma en PAL; PAL 50 Hz vs JP 60 Hz (`--ntsc`);
      carpeta de guardado `BISLPM-66033OZSAV` (JP ELF) vs `BESLES-53768OZSAV` (PAL),
      ambos `savedata%02d.bin`/`save00`; card JP sigue vacía (1 dir/0 files), guardado
      JP en card pendiente; escucha A/B de audio UNDUB pendiente.

**Gate (avance)**: ✅ con ventana (`ee-live`) + `--ntsc` + memory card, `Oz` llega a una
escena jugable con tutorial y responde a input (`square` → combos; `07-runtime-nativo.md`,
savestates `oz-prologue.state`/`oz-gameplay.state`); diferencias PAL/JA documentadas y
JP **headless** validado (boot→título 3000 frames y gameplay 10400→10800, 291 unidades,
overlays `menu`/`mission01`/`prg_player_0`, sin `ee-live` ni `missing code`). Quedan para
seguimiento: HUD/etiqueta de misión y finalización JP, guardado JP en card y escucha A/B
de audio JP/UNDUB.

## Fase 4 — Cierre

- [x] Registrar las mediciones en `docs/analysis/07-runtime-nativo.md` y
      `docs/analysis/10-validacion.md`. Hecho: `07-runtime-nativo.md` actualiza card
      (guardado real: 99 páginas/9 borrados, `Load Game` 36:03), JP (ventana/headless,
      sin `ee-live`) y pendientes (24 entradas de `Selecc. etapa` validadas);
      `10-validacion.md` registra guardado/carga, JP, tick 50/60 Hz, pausa y las 24
      entradas (`chapter1`…`chapter20`, `chapter19b`/`19c`, `extra-soldados`/`extra-cain`).
- [x] Actualizar `docs/STATUS.md`/`docs/es/STATUS.md`, `README.md`/`README.es.md` y
      `docs/status/port_status.json` (guardado real, misiones, versión JP). Hecho:
      estado con guardado/carga real en la card 100 %, JP ventana/headless, Capítulos
      1–20 (Cap. 19 con tres entradas) y etapas extra; `generate-status.py --check` y
      `check-docs.mjs` verdes.
- [ ] Sincronizar el spec y archivar el change.

**Gate**: documentación con comandos, estado regenerado con `--check` verde y `git
status` sin contenido del juego.
