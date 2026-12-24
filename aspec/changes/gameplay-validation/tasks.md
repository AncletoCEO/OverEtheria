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
      (5150), `state-modes.state` (5350), `state-win.state` (11950) y `state-play.state`
      (19900, combate del Prólogo) en `work/`; documentados en `10-validacion.md`.
      (Faltan selección de misión/mapa y misiones posteriores al Prólogo.)
- [x] Registrar en `docs/analysis/10-validacion.md` que el PSU y la tarjeta son locales
      (sin versionar) con su SHA-256 y comando.

**Gate**: partida al 100 % carga desde el título, el Prólogo entra a gameplay y
`state-play.state` retoma una escena jugable (combate con HUD) sin repetir tutorial. ✅
La selección de misión/mapa y las misiones posteriores quedan para Fase 1–2.

## Fase 1 — Combatir y moverse

- [ ] Probar cuadrado (combo), cámara (stick derecho) y movimiento (stick izquierdo) en la
      misión inicial, con capturas deterministas de cada estado. Avance: verificado en el
      combate del Prólogo desde `state-play.state` (frames 20000–21150,
      `work/input-test`): cuadrado ataca, `lx` mueve y `rx`/`ry` giran la cámara; falta
      repetirlo en la misión inicial/tutorial.
- [ ] Verificar colisiones y pausa (start), y el cambio de estado observable en el log.
      Avance: pausa y reanudación verificadas en `state-play.state` (start en 20050 →
      menú PAUSA; cross en 20200 → vuelve al combate; HUD 1:52→1:57 en 450 frames con
      ~150 en pausa, coherente con 50 Hz); faltan colisiones y el estado en el log
      (`work/pause-test.json`, `work/pause-resume.json`, `10-validacion.md`).
- [ ] Medir el tick del juego (frames/segundo emulados y fps reales) y compararlo con
      50/60 Hz; documentar el método.
- [ ] Repetir el recorrido con el savestate de misión y con el save 100 % en al menos una
      misión tardía.

**Gate**: el jugador se mueve, ataca y recibe daño en la primera misión (y en una tardía
desde el save 100 %), con evidencia automatizada/determinista.

## Fase 2 — Guardado real

- [ ] Localizar el primer punto de guardado (tutorial o desde el save 100 %) y guardar en
      la memory card; comprobar que el archivo cambia (mtime/tamaño) y que el log del
      runtime cuenta páginas escritas.
- [ ] Reiniciar el juego y cargar la partida nueva desde `Load Game`, verificando el
      estado guardado.
- [ ] Verificar además el guardado desde la tarjeta importada del save 100 % sin
      corromper las entradas existentes (`mcformat.py check` antes/después).
- [ ] Automatizar la parte de runtime con `scripts/test_memcard.py` (casos de flush y
      tarjeta dañada) y documentar los casos manuales restantes.

**Gate**: partida guardada y recargada desde el título, tanto nueva como derivada del save
100 %, con la tarjeta verificada por ECC/FS.

## Fase 3 — Versión japonesa

- [ ] Confirmar el menú principal de `Oz` (después del attract).
- [ ] Verificar que la primera misión japonesa carga y responde a input (registrar los
      overlays que necesite si falta código).
- [ ] Documentar diferencias (texto, audio, nombres, guardado) respecto a PAL.

**Gate**: la versión japonesa llega a gameplay con evidencia reproducible.

## Fase 4 — Cierre

- [ ] Registrar las mediciones en `docs/analysis/07-runtime-nativo.md` y
      `docs/analysis/10-validacion.md`.
- [ ] Actualizar `docs/STATUS.md`/`docs/es/STATUS.md`, `README.md`/`README.es.md` y
      `docs/status/port_status.json` (guardado real, misiones, versión JP).
- [ ] Sincronizar el spec y archivar el change.

**Gate**: documentación con comandos, estado regenerado con `--check` verde y `git
status` sin contenido del juego.
