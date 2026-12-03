# Spec: audio

> Capacidad nueva: el audio del juego se mantiene completo durante el prólogo, el tutorial
> y el gameplay. Los efectos (voces ADPCM del SPU2) y la música (stream ADMA) siguen
> caminos independientes y ninguno agota al otro.

## ADDED Requirements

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
