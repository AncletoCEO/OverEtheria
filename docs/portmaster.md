# Handheld ARM64 / BananaOS / PortMaster port (paused)

> **Status: paused / archived on 2026-12-26.** The PortMaster packaging, launcher and
> tests were removed from the working tree to keep the repo focused on the x86-64
> platforms. This document keeps the knowledge and the previous launcher so the port can
> be resumed later without losing measurements or gotchas.
>
> - Archived change: [`aspec/changes/archive/2026-12-26-handheld-portmaster/`](../aspec/changes/archive/2026-12-26-handheld-portmaster/)
>   (proposal, tasks, spec; archived without syncing the main specs).
> - The port remains installed on the development **Anbernic RG DS** (`192.168.0.239`):
>   `/data/roms/ports/OverEtheria.sh` and `/data/roms/ports/overetheria/` (binary,
>   extracted disc, 100% memory card, metadata, logs). Device state is outside git.
> - The neutral AOT packager was kept: `scripts/prepare-aot.py` (shared with the Vita
>   plan) and its tests in `tests/python/test_prepare_aot.py`.
> - The runtime patch retains the general/runtime improvements added during the work
>   (`PS2_NO_GPU`, descriptor LRU pool, GPU GL fallback, GPU backpressure/timestamps
>   knobs, `PS2_SCREEN_DUMP`); see "Runtime patch" below.

## Target hardware and environment

| Item | Value |
|---|---|
| Console | Anbernic RG DS (non-plus, RK3568, 4× Cortex-A55, 3 GB RAM, no swap) |
| CFW / kernel | BananaOS 0.8.1, kernel `7.2.7-banana`, glibc 2.41 |
| Display / input | 640×480 top panel `DSI-2`, SDL2 2.32.0 KMSDRM, retrogame gamepad, ALSA |
| GPU | Mali-G52 r1; Panfrost GLES 3.1 (Mesa 25.0.7) by default; EasyPSP 0.0.5 provides `mali_kbase.ko`, `libMaliVulkan.so.1`, `libvulkan.so.1`, `mali.json` |
| Access during work | `ssh root@192.168.0.239`; Dropbear reads `/data/banana/ssh/authorized_keys` at boot; ksmbd SMB share blocks the literal filename `authorized_keys` (workaround: upload as `AUTHORIZED_KEYS`/SFTP and reboot). Copy disc data with `scp` + MD5, not interrupted SMB |
| Device paths | `/data/roms/ports/OverEtheria.sh`, `/data/roms/ports/overetheria/` |
| PortMaster | `2026.12.16-1557` in `/data/roms/ports/PortMaster`; launch via Ports shelf (`run-port`) |

## What worked and what was measured

Both CPU raster and GPU compute backends booted the game in the video menu on the real
RG DS and rendered frames matching the CPU reference (headless frame 500: max diff 1,
0 pixels >2, PSNR 99.3 dB; screen frame: max diff 2, PSNR 76.0 dB).

| Measurement | GPU (`wgpu` compute on EasyPSP Mali Vulkan) | CPU raster reference |
|---|---:|---:|
| Headless 600 frames, `PS2_GPU_TIMESTAMPS=0`, `PS2_GPU_SYNC_FRAMES=2` | **36 s** (~16.7 fps incl. boot), RSS flat **189,412 kB**, 9 shaders in 3.46 s, 0 faults | 64 s (~9.4 fps), RSS 34,460 kB |
| `run-port` + SDL KMSDRM + threads, 45 s | **663 frames** (~16.3 fps wall; typical frame ~72 ms → **~14 fps**; 22 capture spikes >150 ms), RSS flat **270,848 kB**, 0 watchdog/faults | 1000 frames in 124 s (~8.1 fps), 208 audio drys |
| Gameplay state `state-play` (frame 19900→19990, 90 frames) | **37 s** (~2.4 fps wall / ~2.7 fps emulation), RSS peak **356,412 kB** → 225 MB stable, 0 faults; captured frame 19960 correct (3D arena with HUD/enemies) | 60 frames in 61 s (~1.0 fps) |
| GPU profile, 3 gameplay frames (timestamp queries) | raster **40.41 ms** (~13.5 ms/frame), decode 1.41 ms, upload 0.24 ms, snapshot 0.21 ms; remainder ~370 ms/frame is CPU GS/emulation | — |
| `wgpu` GLES on Panfrost (fallback experiment) | works (Mali-G52 r1 Panfrost, OpenGL ES 3.1) but slower: 300 frames in 50 s (~6.7 fps) | — |

