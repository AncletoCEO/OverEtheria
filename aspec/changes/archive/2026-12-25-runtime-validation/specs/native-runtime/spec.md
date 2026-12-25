# Spec: native-runtime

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
