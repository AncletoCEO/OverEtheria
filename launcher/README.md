# OverEtheria launcher

Interfaz de escritorio para preparar y jugar **Sword of Etheria** recompilado con
`ps2-native-recomp`. Es código propio (MIT): no contiene ni descarga contenido del
juego. Pide tu ISO en el primer arranque y construye el juego **en tu equipo**.

## Qué hace

- **Primer arranque**: elegís tu ISO (PAL, `SLES_537.68`); el launcher comprueba el
  volumen ISO 9660 y `SYSTEM.CNF` antes de aceptarlo. Después construye el juego con
  `scripts/prepare-game.ps1` (parche del runtime + `setup.sh` + `port.sh`).
- **Video**: resolución interna 1×–6×, filtro de presentación (entero, bilineal o
  CAS), pantalla completa, 16:9 y formato PAL (50 Hz) o NTSC (60 Hz).
- **Controles**: tabla de las 26 acciones; «Cambiar» captura la próxima tecla o botón
  del mouse y escribe `keys.ini` del runtime.
- **Guardado**: memory card de 8 MB; si el archivo no existe, el juego la formatea al
  guardar. Podés abrir la carpeta o restablecer la tarjeta.

## Contenido extraído

«Preparar juego» extrae **todo el ISO** a `data/game/disc` (87 archivos, ~4,5 GB) y el
juego lee de esa carpeta: **el ISO sólo se necesita una vez**. El runtime lo soporta
con el parche de `patches/` (`--disc` acepta una carpeta). La extracción es reanudable
y deja `.extracted` como marcador; «Jugar» la usa automáticamente y, si no existe,
cae al ISO.

## Versiones soportadas

| Disco | Serial | Estado |
|---|---|---|
| PAL (`Sword of Etheria, The (Europe)`) | `SLES_537.68` | completo |
| PAL *undub* v1.0 | `SLES_537.68` | completo (mismo ejecutable) |
| Japón (`Oz`) | `SLPM_660.33` | ventana y headless hasta menú/prólogo/gameplay (291 unidades, 3 overlays); quedan HUD/etiqueta y fin de misión |
- **Jugar/Detener**: lanza `ps2run` con el ISO, la tarjeta, la resolución y el formato
  elegidos. El juego escribe su salida en `data/game.log` y en `games/<id>/logs`; el
  botón «Registro del juego» abre el más reciente, y si el juego se cierra al empezar el
  launcher lo avisa.

## Compilar

Necesita CMake ≥ 3.20, Ninja y un compilador C++20. SDL2 se reutiliza de
`tools/ps2-native-recomp/third_party/sdl2` si está; si no, se descarga y compila.
ImGui se descarga en la configuración.

```bash
cmake -S launcher -B build/launcher -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/launcher
build/launcher/bin/overetheria-launcher
```

Variante de consola (CI y pruebas sin ventana): `-DOE_CONSOLE=ON`.

### Línea de comandos

```bash
overetheria-launcher --version
overetheria-launcher --data-dir
overetheria-launcher --print-paths
overetheria-launcher --last-progress data/prepare.log
overetheria-launcher --check-iso "/ruta/Sword of Etheria.iso"   # 0 = reconocido
overetheria-launcher --prepare "/ruta/Sword of Etheria.iso" [--game <clon>]
overetheria-launcher --play
```

## Dónde guarda

`<carpeta del exe>/data` si se puede escribir (copia portable); si no,
`%APPDATA%/OverEtheria` (Windows) o `~/.local/share/OverEtheria` (Linux).

```
data/launcher.ini     ajustes y controles
data/memcard.ps2      memory card (partidas del juego)
data/quick/           keys.ini y savestates del runtime
data/prepare.log      salida de la preparación
```

## Estado

ISO + preparación + video + controles + tarjeta + lanzar funcionando. Video soporta
resolución interna 1×–6×, filtro de presentación (entero, bilineal o CAS), pantalla
completa, 16:9 y PAL/NTSC; el selector de ISO en Linux es propio (ImGui, sin `zenity`).
El progreso de preparación se refresca por frame y los errores muestran la última línea
útil del registro. `launcher.ini` persiste rutas, escala, filtro, video y controles
(`config_test` 26 PASS; `i18n_test` 110 claves; ctest 2/2 en Windows y WSL). El guardado
real y la recarga desde el save 100 % están verificados en el runtime; faltan el guardado
desde partida nueva/tutorial y el de `Oz`, y las pruebas visuales manuales del modal/fallo.
El flujo de instalación limpia (validar ISO → preparar → lanzar) está verificado por CLI
con el paquete limpio, el clon pineado y el toolchain, y con el smoke del harness
(`docs/analysis/10-validacion.md`).