**Verdict:** the port was functional on the device but **not playable at full speed**
(~14 fps menu, ~2.7 fps gameplay); cutscene and physical input were not validated. The
GPU raster is no longer the gameplay bottleneck: the CPU-side GS/emulation path is
(~370 ms/frame in the measured scene with many GIF tags/geometry). Candidate next steps
if resumed:

1. Compile generated game/VU code with `-O2`/`-O3` (the bring-up build used `-O1`).
2. Optimize CPU-side GS batching/decode (`runtime/src/gs/gpu/gpu.cpp`, GIF tag walking)
   or consider a native GLES renderer (the Celosia / SotC approach) instead of emulating
   the GS through compute shaders.
3. Validate cutscene, physical controls and quick menu on hardware; test `PS2_SCALE`
   and filters only if there is headroom.

## Build recipe (as previously used)

- **Toolchain:** Zig 0.15.1 (`zig c++`/`zig cc`) targeting `aarch64-linux-gnu.2.41`,
  `-mcpu=cortex_a55`, `-ffp-contract=off`; CMake 4.4.5 + Ninja; `llvm-ar`/`llvm-ranlib`
  from `tools/llvm-mingw/bin`; `CMAKE_LINK_DEPENDS_USE_LINKER=OFF` (Zig rejects
  `--dependency-file`); `-Wno-error=date-time`; UBSan disabled; `SDL2` headers from
  `third_party/sdl2/include` and the device `libSDL2-2.0.so.0` at link time.
- **Runtime:** `ps2runtime.a` with `-O2 -DNDEBUG`; game code with `-O1 -DNDEBUG` and
  `-DPS2_GPU` only on the host target via `PS2_RUNTIME_LIB` (do not recompile the ~478
  generated units when enabling GPU). CPU-only bring-up used `PS2_NO_GPU=ON`:
  `ps2run` 491,734,376 B → stripped `overetheria.aarch64` 80,202,016 B.
- **GPU binary:** `wgpu-native` v29.0.1.1 `wgpu-linux-aarch64-release.zip` statically
  linked; `ps2run` 504,911,088 B → stripped 86,766,856 B (latest build with diagnostics/
  backpressure). Runtime deps: `libSDL2-2.0.so.0`, `libm.so.6`, `libc.so.6`; wgpu `.so`
  requires glibc ≤2.28.
- **AOT:** `scripts/prepare-aot.py` extracts the 24 non-empty `MWo` modules from
  `OL.BIN`, their entries and VU1 programs (mission98 excluded). Previously generated in
  `work/handheld-build/` (`generated-aot`, `overlays-aot`, `entries-aot.txt`). Runtime
  needs `PS2_EE_LIVE=0` / `PS2_VU_LIVE=0` (fully AOT; no compiler on device).
- **Launcher layout:** `/data/roms/ports/OverEtheria.sh` plus
  `/data/roms/ports/overetheria/` containing `overetheria.aarch64`, `overetheria.zip`
  metadata (`port.json`), `gameinfo.xml`, `icon.png`, `screenshot.png`, `README.md`,
  `licenses/`, and `gamedata/{disc,memcard.ps2,keys.ini,logs,states}`. `run-port` starts
  from the Ports shelf; `gamedata/keys.ini` persists settings.
- **Device quirks:** `banana-ui` holds DRM master; launching `run-port` from SSH fails
  pageflip with `EACCES -13`. Hardware tests paused the UI with a temporary bind mount
  over `/usr/bin/banana-ui-session` (wrapper that does not self-loop), then restored the
  UI. Always restore Panfrost and CPU/GPU governors after GPU runs. Do not leave
  leftover mounts/wrappers.
