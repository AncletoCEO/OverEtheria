# Tasks: Upscale interno y widescreen nativo (Hor+) sin distorsión

## Fase 0 — Re-verificación y línea base

- [ ] Medir el estado actual: capturas en 4:3 y 16:9 (estirado) de una escena con
      objetos circulares, HUD y un FMV; guardar fps y resolución de ventana.
- [ ] Confirmar cómo aplica hoy el launcher `--widescreen` y `PS2_SCALE` en el runtime.
- [ ] Documentar la línea base en `docs/analysis/07-runtime-nativo.md`.

**Gate**: capturas 4:3/16:9 actuales archivadas con fps y resolución.

## Fase 1 — Auditoría de FOV y parches

- [ ] Localizar en `SLES_537.68` y `SLPM_660.33` las constantes/instrucciones de la
      matriz de proyección (aspect, `lui`/`lwc1`/`mtc1`).
- [ ] Cruzar con los cheats de widescreen de PCSX2 como referencia.
- [ ] Elegir el mecanismo: `.pnach`/toggles del runtime o hook de cámara.
- [ ] Dejar las direcciones en un archivo de parches por versión (EU/JP).

**Gate**: un parche aplicado cambia el FOV sin tocar nada más.

## Fase 2 — Hor+ y frustum

- [ ] Aplicar Hor+ (`(16/9)/(4/3)` y 21:9 si aplica) en `main` y en una misión.
- [ ] Ampliar los planos laterales de culling.
- [ ] Verificar proporciones 1:1 de la geometría y ausencia de pop-in en los bordes.

**Gate**: capturas 4:3 vs 16:9 con la misma cámara y objetos circulares sin deformar.

## Fase 3 — HUD 4:3 y FMV

- [ ] Componer la capa 2D en un área segura 4:3 centrada.
- [ ] Reproducir `.PSS` en 4:3 con pillarbox.
- [ ] Verificar retratos, textos, barras y diálogos sin estiramiento.

**Gate**: HUD y FMV con proporciones originales en 16:9.

## Fase 4 — Escalado interno GS

- [ ] Soportar multiplicadores 1×–6× en el rasterizador.
- [ ] Corregir *half-pixel offset* y costuras de textura.
- [ ] Añadir filtro de presentación: entero, bilineal y nitidez (CAS).
- [ ] Medir fps por multiplicador y documentar el recomendado.

**Gate**: 3× a 1080p sin costuras visibles y con fps jugables.

## Fase 5 — Launcher y persistencia

- [x] Pestaña «Video» con resolución interna (1×/2×/3×), aspecto (4:3/16:9) y filtro de
      presentación (los seis «looks» de F2). El modo de HUD NO entra todavía: ver
      «Bloqueado» abajo.
- [x] Persistir en `launcher.ini` y pasar los argumentos/entorno a `ps2run`
      (`PS2_SCALE`, `PS2_LOOK`, `--widescreen`).
- [x] Verificar que reiniciar el launcher conserva los ajustes
      (`launcher/tests/config_test.cpp`, `ctest` en verde).

**Gate**: los ajustes se eligen desde la UI y sobreviven al reinicio. ✔ para resolución,
aspecto, look, pantalla completa y formato de video.

## Bloqueado (medido 2026-12-03)

- **HUD 2D en área segura 4:3 (fase 3)**: no se puede hacer en la presentación. La capa
  2D y la 3D comparten un único framebuffer del GS; pillarizar sólo el HUD exige tocar
  la proyección 2D del juego (EE), no el blit. La tarea de la fase 5 que pedía «modo de
  HUD» queda fuera de alcance hasta resolver la fase 3.
- **Hor+ FOV (fases 1–2)**: falta localizar las constantes de la matriz de proyección en
  `SLES_537.68`/`SLPM_660.33` (Ghidra). Sin eso el 16:9 sigue estirando: medido, el
  recuadro del diálogo sale con esquinas elípticas (ver `docs/analysis/07-runtime-nativo.md`,
  «Video: qué honra hoy el runtime»).
- **Escala 4×–6× (fase 4)**: `g_scale` está acotado a 1..3 en el runtime; subirlo es
  cambio de runtime (parche + rebuild), no de launcher.

## Fuera de alcance por decisión (2026-12-03)

- **21:9**: no se implementa. 16:9 alcanza y el runtime sólo conoce 4:3/16:9
  (`--widescreen` es booleano). Coincide con el proposal, que ya lo dejaba fuera como
  requisito bloqueante, y con el scenario «21:9 opcional» del spec, que permite dejarlo
  deshabilitado. El launcher expone sólo 4:3 y 16:9.


## Fase 6 — Documentación y cierre

- [ ] Documentar el pipeline y las mediciones con capturas.
- [ ] Sincronizar el spec y archivar el change.
