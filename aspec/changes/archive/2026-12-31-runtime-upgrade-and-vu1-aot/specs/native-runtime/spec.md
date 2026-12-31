# Delta Spec: native-runtime

## ADDED Requirements

### Requirement: Precompilación AOT de microprogramas VU1 desde el ELF del usuario

El pipeline de preparación (`prepare-game.{ps1,sh}`) SHALL extraer y registrar AOT los
microprogramas VU1 presentes en el ELF del juego (`SLES_537.68`) mediante
`scripts/register-vu1.py` antes de compilar `ps2run`, usando un marcador versionado
`vu1/.registered`, para eliminar las ráfagas de compilación en vivo (`vu-live`) y la
ejecución interpretada de VU1 durante el primer gameplay en instalaciones limpias.

#### Scenario: Instalación nueva sin compilaciones `vu-live` en combate

- **WHEN** un usuario ejecuta `prepare-game` sobre su ISO por primera vez y luego entra en
  combate en los capítulos validados
- **THEN** `ps2run` registra estáticamente los microprogramas VU1 extraídos del ELF y el
  combate corre sin disparar compilaciones en vivo de `vu-live` ni caídas súbitas por el
  intérprete VU1

### Requirement: Registro AOT de overlays `MWo` e idempotencia al actualizar

`prepare-game.{ps1,sh}` SHALL versionar el marcador `overlays/.registered` (p. ej.
`v2-all-mwo-24`) y grabar el hash SHA-256 de `patches/ps2-native-recomp-sword.patch` en
`build/native-<id>/.patch-hash`, de modo que instalaciones creadas con versiones anteriores
al registro completo de los 24 overlays `MWo` actualicen sus overlays automáticamente al
re-preparar sin volver a extraer el ISO completo.

#### Scenario: Actualización desde una instalación vieja con sólo `menu.bin`

- **WHEN** un usuario que preparó el juego en `v0.1.10`–`v1.0.0` (con `overlays/.registered`
  vacío y sólo los `.bin` del menú) re-ejecuta `prepare-game`
- **THEN** el script detecta el marcador desactualizado, registra los 24/24 overlays `MWo`
  con `register-overlay.py --all`, recompila `ps2run` sin re-extraer `data/game/disc` y
  actualiza `.patch-hash`
