# Delta Spec: launcher

## ADDED Requirements

### Requirement: Detección de parche de runtime desactualizado en el launcher

El launcher SHALL comparar el archivo `build/native-<id>/.patch-hash` del runtime instalado
contra el SHA-256 actual de `patches/ps2-native-recomp-sword.patch` y, cuando difieran o
falte `.patch-hash`, mostrar en la pestaña Juego un aviso bilingüe (EN/ES) con el botón
**Update runtime** / **Actualizar runtime** para aplicar las mejoras del runtime sin
bloquear el inicio del juego ni re-extraer el ISO.

#### Scenario: Usuario actualiza el launcher a una versión con nuevo parche del runtime

- **WHEN** el usuario abre una versión nueva del launcher sobre un `ps2run` compilado con un
  parche anterior
- **THEN** la pestaña Juego avisa que hay una actualización del runtime disponible y ofrece
  **Update runtime** / **Actualizar runtime**, que al completarse actualiza `.patch-hash` y
  limpia el aviso
