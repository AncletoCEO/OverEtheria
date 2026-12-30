# Delta Spec: launcher

## ADDED Requirements

### Requirement: Opción opt-in de texturas 2D HD (`hd-textures`) en el launcher

La pestaña Video del launcher SHALL exponer un control opt-in (`HD 2D textures (titlecards)`
en EN; `Texturas 2D HD (tarjetas)` en ES) desactivado por defecto, persistido en
`launcher.ini` (`hd_textures = 0|1`) y exportado al runtime como `PS2_HD_TEXTURES=1` junto
a `PS2_HD_TEXTURES_DIR=<data_dir>/hd-textures`, mostrando la cantidad de archivos `.png`
detectados y un botón para abrir (creándola si no existe) la carpeta `hd-textures`.

#### Scenario: Persistencia y exportación al runtime

- **WHEN** el usuario activa las texturas 2D HD en la pestaña Video, reinicia el launcher y
  lanza el juego
- **THEN** `launcher.ini` conserva `hd_textures = 1` y el runtime recibe `PS2_HD_TEXTURES=1`
  y `PS2_HD_TEXTURES_DIR` apuntando a la carpeta de datos local del usuario

#### Scenario: Carpeta inexistente y textos bilingües

- **WHEN** el usuario pulsa el botón para abrir la carpeta `hd-textures` o cambia el idioma
  del launcher entre EN y ES
- **THEN** la carpeta se crea automáticamente antes de abrir el explorador de archivos (sin
  error de ruta inexistente) y todas las etiquetas y ayudas se muestran completas en ambos
  idiomas, pasando las pruebas de catálogo i18n
