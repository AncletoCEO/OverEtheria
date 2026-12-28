# Spec: launcher

## ADDED Requirements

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