- **Disc/memcard:** extracted disc in `gamedata/disc` (88 files, 4,451,095,640 B); 100%
  memory card in `gamedata/memcard.ps2`. Never commit disc/binary/memcard/savestates.

## GPU backend and OOM fix (important if resumed)

The WebGPU compute rasterizer in `runtime/src/gs/gpu/gpu.cpp` runs offscreen and the host
blits via SDL; no Vulkan swapchain is needed. The launcher enables it by unloading
`panfrost`, loading EasyPSP `mali_kbase.ko` and exporting:

- `LD_LIBRARY_PATH=/data/banana/easypsp/runtime/<current>/lib`
- `VK_ICD_FILENAMES` / `VK_DRIVER_FILES` = `.../lib/mali.json`
- `PS2_GPU_BACKEND=vulkan`, `PS2_GS=gpu`
- **`PS2_GPU_TIMESTAMPS=0`** — timestamp queries add heavy overhead on Mali.
- **`PS2_GPU_SYNC_FRAMES=2`** — waits for GPU work every 2 submits
  (`wgpuQueueOnSubmittedWorkDone`).
- Restores original GPU governor/max_freq, CPU governor and `modprobe panfrost` on
  `EXIT/INT/TERM/HUP`.
- If Mali is unavailable or `OVERETHERIA_BACKEND=cpu`: `PS2_GS=cpu`. Fallback to
  `wgpu` GLES (`PS2_GPU_BACKEND=gl|gles|opengl`) if no Vulkan adapter.

**OOM crash root cause (fixed):** launching from Ports produced `Killed` / rc=137 twice.
`dmesg` showed `Out of memory: Killed process ... overetheria.aar` with ~1.04 GB GPU
memory from Mali's OOM notifier and process RSS 1.96 GB anon + ~1 GB file. A 15 s
watchdog stall appeared inside `queue_upload` → `wgpuQueueWriteBuffer` while the
emulation thread continued. The emulation submitted frames faster than Mali executed
them; with no backpressure wgpu/Mali staged buffers accumulated to 2–3 GB (RSS trace
283 → 515 → 878 → 1185 → 1579 → 2406 → 2981 MB → OOM; headless alone reached 1.65 GB at
1200 frames, while internal containers stayed tiny: arena ~1 MB, commands 64, pending 0).
**Fix:** `PS2_GPU_SYNC_FRAMES=2` + `PS2_GPU_TIMESTAMPS=0`, which keeps RSS flat
(~189 MB headless, ~270 MB window, gameplay peak 356 MB then 225 MB). Without
backpressure, the old ~24 fps menu / ~4.1 fps gameplay numbers were an artifact of an
unbounded queue and are not sustainable; the corrected bounded numbers are in the table
above.

## Runtime patch (general improvements kept in the repo)

`patches/ps2-native-recomp-sword.patch` includes the changes made during this work; these
are portable runtime features, not PortMaster packaging, and remain in the active patch:

- `CMakeLists.txt`: `PS2_NO_GPU` option, cross-build guards and host-only `PS2_GPU`
  definition when using a precompiled runtime.
- `runtime/src/disc.cpp`: LRU pool of 8 `FILE*` (`kFolderMaxOpen = 8`) with reopen and
  `PS2_DISC_FD_STATS=1` (also useful for Vita/small descriptor tables).
- `runtime/src/gs/gpu/gpu.cpp`: `PS2_GPU_BACKEND=gl|gles|opengl` fallback,
  `PS2_GPU_TIMESTAMPS=0`, `PS2_GPU_SYNC_FRAMES=N`.
- `host/window.cpp`: `PS2_SCREEN_DUMP=<dir>` diagnostic with `--frame-at N` to write the
  actual screen-path frame (the windowed `--frames-dir` path runs single-thread and its
  second synchronous `gpu::display` in `dump_frame()` returned black; avoid it for
  measurements).

## Caveats / known issues

- Windowed `--frames-dir` runs with `threads=false`: ~7.2 fps and black dump frame; frame
  captures every 60 frames add ~300 ms spikes on exFAT. Use `PS2_SCREEN_DUMP` without
  `--frames-dir` for a real screen frame; headless frame capture is reliable.
