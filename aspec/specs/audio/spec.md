# Spec: audio

## Purpose

Audio del SPU2: reproducción sostenida de efectos de sonido y reciclaje de voces.

## Requirements

### Requirement: Efectos de sonido sostenidos

El sistema SHALL reproducir los efectos de sonido (botones, voces, ataques y pasos) de
forma sostenida durante el prólogo, el tutorial y el gameplay, sin que dejen de sonar tras
un número de disparos.

#### Scenario: Prólogo y tutorial completos

- **WHEN** el jugador avanza el prólogo y el tutorial de la primera misión
- **THEN** cada efecto se escucha en el momento en que el juego lo dispara, hasta el final
  de la secuencia

#### Scenario: Efectos de un solo disparo

- **WHEN** el juego dispara más efectos de un solo uso que voces tiene el chip
- **THEN** las voces ya terminadas se reutilizan y los efectos nuevos se siguen oyendo

### Requirement: Reciclaje de voces al terminar el release

El sistema SHALL liberar una voz cuando su envolvente de release alcanza el piso, y SHALL
reflejar ese fin en el estado que lee el driver del juego.

#### Scenario: Release exponencial

- **WHEN** una voz con release exponencial baja hasta el nivel mínimo audible
- **THEN** la envolvente llega a 0, la voz pasa a apagada y su bit de fin queda disponible
  para el driver

#### Scenario: Reutilización del slot

- **WHEN** el driver vuelve a disparar `KON` sobre un slot liberado
- **THEN** la voz arranca desde el ataque con el sample nuevo, sin heredar el estado de la
  voz anterior

### Requirement: Independencia entre música y efectos

El sistema SHALL mantener la reproducción de música por stream ADMA aunque las voces de
efectos estén agotadas o atascadas.

#### Scenario: Voces agotadas

- **WHEN** todas las voces están ocupadas
- **THEN** la música sigue sonando sin cortes y sin cambiar de volumen

### Requirement: Sin ruido residual

El sistema SHALL dejar el silencio cuando no hay ninguna voz activa y la reverb está
apagada, sin ruido de fondo atribuible a voces atascadas.

#### Scenario: Sin voces activas

- **WHEN** no hay voces en ataque, decay, sustain ni release y la reverb está desactivada
- **THEN** la salida del chip queda en silencio

### Requirement: Estado de voces observable

El sistema SHALL exponer el estado de las voces (fase, nivel de envolvente, fin, `SSA` y
pitch) bajo una opción de diagnóstico, sin afectar la corrida normal.

#### Scenario: Captura de una regresión

- **WHEN** se ejecuta con la opción de diagnóstico de voces activa
- **THEN** el log muestra el estado periódico de las 24 voces de cada core, suficiente para
  distinguir voces agotadas, atascadas o que nunca arrancaron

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
