# Spec Delta: ingame-menu (ingame-pc-menu-explore)

## ADDED Requirements

### Requirement: Prototipos comparables de interfaz in-game (ImGui vs Overlay)

El sistema SHALL permitir evaluar en tiempo de ejecución dos arquitecturas de menú in-game
conectadas al mismo contrato de ajustes (`SettingsBridge`) —un prototipo basado en Dear
ImGui en el *present pass* (`PS2_MENU_UI=imgui`) y un prototipo liviano sobre el overlay
RGBA existente (`PS2_MENU_UI=overlay`)— pausando la emulación mientras el menú está
abierto y sin contaminar capturas de frames ni savestates.

#### Scenario: Apertura, navegación por gamepad y cierre sin fugas de entrada

- **WHEN** el jugador abre el menú in-game (`F1`, `Select + Start` o `Guide`) durante
  gameplay o menús
- **THEN** la emulación queda pausada, el menú responde a gamepad, teclado y mouse,
  ninguna entrada mientras el menú está abierto llega al juego, y al cerrar la emulación
  se reanuda sin saltos de tiempo ni audio estirado espurio

#### Scenario: Rendimiento sin penalización con menú cerrado

- **WHEN** cualquiera de los dos prototipos está compilado pero el menú permanece cerrado
- **THEN** el frame-time en gameplay no presenta regresión medible respecto a la línea
  base sin el menú extendido

#### Scenario: Soporte bilingüe y builds sin GPU

- **WHEN** se alterna el idioma entre inglés y español o se compila en modo headless /
  `PS2_NO_GPU`
- **THEN** el menú en ventana muestra etiquetas legibles en EN/ES (incluyendo acentos en
  los prototipos con fuente TTF) y las compilaciones headless/`PS2_NO_GPU` siguen
  compilando sin depender del backend gráfico de UI

### Requirement: Toggles de video en vivo y separación de ajustes que requieren reinicio

El menú in-game SHALL exponer en la pestaña de Video los controles soportados por el
runtime, aplicando de forma inmediata los ajustes compatibles en caliente y señalando
explícitamente aquellos que requieren reinicio.

#### Scenario: Cambios de video en vivo sin reiniciar

- **WHEN** el jugador modifica en el menú pantalla completa, filtro de presentación,
  widescreen `16:9`, modo de HUD (`safe`/`wide`), modo FMV (`none`/`realtime`/`hd`),
  `upscale2d`, texturas HD 2D, VSync/present mode o el OSD de FPS
- **THEN** el cambio se refleja inmediatamente al re-presentar o en el siguiente frame
  sin reiniciar el proceso y sin provocar cuelgues en menú, combate, titlecard ni FMV

#### Scenario: Cambios que requieren reinicio o evaluación experimental de escala

- **WHEN** el jugador cambia la región PAL/NTSC o la resolución interna (`1×–6×`, salvo
  que el spike en caliente se valide estable)
- **THEN** el menú guarda el nuevo valor en la configuración compartida e indica con
  claridad que se aplicará al reiniciar (ofreciendo acción directa si está habilitada)

### Requirement: Configuración unificada entre launcher y menú in-game

El sistema SHALL permitir compartir un mismo archivo de configuración (`launcher.ini` vía
`--config`) entre el launcher y `ps2run`, reservando las variables de entorno como
override explícito de línea de comandos o diagnóstico.

#### Scenario: Persistencia bidireccional de ajustes

- **WHEN** el jugador cambia opciones de video, audio, controles o idioma desde el menú
  in-game en una sesión iniciada por el launcher
- **THEN** los cambios se escriben de forma atómica en el archivo de configuración
  compartido, no quedan bloqueados por variables de entorno internas del launcher, y el
  launcher refleja los mismos valores al reabrirse
