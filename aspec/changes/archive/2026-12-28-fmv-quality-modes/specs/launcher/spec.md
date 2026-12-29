## ADDED Requirements

### Requirement: Selector de modo FMV y generación opt-in del pack HD en el launcher

La pestaña Video del launcher SHALL exponer un selector de tres opciones (`Original`,
`Mejorado en tiempo real`, `Pack HD local` en ES; equivalentes en EN) persistido en
`launcher.ini` (`fmv_mode = none|realtime|hd`) y exportado como `PS2_FMV_MODE`. La generación
del pack HD SHALL ser una acción explícita e independiente del `prepare` obligatorio, mostrando
espacio/tiempo estimado y herramientas detectadas (`ffmpeg`, escalador/GPU), y nunca SHALL
almacenar vídeos generados dentro del repositorio.

#### Scenario: Persistencia y exportación al runtime

- **WHEN** el usuario selecciona `realtime` o `hd`, guarda/reinicia el launcher y lanza el juego
- **THEN** la selección persiste en `launcher.ini` y el proceso del juego recibe el valor
  correspondiente en `PS2_FMV_MODE`

#### Scenario: Preparación obligatoria sin bloqueo de IA

- **WHEN** el usuario ejecuta la preparación inicial del juego desde su ISO
- **THEN** el `prepare` no ejecuta Real-ESRGAN ni exige `ffmpeg` ni genera gigabytes de vídeos HD

#### Scenario: Estado y generación explícita del pack HD

- **WHEN** el usuario abre la opción de pack HD en el launcher
- **THEN** la interfaz muestra cuántos de los 61 FMVs tienen vídeo HD local, las herramientas
  detectadas y una advertencia de tiempo/espacio antes de iniciar cualquier procesamiento
