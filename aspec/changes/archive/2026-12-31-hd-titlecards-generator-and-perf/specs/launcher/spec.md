# Delta Spec: launcher

## MODIFIED Requirements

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

#### Scenario: Preparación obligatoria intacta y textos bilingües

- **WHEN** el usuario ejecuta la preparación inicial desde su ISO o cambia el idioma entre
  EN y ES
- **THEN** `prepare` no genera tarjetas HD ni exige `span-ncnn-vulkan`/`ffmpeg`, y todas
  las etiquetas, estados y mensajes de progreso existen en inglés y español pasando las
  pruebas de catálogo i18n
