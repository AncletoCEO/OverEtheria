# Spec: runtime-testing

> Capacidad nueva: validación reproducible y automatizable del runtime y del juego, sin
> versionar contenido del juego y reutilizando el harness del tool pineado.

## ADDED Requirements

### Requirement: Pruebas unitarias del código propio

El sistema SHALL probar el código que el repo modifica en el runtime (envolvente SPU2,
modo carpeta del disco y pool de descriptores) mediante tests compilados contra el
clon parcheado.

#### Scenario: Release exponencial

- **WHEN** se ejecuta `ps2spu2test` con el fix aplicado
- **THEN** todas las tasas exponenciales llegan a nivel 0, la voz pasa a `kOff` y el slot
  puede reutilizarse; sin el fix el mismo test falla

#### Scenario: Curva audible intacta

- **WHEN** la envolvente está por encima del piso
- **THEN** el paso de release coincide con la fórmula original

#### Scenario: Modo carpeta

- **WHEN** el juego pide un sector que cae dentro de un archivo del disco extraído
- **THEN** la lectura devuelve los bytes correctos, y las lecturas que pasan el final se
  rellenan con ceros

#### Scenario: Descriptores acotados

- **WHEN** el pool LRU está activo y el juego pide un archivo desalojado
- **THEN** nunca hay más de 8 `FILE*` abiertos y la reapertura devuelve los datos

### Requirement: Importación de memory cards PSU

El sistema SHALL convertir un archivo `.psu` de una partida del usuario en una memory
card `.ps2` formateada, conservando nombres, modos, fechas y datos.

#### Scenario: Roundtrip sintético

- **WHEN** se importa un PSU sintético
- **THEN** `mcformat.py check` acepta la tarjeta resultante (ECC y sistema de archivos)

#### Scenario: Save real del usuario

- **WHEN** se importa el save al 100 % desde `work/`
- **THEN** la tarjeta valida, el juego ofrece `Load Game` y carga la partida

#### Scenario: Sin contenido en git

- **WHEN** se ejecuta `git status --short` tras importar y correr
- **THEN** no aparecen `.psu`, `.ps2`, `.iso`, `.bin`, capturas ni WAV

### Requirement: Escenarios deterministas

El sistema SHALL ejecutar escenarios por frames con reloj fijo, entradas por frame y
estado guardable/cargable, sin esperas de pared.

#### Scenario: Corrida headless reproducible

- **WHEN** se ejecuta un escenario dos veces con el mismo `--rtc`, entradas y estado
- **THEN** el resultado (PASS/FAIL, métricas y salvaguardado) coincide

#### Scenario: Detección de fallo de código o flujo

- **WHEN** la corrida emite `missing code`, un `[ee] halted` inesperado o un fps por
  debajo del umbral
- **THEN** el escenario termina con FAIL y nombra la causa

#### Scenario: Regresión por replay

- **WHEN** se reproduce una sesión grabada con `replay.py`
- **THEN** el código de salida indica si el juego siguió el mismo camino

### Requirement: Métricas visuales y de audio verificables

El sistema SHALL medir frames y audio con métricas numéricas y umbrales documentados.

#### Scenario: Regresión visual

- **WHEN** una escena se renderiza con un cambio de video
- **THEN** las métricas (resolución, píxeles no vacíos, proporción/HUD, SSIM) se comparan
  contra la referencia y el umbral decide

#### Scenario: Regresión de audio

- **WHEN** se comparan WAV antes y después de un cambio de audio
- **THEN** las métricas de RMS/bandas y duración se registran y el umbral decide

#### Scenario: Evidencia sin imágenes

- **WHEN** se publica el resultado de una medición
- **THEN** a git solo van métricas JSON y comandos; las imágenes y WAV quedan en `work/`

### Requirement: CI sin contenido del juego

El sistema SHALL ejecutar en CI público solo pruebas con fixtures sintéticos.

#### Scenario: Job de runtime

- **WHEN** se ejecuta el workflow `runtime.yml`
- **THEN** compila y corre tests unitarios, tests Python, `mcformat.py --selftest` y
  autotests sintéticos sin descargar ni contener datos del juego

#### Scenario: Escenarios locales

- **WHEN** un escenario necesita ISO o save del usuario
- **THEN** se documenta como opt-in local con su comando, y el CI no falla por ausencia

## MODIFIED Requirements

### Requirement: Traducción en runtime

El runtime SHALL mantener la traducción en vivo (`[ee-live]`/`[vu-live]`) en escritorio
pero SHALL poder ejecutarse sin compilador en runtime cuando el target no lo tenga.

#### Scenario: Ejecución sin compilador

- **WHEN** se corre con la traducción en vivo desactivada y el paquete AOT completo
- **THEN** el recorrido menú → cutscene → misión no emite `missing code`

### Requirement: Contenido del juego fuera del repo

El sistema SHALL mantener fuera de git y de los artefactos públicos el ISO, ELF, `.BIN`,
`.PSS`, memory cards, `.psu`, savestates, capturas, WAV y código generado.

#### Scenario: Revisión previa al commit

- **WHEN** se ejecuta `git status --short` tras correr el harness
- **THEN** no aparecen archivos de contenido del juego ni derivados
