#!/usr/bin/env bash
# Prepares the game from your ISO on Linux/macOS. Equivalent to prepare-game.ps1.
#
#   bash scripts/prepare-game.sh --iso "/path/Sword of Etheria.iso" [--game-id sword|oz] [--data DIR]
#
# Requires Git, bash and the native toolchain (clang, cmake, python3, and ninja or make) in PATH.
# In the AppImage the program lives on a read-only mount: --data (and the runtime clone)
# go to a writable user folder, never to the mount.
set -euo pipefail

iso=""
game_id="sword"
data="${XDG_DATA_HOME:-$HOME/.local/share}/OverEtheria"
game=""
log=""
while [ $# -gt 0 ]; do
    case "$1" in
    --iso) iso="$2"; shift 2 ;;
    --game-id) game_id="$2"; shift 2 ;;
    --game) game="$2"; shift 2 ;;
    --data) data="$2"; shift 2 ;;
    --log) log="$2"; shift 2 ;;
    *) echo "usage: $0 --iso <file.iso> [--game-id sword|oz] [--game <clone>] [--data <dir>] [--log <file>]" >&2; exit 2 ;;
    esac
done
[ -n "$iso" ] || { echo "missing --iso" >&2; exit 2; }
[ -f "$iso" ] || { echo "not found: $iso" >&2; exit 2; }
iso="$(cd "$(dirname "$iso")" && pwd)/$(basename "$iso")"
repo="$(cd "$(dirname "$0")/.." && pwd)"
[ -n "$game" ] || game="$data/runtime/ps2-native-recomp"
mkdir -p "$data"
[ -n "$log" ] || log="$data/prepare.log"
: > "$log"

# Everything below shows on the console and stays in the launcher log.
exec > >(tee -a "$log") 2>&1

say() { echo "[prepare] $*"; }
# Progress for the launcher: "[progress] <0-100> <text>".
progress() { echo "[progress] $1 $2"; }

# This repo creates the 0x100000 window: tell port.sh about it (the runtime clone can
# live in any folder, so the relative path is not enough).
export PS2_ELF_WINDOW_PATCH="$repo/scripts/patch-elf-window.py"
export PS2_HORPLUS_PATCH="$repo/scripts/patch-horplus.py"

python_bin="python3"
[ -x "$repo/tools/python/python.exe" ] && python_bin="$repo/tools/python/python.exe"

# The build only supports the three discs registered in check-iso-md5.py: fail fast before compiling.
progress 1 "validating the ISO"
say "validating the ISO MD5"
iso_info=$("$python_bin" "$repo/scripts/check-iso-md5.py" "$iso") || { say "unsupported ISO (MD5 not recognized); the launcher lists the supported discs"; exit 1; }
echo "$iso_info"
is_pal_elf=0
case "$iso_info" in
    *"PAL"*|*"UNDUB"*) is_pal_elf=1 ;;
esac
if [ "$is_pal_elf" = 1 ]; then
    export PS2_TEXT_HEURISTIC_END=0x8752D8
fi

# Native build prerequisites: fail early with an actionable message instead of a CMake error.
missing=()
for tool in git cmake python3; do command -v "$tool" > /dev/null 2>&1 || missing+=("$tool"); done
if [ -z "${CXX:-}" ] && ! command -v clang++ > /dev/null 2>&1 && ! compgen -c clang++- 2> /dev/null | grep -Eq '^clang\+\+-[0-9]+$'; then
    missing+=("clang++")
