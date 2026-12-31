# Spec: launcher

> Capacidad: una aplicación de escritorio que prepara y lanza el juego con el ISO
> del usuario, sin que éste edite archivos ni recuerde argumentos.

## Requirements

### Requirement: Primer arranque con ISO del usuario

El launcher SHALL pedir el ISO en el primer arranque, comprobar que es la copia
esperada y preparar el juego desde él, sin incluir ni descargar contenido del juego.

#### Scenario: ISO válido

- **WHEN** el usuario elige un ISO cuyo `SYSTEM.CNF` nombra `SLES_537.68`
- **THEN** el launcher lo marca como reconocido, habilita la preparación y ejecuta
  `scripts/prepare-game` con esa ruta

#### Scenario: ISO de otro juego

- **WHEN** el ISO no contiene `SYSTEM.CNF` o nombra otro serial
- **THEN** el launcher muestra el motivo y no habilita la preparación

#### Scenario: Juego ya construido

- **WHEN** `build/native-sword/ps2run` existe en la carpeta del runtime
- **THEN** el launcher habilita «Jugar» sin repetir la preparación

### Requirement: Ajustes de video y controles

El launcher SHALL exponer resolución interna, pantalla completa, 16:9, formato de video
(PAL 50 Hz o NTSC 60 Hz) y la asignación de controles, y SHALL aplicarlos al lanzar.

#### Scenario: NTSC 60 Hz

- **WHEN** el usuario elige NTSC
- **THEN** el juego se lanza con `--ntsc` y el runtime informa 60 Hz

#### Scenario: Cambiar una tecla

- **WHEN** el usuario pulsa «Cambiar» en una acción y luego una tecla
- **THEN** esa acción queda con la tecla nueva y `keys.ini` la conserva para el juego

### Requirement: Contenido extraído (el ISO se usa una sola vez)

El launcher SHALL extraer el contenido del ISO a una carpeta y SHALL lanzar el juego
desde esa carpeta, de modo que el ISO no haga falta después de preparar.

#### Scenario: Jugar sin el ISO

- **WHEN** la preparación terminó y el marcador `.extracted` existe
- **THEN** el juego se lanza con `--disc <carpeta>` y funciona sin el ISO

#### Scenario: Varias versiones

- **WHEN** el ISO es PAL (`SLES_537.68`) o japonés (`SLPM_660.33`)
- **THEN** el launcher reconoce el serial y construye el juego con el identificador
  correspondiente (`sword` u `oz`)

### Requirement: Memory card

El launcher SHALL lanzar el juego con una memory card de 8 MB en la carpeta de datos y
SHALL permitir abrir su carpeta o restablecerla.

#### Scenario: Primera partida

- **WHEN** no existe el archivo de la tarjeta
- **THEN** el juego se lanza igualmente y la formatea al guardar

### Requirement: Preparación observable

El launcher SHALL mostrar el progreso y el resultado de la preparación, y SHALL
distinguir éxito de fallo.

#### Scenario: Preparación fallida

- **WHEN** el script de preparación termina con error
- **THEN** el launcher lo informa y deja el registro visible

### Requirement: Verificación en CI

El repositorio SHALL compilar el launcher en CI y SHALL fallar si se versiona contenido
del juego.

#### Scenario: Contenido versionado

- **WHEN** un commit incluye un ISO, ELF, `.bin`, `.pss`, C++ generado o C decompilado
- **THEN** el job de CI falla nombrando los archivos

### Requirement: Opción de upscale de FMV y HUD en el launcher

El launcher SHALL exponer en la pestaña Video una opción persistente para activar o
desactivar el upscale en ejecución de FMV y HUD 2D, SHALL mostrarla en inglés y español y
SHALL pasarla al runtime al lanzar sin añadir argumentos de línea de comandos.

#### Scenario: Activación y persistencia

- **WHEN** el usuario marca la opción de upscale de FMV/HUD en la pestaña Video y reinicia
  el launcher
- **THEN** la opción sigue marcada, `launcher.ini` conserva `upscale2d = 1` y al lanzar el
  runtime recibe `PS2_UPSCALE2D=1`

#### Scenario: Apagado por defecto

- **WHEN** no existe la opción en `launcher.ini` o está en `upscale2d = 0`
- **THEN** el launcher no activa `PS2_UPSCALE2D` (o lo pasa como 0) y el runtime conserva
  la salida de la línea base

#### Scenario: Textos en ambos idiomas

- **WHEN** se cambia el idioma del launcher entre inglés y español
- **THEN** la etiqueta y el texto de ayuda de la opción se muestran completos en el idioma
  activo y las pruebas de catálogo i18n pasan

#### Scenario: Ajustes existentes intactos