- Audio in slow gameplay stretches up to x5 and runs dry; not representative of full
  speed.
- Only BananaOS/RG DS was tested; no CI aarch64 job, no PC regression run for the
  handheld branch, and no physical-input/cutscene test.
- Do not publish derived binaries, `.vpk`/zip with disc/code, or game content in git,
  releases, PortMaster catalog or CFW App Store. Local package/builds lived under
  `work/` (ignored by git); those artifacts were deleted during the 2026-12-26 cleanup.

## Files removed in the 2026-12-26 cleanup

- `packaging/handheld/` (`OverEtheria.sh`, `port.json`, `gameinfo.xml`, README, icons,
  screenshot).
- `scripts/package-handheld.py` (local PortMaster packager) and its tests
  (`PackageHandheldTest`); `PrepareAotTest` was moved to
  `tests/python/test_prepare_aot.py`.
- `docs/analysis/11-handheld.md` (merged into this document).
- README/STATUS handheld platform rows and `docs/status/port_status.json` handheld entry.
- Local ignored work artifacts: `work/handheld-build/`, `work/handheld-qemu/`,
  `work/handheld-qemu-win/`, `work/handheld-gpu-evidence/`, `work/handheld-*.log/txt`,
  `work/dist/OverEtheria-PortMaster/` and `.zip`.
- Kept: archived change, `scripts/prepare-aot.py`, runtime patch features above, and the
  installed copy on the RG DS.

## Appendix: previous PortMaster launcher (`OverEtheria.sh`)

