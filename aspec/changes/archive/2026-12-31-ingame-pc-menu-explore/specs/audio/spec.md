# Spec Delta: audio (ingame-pc-menu-explore)

## ADDED Requirements

### Requirement: Controles de volumen y mezcla en vivo sin alterar el estado del chip

El sistema SHALL proveer controles de audio aplicables en tiempo real desde el menú
in-game (volumen Master, Mute, silencio al perder foco, ganancia de entrada ADMA,
ganancia de voces SPU2, activación/nivel de reverb, audio time-stretch y beeps de
confirmación) sin modificar los ring buffers en RAM del SPU2 ni el reciclaje de voces.

#### Scenario: Ajuste de volumen y mute sin alterar SPU RAM ni producir clicks bruscos

- **WHEN** el jugador ajusta el volumen Master, ADMA o Voces entre `0 %` y `100 %`, o
  activa Mute / silencio al perder foco
- **THEN** la salida de audio refleja el cambio inmediatamente con transición suave, el
  volumen `0 %` o Mute entrega silencio exacto en el dispositivo de salida, y las
  escrituras a los ring buffers SPU2 (`write_rings`) y la envolvente de voces permanecen
  inalteradas

#### Scenario: Auditoría verificada de separación ADMA vs Voces

- **WHEN** se ejecuta la instrumentación `PS2_SPU2_MIX_AUDIT=1` en menú, diálogo de
  prólogo, combate, transición y FMV
- **THEN** el registro reporta los niveles reales aportados por ADMA (`render_input`),
  voces (`render_voice`) y reverb (`run_reverb`) para etiquetar con precisión los sliders
  del menú

### Requirement: Cambio en caliente del dispositivo de salida de audio

El sistema SHALL permitir enumerar los dispositivos de salida de audio reportados por
SDL2 y cambiar el dispositivo activo desde el menú in-game sin desincronizar el ritmo de
la emulación.

#### Scenario: Cambio de salida de audio durante gameplay

- **WHEN** el jugador selecciona otro dispositivo de salida disponible en el menú de Audio
- **THEN** `ps2run` reabre el dispositivo SDL2 seleccionado, el sonido continúa por la
  nueva salida y el reloj de pacing (`g_pipe`) se reengancha sin provocar aceleración ni
  cortes sostenidos (`audio ran dry`)