- **WHEN** el usuario cambia la resolución interna, el filtro de presentación, el 16:9 o
  el modo de HUD
- **THEN** esos ajustes siguen funcionando y persistiéndose igual, y el nuevo upscale 2D
  no los modifica automáticamente

### Requirement: Selector de modo FMV y estado del pack HD en el launcher

La pestaña Video del launcher SHALL exponer un selector de tres opciones (`None (original)`,
`Realtime (deblock + FSR)`, `HD pack (opt-in)` en EN; equivalentes en ES) persistido en
`launcher.ini` (`fmv_mode = none|realtime|hd`) y exportado como `PS2_FMV_MODE` (más
`PS2_HD_MOVIES_DIR` en modo `hd`). La generación del pack HD (`scripts/upscale-fmv.py`) SHALL ser
una acción explícita e independiente del `prepare` obligatorio y nunca SHALL almacenar vídeos
generados dentro del repositorio.

#### Scenario: Persistencia y exportación al runtime

- **WHEN** el usuario selecciona `realtime` o `hd`, guarda/reinicia el launcher y lanza el juego
- **THEN** la selección persiste en `launcher.ini` y el proceso del juego recibe el valor
  correspondiente en `PS2_FMV_MODE`

#### Scenario: Preparación obligatoria sin bloqueo de IA

- **WHEN** el usuario ejecuta la preparación inicial del juego desde su ISO
- **THEN** el `prepare` no ejecuta Real-ESRGAN ni exige `ffmpeg` ni genera vídeos HD

#### Scenario: Estado del pack HD en la interfaz

- **WHEN** el usuario selecciona el modo `hd` en la pestaña Video
- **THEN** la interfaz muestra cuántos vídeos HD locales se detectaron en la carpeta de datos
  (o aviso de tiempo/espacio si aún no existen) y un botón para abrir dicha carpeta

### Requirement: Opción opt-in de texturas 2D HD (`hd-textures`) en el launcher

La pestaña Video del launcher SHALL exponer un control opt-in (`HD 2D textures (titlecards)`
en EN; `Texturas 2D HD (tarjetas)` en ES) desactivado por defecto, persistido en
`launcher.ini` (`hd_textures = 0|1`) y exportado al runtime como `PS2_HD_TEXTURES=1` junto
a `PS2_HD_TEXTURES_DIR=<data_dir>/hd-textures`, mostrando la cantidad de archivos
`<hash16>*.png` detectados en el nivel raíz, un botón para abrir (creándola si no existe)
la carpeta `hd-textures` y un botón opt-in **Generate HD titlecards** / **Generar tarjetas HD**
con progreso en vivo que ejecuta `scripts/upscale-textures.py --disc` fuera del `prepare`
obligatorio.

#### Scenario: Generación en un clic de tarjetas HD desde el launcher

- **WHEN** el usuario pulsa **Generate HD titlecards** / **Generar tarjetas HD** con el
  disco ya preparado
- **THEN** el launcher ejecuta `scripts/upscale-textures.py --disc` en segundo plano con
  progreso visible y log en `<data_dir>/hd-textures.log`, sin bloquear la UI ni escribir
  dentro del repositorio, y al completar actualiza el contador de PNGs detectados

#### Scenario: Carpeta inexistente, preparación obligatoria intacta y textos bilingües

- **WHEN** el usuario pulsa el botón para abrir la carpeta `hd-textures`, ejecuta `prepare`
  inicial desde su ISO o cambia el idioma del launcher entre EN y ES
- **THEN** la carpeta se crea automáticamente antes de abrir el explorador de archivos (sin
  error de ruta inexistente), `prepare` no genera tarjetas HD ni exige `span-ncnn-vulkan`/`ffmpeg`,
  y todas las etiquetas, estados y mensajes existen en ambos idiomas pasando las pruebas de
  catálogo i18n

### Requirement: Detección de parche de runtime desactualizado en el launcher

El launcher SHALL comparar el archivo `build/native-<id>/.patch-hash` del runtime instalado
contra el SHA-256 actual de `patches/ps2-native-recomp-sword.patch` y, cuando difieran o
falte `.patch-hash`, mostrar en la pestaña Juego un aviso bilingüe (EN/ES) con el botón
**Update runtime** / **Actualizar runtime** para aplicar las mejoras del runtime sin
bloquear el inicio del juego ni re-extraer el ISO.

#### Scenario: Usuario actualiza el launcher a una versión con nuevo parche del runtime

- **WHEN** el usuario abre una versión nueva del launcher sobre un `ps2run` compilado con un
  parche anterior
- **THEN** la pestaña Juego avisa que hay una actualización del runtime disponible y ofrece
  **Update runtime** / **Actualizar runtime**, que al completarse actualiza `.patch-hash` y
  limpia el aviso
