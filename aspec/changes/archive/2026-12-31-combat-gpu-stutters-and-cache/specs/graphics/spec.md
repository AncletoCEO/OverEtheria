# Delta Spec: graphics

## ADDED Requirements

### Requirement: Prevención de partición mid-frame y deduplicación de decodificación GPU en combate 3D

El backend GPU (`gpu.cpp`) SHALL evitar particiones innecesarias de submits a mitad de
cuadro por envolvimiento de `g_cache_ring` y SHALL reutilizar decodificaciones de texturas
(`kDecode`) válidas entre batches consecutivos del mismo submit cuando ni las páginas de la
textura ni su CLUT hayan sido modificadas, preservando paridad exacta de píxeles en 3D,
glow, HUD, FMV y tarjetas de capítulo.

#### Scenario: Ráfaga de texturas y efectos en combate 3D sin submits mid-frame innecesarios

- **WHEN** el juego ejecuta combate 3D intenso con múltiples enemigos, partículas y pases
  de glow a `PS2_SCALE` `1×`, `3×` o `6×`
- **THEN** los submits GPU por cuadro se mantienen sin cortes innecesarios por
  `g_cache_ring`, disminuyen los dispatches redundantes de `kDecode` y mejoran `p95` y el
  conteo de hitches manteniendo salida visual idéntica bit a bit
