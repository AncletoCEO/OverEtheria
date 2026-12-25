# Spec: gameplay

## Purpose

TBD

## Requirements

### Requirement: Input, cámara y pausa verificados

El sistema SHALL permitir verificar de forma determinista el movimiento, el combate, la
cámara, las colisiones y la pausa del juego desde savestates.

#### Scenario: Movimiento, combate y cámara

- **WHEN** se ejecuta un escenario desde un savestate con `square`, `lx`/`ly` y `rx`
- **THEN** el juego corre hasta el frame pedido sin `missing code` y las capturas muestran
  movimiento, ataque y giro de cámara (SSIM distinta frente al frame previo)

#### Scenario: Pausa y reanudación observables

- **WHEN** se pulsa `start` en combate y luego `cross` en el menú PAUSA
- **THEN** el reloj del HUD se congela durante la pausa, la bandera `0x00A27CF4` pasa a 1
  y vuelve a 0 en el log (`PS2_TRACK`) y el combate se reanuda

#### Scenario: Colisión contra límite

- **WHEN** se mantiene dirección hacia el talud del campo en el Capítulo 2
- **THEN** el personaje permanece contra el límite sin atravesarlo mientras la entrada
  sigue activa

### Requirement: Guardado y carga real en memory card

El sistema SHALL guardar y recargar una partida real sobre la memory card del usuario sin
corromperla.

#### Scenario: Guardar en Modo Bonific.

- **WHEN** se guarda sobre una copia de la tarjeta y se valida con `mcformat.py check`
- **THEN** hay escrituras de página y bloques, la tarjeta sigue `RESULT: fine` y el
  archivo cambia de SHA-256/mtime

#### Scenario: Recargar desde Load Game

- **WHEN** se reinicia el proceso y se carga la entrada guardada desde `Load Game`
- **THEN** la lista muestra el tiempo/registro actualizado y la partida llega al menú de
  modos y al Prólogo

#### Scenario: Tarjeta dañada o flush

- **WHEN** se corre `scripts/test_memcard.py --game sword`
- **THEN** todos los casos de flush, ventana, Ctrl+Break, crash y ECC/FAT pasan

### Requirement: Selección de etapas y versión japonesa

El sistema SHALL recorrer las 24 entradas de `Selecc. etapa` y la versión japonesa con
evidencia determinista.

#### Scenario: Etapas desde el save 100 %

- **WHEN** se recorre `Modo Bonific. → Selecc. etapa` con el save 100 %
- **THEN** Capítulos 1–20 (con tres entradas de Capítulo 19), `Soldados de OZ!` y `Caín`
  llegan a gameplay con HUD, con `Normal` + Fiel/Galumn verificados por capturas

#### Scenario: Japón (`Oz`) en ventana y headless

- **WHEN** se corre `Oz` (`SLPM_660.33`) con `--ntsc` y memory card
- **THEN** el boot, el menú principal, el prólogo y la escena jugable responden a input y
  `work\oz-headless-play.json` valida gameplay headless sin `ee-live` ni `missing code`