fi
if ! command -v ninja > /dev/null 2>&1 && ! command -v make > /dev/null 2>&1; then missing+=("ninja or make"); fi
if [ ${#missing[@]} -gt 0 ]; then
    say "missing build prerequisites: ${missing[*]}"
    say "  Debian/Ubuntu: sudo apt-get install -y clang cmake ninja-build python3 git"
    say "  Fedora: sudo dnf install -y clang cmake ninja-build python3 git"
    say "  Ninja is optional when make is installed; the runtime also builds with Unix Makefiles."
    exit 1
fi

# Exact commit against which patches/ps2-native-recomp-sword.patch was generated.
recomp_commit="263508314076fda7837b51434222578331047273"

progress 2 "setting up the environment"
if [ ! -f "$game/scripts/port.sh" ]; then
    if [ -d "$game" ] && [ -n "$(ls -A "$game" 2> /dev/null)" ]; then
        say "folder $game exists and is not a runtime clone; move it or empty it"
        exit 1
    fi
    progress 3 "downloading the game engine"
    say "cloning ps2-native-recomp into $game"
    mkdir -p "$(dirname "$game")"
    git clone https://github.com/exoteric33/ps2-native-recomp "$game"
fi
game="$(cd "$game" && pwd)"

# 1. pin the runtime commit and apply our patch
git -C "$game" fetch --quiet origin "$recomp_commit"
say "pinning the runtime to $recomp_commit"
git -C "$game" checkout --quiet --force "$recomp_commit"
# A previous run leaves the patch's new files untracked; checkout/reset do not remove them.
git -C "$game" clean -fdq -e /third_party -e /work -e /isos

patch="$repo/patches/ps2-native-recomp-sword.patch"
patch_hash=""
if [ -f "$patch" ]; then
    say "applying the game adjustments"
    if ! git -C "$game" apply "$patch"; then
        say "the adjustments do not match this runtime version: restoring and retrying"
        git -C "$game" reset --hard --quiet "$recomp_commit"
        git -C "$game" clean -fdq -e /third_party -e /work -e /isos
        git -C "$game" apply "$patch" || { say "could not apply the game adjustments"; exit 1; }
    fi
    patch_hash=$("$python_bin" -c 'import hashlib, pathlib, sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$patch")
fi
progress 6 "engine ready"

tools_hash_file="$game/build/tools/.patch-hash"
tools_hash=""
[ -f "$tools_hash_file" ] && tools_hash="$(tr -d '\r\n' < "$tools_hash_file" 2>/dev/null || true)"
if [ ! -x "$game/build/tools/eerecomp" ] || [ ! -x "$game/build/tools/vurecomp" ] || { [ -n "$patch_hash" ] && [ "$tools_hash" != "$patch_hash" ]; }; then
    progress 6 "building the tools"
    say "building eerecomp/vurecomp (setup.sh --native-only)"
    (cd "$game" && bash scripts/setup.sh --native-only)
    if [ -n "$patch_hash" ]; then
        printf '%s\n' "$patch_hash" > "$tools_hash_file"
    fi
    progress 12 "tools ready"
fi

progress 12 "building the game"
say "building the game $game_id from $iso"
main_elf="$game/games/$game_id/disc/SLES_537.68"
if [ "$is_pal_elf" = 1 ] && [ -f "$main_elf" ] && [ -f "$repo/decomp/symbols/main.csv" ]; then
    "$python_bin" "$repo/scripts/seed-main-entries.py" "$main_elf" --symbols "$repo/decomp/symbols/main.csv" --entries "$game/games/$game_id/entries.txt"
fi
(cd "$game" && bash scripts/port.sh "$game_id" "$iso" --native-only)
progress 60 "game built"

pattern="$python_bin"

# Seed main executable entries (SLES_537.68 only) once port.sh has extracted the ELF.
main_seeded=0
if [ -f "$main_elf" ] && [ -f "$repo/decomp/symbols/main.csv" ]; then
    seed_out=$("$pattern" "$repo/scripts/seed-main-entries.py" "$main_elf" --symbols "$repo/decomp/symbols/main.csv" --entries "$game/games/$game_id/entries.txt")
    echo "$seed_out"
    case "$seed_out" in
        *", 0 added"*) ;;
        *) main_seeded=1 ;;
    esac
fi

# Menu and mission overlays: the pipeline only captures 16 KiB windows; they are registered from OL.BIN.
overlays="$game/games/$game_id/overlays"
registered="$overlays/.registered"
overlay_version="v2-all-mwo-24"
need_rebuild=0
[ "$main_seeded" = 1 ] && need_rebuild=1

if ! ls "$overlays"/*.bin > /dev/null 2>&1 || [ ! -f "$registered" ] || [ "$(tr -d '\r\n' < "$registered" 2>/dev/null)" != "$overlay_version" ]; then
    progress 62 "preparing the game menu"
    ol="$data/$game_id-OL.BIN"
    say "reading and registering game overlays"
    "$pattern" "$repo/scripts/extract-disc.py" "$iso" "$ol" --pick OL.BIN
    sym_args=(--discover-gaps)
    if [ -f "$main_elf" ] && [ -d "$repo/decomp/symbols" ]; then
        sym_args=(--symbols-dir "$repo/decomp/symbols")
    fi
    "$pattern" "$repo/scripts/register-overlay.py" "$ol" --all "$overlays" "${sym_args[@]}" >> "$game/games/$game_id/entries.txt"
    mkdir -p "$overlays"
    printf '%s\n' "$overlay_version" > "$registered"
    need_rebuild=1
    progress 65 "overlays registered"
fi

# VU1 AOT microprograms: extract directly from the boot ELF so clean installs skip [vu-live] hitches.
vu1_dir="$game/games/$game_id/vu1"
vu1_registered="$vu1_dir/.registered"
vu1_version="v1-elf-vu1-aot"
boot_elf="$main_elf"
[ -f "$boot_elf" ] || boot_elf="$game/games/$game_id/disc/SLPM_660.33"
if [ -f "$boot_elf" ] && { [ ! -f "$vu1_registered" ] || [ "$(tr -d '\r\n' < "$vu1_registered" 2>/dev/null)" != "$vu1_version" ]; }; then
    progress 66 "extracting VU1 microprograms AOT"
    say "extracting VU1 microprograms from $(basename "$boot_elf")"
    "$pattern" "$repo/scripts/register-vu1.py" "$boot_elf" "$vu1_dir"
    mkdir -p "$vu1_dir"
    printf '%s\n' "$vu1_version" > "$vu1_registered"
    need_rebuild=1
fi

if [ "$need_rebuild" = 1 ]; then
    progress 67 "finishing the build"
    (cd "$game" && bash scripts/port.sh "$game_id" "$iso" --native-only --no-explore)
    progress 70 "AOT build finished"
fi

# ISO content, so the ISO is no longer needed.
if [ ! -f "$data/game/disc/.extracted" ]; then
    progress 70 "copying the game content (4.5 GB, once)"
    say "copying the game content into $data/game/disc"
    "$pattern" "$repo/scripts/extract-disc.py" "$iso" "$data/game/disc" --progress-base 70 --progress-end 99
else
    say "the game content was already copied into $data/game/disc"
    progress 99 "content already copied"
fi

[ -x "$game/build/native-$game_id/ps2run" ] || { echo "the build finished without the game executable" >&2; exit 1; }
if [ -f "$patch" ]; then
    "$pattern" -c 'import hashlib, pathlib, sys; print(hashlib.sha256(pathlib.Path(sys.argv[1]).read_bytes()).hexdigest())' "$patch" > "$game/build/native-$game_id/.patch-hash"
fi
progress 100 "ready to play"
say "done: $game/build/native-$game_id/ps2run"
say "game content: $data/game/disc"