```bash
#!/bin/bash
# PORTMASTER: overetheria.zip, OverEtheria.sh
# The Sword of Etheria - native aarch64 port for BananaOS / PortMaster (Anbernic RG DS).
# Bring your own disc: build the binary and extract your disc locally (scripts/package-handheld.py).
SELF="$(cd "$(dirname "$0")" && pwd)"
export HOME="${HOME:-/data/home}"
export XDG_DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
export XDG_CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run}"
mkdir -p "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" 2>/dev/null || true

GAMEDIR="${OVERETHERIA_GAMEDIR:-$SELF/overetheria}"
BIN="$GAMEDIR/overetheria.aarch64"
LOG="${OVERETHERIA_LOG:-$GAMEDIR/logs/run.log}"
mkdir -p "$GAMEDIR/logs" 2>/dev/null || true
exec >> "$LOG" 2>&1
echo "OverEtheria: start $(date) HOME=$HOME GAMEDIR=$GAMEDIR"

if [ ! -x "$BIN" ]; then
    echo "OverEtheria: missing binary $BIN (build it locally first)"
    exit 1
fi

# --- PortMaster helpers (controls, controller DB, pm_finish, pm_platform_helper) ---
controlfolder=""
if [ -d "/opt/system/Tools/PortMaster/" ]; then
    controlfolder="/opt/system/Tools/PortMaster"
elif [ -d "/opt/tools/PortMaster/" ]; then
    controlfolder="/opt/tools/PortMaster"
elif [ -d "$XDG_DATA_HOME/PortMaster/" ]; then
    controlfolder="$XDG_DATA_HOME/PortMaster"
elif [ -d "$SELF/PortMaster" ]; then
    controlfolder="$SELF/PortMaster"
elif [ -d "/data/roms/ports/PortMaster/" ]; then
    controlfolder="/data/roms/ports/PortMaster"
elif [ -d "/roms/ports/PortMaster/" ]; then
    controlfolder="/roms/ports/PortMaster"
fi

export CFW_NAME="${CFW_NAME:-BananaOS}"
if [ -n "$controlfolder" ] && [ -f "$controlfolder/control.txt" ]; then
    source "$controlfolder/control.txt"
    if [ -f "/etc/os-release" ]; then
        CFW_NAME="$(. /etc/os-release 2>/dev/null; printf '%s' "${NAME:-$CFW_NAME}")"
    fi
    [ -n "$CFW_NAME" ] && [ -f "${controlfolder}/mod_${CFW_NAME}.txt" ] && source "${controlfolder}/mod_${CFW_NAME}.txt"
    if declare -f get_controls >/dev/null 2>&1; then
        get_controls
        [ -n "${sdl_controllerconfig:-}" ] && export SDL_GAMECONTROLLERCONFIG="$sdl_controllerconfig"
        if [ -f "$controlfolder/gamecontrollerdb.txt" ]; then
            export SDL_GAMECONTROLLERCONFIG_FILE="$controlfolder/gamecontrollerdb.txt"
        fi
    fi
fi
[ -n "${controlfolder:-}" ] && declare -f pm_platform_helper >/dev/null 2>&1 && pm_platform_helper "$BIN" >/dev/null

# --- display, input and audio on BananaOS (SDL2 KMSDRM on the top panel, ALSA) ---
export SDL_KMSDRM_FIRST="${BANANA_TOP:-DSI-2}" TERM=linux
export SDL_VIDEODRIVER="${OVERETHERIA_SDL_VIDEODRIVER:-kmsdrm}"
export SDL_AUDIODRIVER=alsa
export ALSOFT_DRIVERS=alsa
# The package is fully AOT: never try to spawn a compiler at runtime.
export PS2_EE_LIVE=0 PS2_VU_LIVE=0

# --- GPU backend: WebGPU compute rasterizer on the EasyPSP Mali Vulkan runtime ---
# BananaOS exposes OpenGL ES 3.1 through Panfrost but no usable Vulkan; the Mali
# runtime (mali_kbase.ko + libMaliVulkan.so.1 + libvulkan.so.1) is what the other
# RG DS ports use. If it is missing or OVERETHERIA_BACKEND=cpu, the binary falls
# back to its CPU rasterizer.
BACKEND="${OVERETHERIA_BACKEND:-auto}"
EB_ROOT=/data/banana/easypsp
EB_VER="$(cat "$EB_ROOT/current" 2>/dev/null || true)"
EB_DIR="$EB_ROOT/runtime/$EB_VER"
EB_LIB="$EB_DIR/lib"
EB_KO="$EB_DIR/mali_kbase.ko"
GPU_DEV=/sys/class/devfreq/fde60000.gpu
CPU_DEV=/sys/devices/system/cpu/cpufreq/policy0
ORIG_GPU_GOV="$(cat "$GPU_DEV/governor" 2>/dev/null || echo powersave)"
ORIG_GPU_MAX="$(cat "$GPU_DEV/max_freq" 2>/dev/null || true)"
ORIG_CPU_GOV="$(cat "$CPU_DEV/scaling_governor" 2>/dev/null || true)"
MALI_ACTIVE=0
restore_gpu() {
    if [ "${MALI_ACTIVE:-0}" = 1 ]; then
        echo "OverEtheria: restoring panfrost"
        echo "$ORIG_GPU_GOV" > "$GPU_DEV/governor" 2>/dev/null || true
        [ -n "$ORIG_GPU_MAX" ] && echo "$ORIG_GPU_MAX" > "$GPU_DEV/max_freq" 2>/dev/null || true
        [ -n "$ORIG_CPU_GOV" ] && echo "$ORIG_CPU_GOV" > "$CPU_DEV/scaling_governor" 2>/dev/null || true
        rmmod mali_kbase 2>/dev/null || true
        i=0
        while [ -e /sys/module/mali_kbase ] && [ "$i" -lt 20 ]; do sleep 0.2; i=$((i + 1)); done
        modprobe panfrost 2>/dev/null || true
        MALI_ACTIVE=0
    fi
}
trap restore_gpu EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

if [ "$BACKEND" != "cpu" ] && [ "$(id -u)" = "0" ] && [ -f "$EB_KO" ] && [ -f "$EB_LIB/mali.json" ]; then
    echo "OverEtheria: GPU backend EasyPSP Mali $EB_VER"
    rmmod panfrost 2>/dev/null || true
    if [ -e /sys/module/panfrost ]; then
        echo "OverEtheria: WARN panfrost could not be unloaded; CPU fallback"
    elif [ -e /sys/module/mali_kbase ]; then
        MALI_ACTIVE=1
    elif insmod "$EB_KO" 2>/dev/null; then
        MALI_ACTIVE=1
    else
        echo "OverEtheria: WARN insmod mali_kbase failed; CPU fallback"
        modprobe panfrost 2>/dev/null || true
    fi
    if [ "$MALI_ACTIVE" = 1 ]; then
        export LD_LIBRARY_PATH="$EB_LIB${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
        export VK_ICD_FILENAMES="$EB_LIB/mali.json" VK_DRIVER_FILES="$EB_LIB/mali.json"
        export PS2_GPU_BACKEND=vulkan PS2_GS=gpu
        # Mali is slower than the emulation thread: without backpressure the pending submissions
        # pile up until the 3 GB console OOM-kills the game. Timestamp queries also add heavy
        # overhead on this driver; both are off by default on the handheld.
        export PS2_GPU_TIMESTAMPS="${OVERETHERIA_GPU_TIMESTAMPS:-0}"
        export PS2_GPU_SYNC_FRAMES="${OVERETHERIA_GPU_SYNC_FRAMES:-2}"
        echo performance > "$GPU_DEV/governor" 2>/dev/null || true
        echo "${OVERETHERIA_GPU_MAX:-800000000}" > "$GPU_DEV/max_freq" 2>/dev/null || true
        echo coarse_demand > /sys/devices/platform/fde60000.gpu/power_policy 2>/dev/null || true
        [ -n "$ORIG_CPU_GOV" ] && echo performance > "$CPU_DEV/scaling_governor" 2>/dev/null || true
    fi
fi
if [ "${MALI_ACTIVE:-0}" != 1 ]; then
    if [ "$BACKEND" = "gpu" ]; then
        echo "OverEtheria: GPU requested but EasyPSP Mali runtime is unavailable; using CPU raster"
    fi
    export PS2_GS=cpu
fi

[ -n "${OVERETHERIA_SCALE:-}" ] && export PS2_SCALE="$OVERETHERIA_SCALE"
case "${OVERETHERIA_FILTER:-}" in
    integer|crisp) export PS2_LOOK=0 ;;
    bilinear|soft) export PS2_LOOK=2 ;;
    cas|sharp|sharp_edges) export PS2_LOOK=5 ;;
esac
[ "${OVERETHERIA_UPSCALE2D:-0}" = "1" ] && export PS2_UPSCALE2D=1

# --- disc and memory card (extracted locally into gamedata/) ---
DISC_DIR="$GAMEDIR/gamedata/disc"
ELF=""
if [ -f "$DISC_DIR/SLES_537.68" ]; then ELF="SLES_537.68"
elif [ -f "$DISC_DIR/SLPM_660.33" ]; then ELF="SLPM_660.33"
fi
if [ -z "$ELF" ]; then
    echo "OverEtheria: missing gamedata/disc/SLES_537.68 or SLPM_660.33 (run scripts/package-handheld.py with your extracted disc)"
    exit 1
fi

ARGS=("$DISC_DIR/$ELF" "--disc" "$DISC_DIR" "--window" "--fullscreen")
[ -f "$GAMEDIR/gamedata/memcard.ps2" ] && ARGS+=("--memcard" "$GAMEDIR/gamedata/memcard.ps2")
[ "${OVERETHERIA_WIDESCREEN:-0}" = "1" ] && ARGS+=("--widescreen")
[ "${OVERETHERIA_HUD_WIDE:-0}" = "1" ] && ARGS+=("--hud-wide")
# Optional test/advanced arguments (word-split on purpose: --frames 600 --frame-at 500 ...).
[ -n "${OVERETHERIA_EXTRA_ARGS:-}" ] && ARGS+=($OVERETHERIA_EXTRA_ARGS)

cd "$GAMEDIR" || exit 1
echo "OverEtheria: exec $BIN ${ARGS[*]}"
"$BIN" "${ARGS[@]}"
rc=$?
echo "OverEtheria: exit rc=$rc at $(date)"
[ -n "${controlfolder:-}" ] && declare -f pm_finish >/dev/null 2>&1 && pm_finish
exit "$rc"
```
