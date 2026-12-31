# Prepares the game from your ISO, for the launcher (and CI with a user-provided ISO).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/prepare-game.ps1 -Iso "D:\Sword of Etheria.iso"
#
# Does four things, each only if needed:
#   1. applies patches/ps2-native-recomp-sword.patch to the runtime clone;
#   2. builds eerecomp/vurecomp (scripts/setup.sh --native-only);
#   3. builds the game from the ISO (scripts/port.sh sword <iso> --native-only);
#   4. extracts ALL ISO content to -Data\disc, so the ISO is no longer needed.
#
# None of this tracks game content: the user's ISO and the extracted data stay on
# their machine (tools/ and work/ are ignored). Progress is written to -Log.
param(
    [Parameter(Mandatory = $true)][string]$Iso,
    [string]$Game = '',
    [string]$GameId = 'sword',
    [string]$Data = '',
    [string]$Log = ''
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if (-not $Game) { $Game = Join-Path $PSScriptRoot '..\tools\ps2-native-recomp' }
if (-not $Data) { $Data = Join-Path $repo 'work' }
# Exact commit against which patches/ps2-native-recomp-sword.patch was generated.
$RecompCommit = '263508314076fda7837b51434222578331047273'
$Game = [System.IO.Path]::GetFullPath($Game)
$Iso = (Resolve-Path $Iso).Path
if (-not $Log) { $Log = Join-Path $repo 'work\prepare.log' }
New-Item -ItemType Directory -Force (Split-Path -Parent $Log) | Out-Null
New-Item -ItemType Directory -Force $Data | Out-Null
'' | Out-File -FilePath $Log -Append -Encoding utf8

function Say($text) {
    $line = '[prepare] ' + $text
    Write-Output $line
    Add-Content -Path $Log -Value $line -Encoding utf8
}

# Progress for the launcher: "[progress] <0-100> <text>".
function EmitProgress([int]$percent, $text) {
    $line = '[progress] ' + $percent + ' ' + $text
    Write-Output $line
    Add-Content -Path $Log -Value $line -Encoding utf8
}

# Runs a step and streams its output (not at the end). When $from/$to are given,
# port.sh phases ("== [N/6]") are mapped to a percentage inside that span.
function RunStep($title, $command, $from = $null, $to = $null) {
    Say $title
    if ($null -ne $from) { EmitProgress $from $title }
    & $bash -c $command 2>&1 | ForEach-Object {
        $text = [string]$_
        Write-Output $text
        Add-Content -Path $Log -Value $text -Encoding utf8
        if (($null -ne $from) -and ($text -match '== \[(\d)/6\]')) {
            $phase = [int]$matches[1]
            $percent = [int]([math]::Round($from + ($to - $from) * ($phase - 1) / 6))
            EmitProgress $percent ($title + ' (step ' + $phase + ' of 6)')
        }
    }
    $script:last_code = $LASTEXITCODE
    if ($null -ne $to) { EmitProgress $to ($title + ': done') }
}

$env:PATH = @(
    (Join-Path $repo 'tools\llvm-mingw\bin'),
    (Join-Path $repo 'tools\ninja'),
    (Join-Path $repo 'tools\cmake\bin'),
    (Join-Path $repo 'tools\python'),
    (Join-Path $repo 'tools\w64devkit\bin'),
    $env:PATH
) -join ';'

$bash = 'C:\Program Files\Git\bin\bash.exe'
if (-not (Test-Path $bash)) { $bash = 'C:\Program Files (x86)\Git\bin\bash.exe' }
if (-not (Test-Path $bash)) { Say 'Git Bash not found (the runtime pipeline needs it)'; exit 1 }

$python = Join-Path $repo 'tools\python\python.exe'
if (-not (Test-Path $python)) { $python = 'python' }

# This repo creates the 0x100000 window: tell port.sh about it (the runtime clone can
# live in any folder, so the relative path is not enough).
$env:PS2_ELF_WINDOW_PATCH = Join-Path $repo 'scripts\patch-elf-window.py'
$env:PS2_HORPLUS_PATCH = Join-Path $repo 'scripts\patch-horplus.py'

$game_posix = $Game -replace '\\', '/'
$iso_posix = $Iso -replace '\\', '/'
$repo_posix = $repo -replace '\\', '/'
$disc_dir = Join-Path $Data 'game\disc'
$disc_posix = ($disc_dir -replace '\\', '/')

# The build only supports the three discs registered in check-iso-md5.py: fail fast before compiling.
Say 'validating the ISO MD5'
EmitProgress 1 'validating the ISO'
$iso_lines = @()
& $python (Join-Path $repo 'scripts\check-iso-md5.py') $Iso 2>&1 | ForEach-Object {
    $text = [string]$_
    $iso_lines += $text
    Write-Output $text
    Add-Content -Path $Log -Value $text -Encoding utf8
}
if ($LASTEXITCODE -ne 0) { Say 'unsupported ISO (MD5 not recognized); the launcher lists the supported discs'; exit 1 }
$iso_info = ($iso_lines -join ' ')
$is_pal_elf = ($iso_info -match 'PAL|UNDUB')
if ($is_pal_elf) {
    $env:PS2_TEXT_HEURISTIC_END = '0x8752D8'
} else {
    Remove-Item Env:PS2_TEXT_HEURISTIC_END -ErrorAction SilentlyContinue
}

EmitProgress 2 'setting up the environment'

# Without a cloned runtime (fresh package) the runtime is cloned here.
if (-not (Test-Path (Join-Path $Game 'scripts\port.sh'))) {
    if ((Test-Path $Game) -and (Get-ChildItem $Game -Force -ErrorAction SilentlyContinue)) {
        Say "folder $Game exists and is not a runtime clone; move it or empty it"; exit 1
    }
    EmitProgress 3 'downloading the game engine'
    New-Item -ItemType Directory -Force (Split-Path -Parent $Game) | Out-Null
    & git clone https://github.com/exoteric33/ps2-native-recomp $Game
    if ($LASTEXITCODE -ne 0) { Say 'could not download the game engine (git and network?)'; exit 1 }
}

# 1. pin the runtime commit and apply our patches
& git -C $Game fetch --quiet origin $RecompCommit 2>$null
Say "pinning the runtime to $RecompCommit"
& git -C $Game checkout --quiet --force $RecompCommit
if ($LASTEXITCODE -ne 0) { Say 'could not prepare the runtime (network?)'; exit 1 }

$patch = Join-Path $repo 'patches\ps2-native-recomp-sword.patch'
$patch_hash = ''
if (Test-Path $patch) {
    # A previous run leaves the patch's new files untracked; checkout/reset do not remove them.
    & git -C $Game clean -fdq -e /third_party -e /work -e /isos
    Say 'applying the game adjustments'
    & git -C $Game apply $patch
    if ($LASTEXITCODE -ne 0) {
        Say 'the adjustments do not match this runtime version: restoring and retrying'
        & git -C $Game reset --hard --quiet $RecompCommit
        & git -C $Game clean -fdq -e /third_party -e /work -e /isos
        & git -C $Game apply $patch
        if ($LASTEXITCODE -ne 0) { Say 'could not apply the game adjustments'; exit 1 }
    }
    $patch_hash = (Get-FileHash -Algorithm SHA256 -Path $patch).Hash.ToLowerInvariant()
}
EmitProgress 6 'engine ready'

# 2. recompiler tools (rebuild whenever the runtime patch changes so eerecomp/vurecomp stay in sync)
$eerecomp = Join-Path $Game 'build\tools\eerecomp.exe'
$vurecomp = Join-Path $Game 'build\tools\vurecomp.exe'
$tools_hash_file = Join-Path $Game 'build\tools\.patch-hash'
$tools_hash = ''
if (Test-Path $tools_hash_file) {
    $tools_hash = ((Get-Content -Raw $tools_hash_file -ErrorAction SilentlyContinue) -replace '[\r\n]', '')
}
if ((-not (Test-Path $eerecomp)) -or (-not (Test-Path $vurecomp)) -or ($patch_hash -and ($tools_hash -ne $patch_hash))) {
    RunStep 'building the tools' "cd '$game_posix' && bash scripts/setup.sh --native-only" 6 12
    if ($script:last_code -ne 0) { Say 'could not build the tools'; exit 1 }
    if ($patch_hash) {
        Set-Content -Path $tools_hash_file -Value $patch_hash -NoNewline -Encoding ascii
    }
}

# 3. game from the ISO
$games = Join-Path $Game 'games'
$entries = Join-Path $games "$GameId\entries.txt"
$main_elf = Join-Path $games "$GameId\disc\SLES_537.68"
$main_csv = Join-Path $repo 'decomp\symbols\main.csv'
if ($is_pal_elf -and (Test-Path $main_elf) -and (Test-Path $main_csv)) {
    & $python (Join-Path $repo 'scripts\seed-main-entries.py') $main_elf '--symbols' $main_csv '--entries' $entries
}
RunStep "building the game" "cd '$game_posix' && bash scripts/port.sh $GameId '$iso_posix' --native-only" 12 60
if ($script:last_code -ne 0) { Say 'the build failed (check the log)'; exit 1 }

$run = Get-ChildItem (Join-Path $Game ('build\native-' + $GameId)) -Filter 'ps2run*' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $run) { Say 'the build finished without the game executable'; exit 1 }

# 3a. seed main executable entries (SLES_537.68 only) once port.sh has extracted the ELF.
$main_seeded = $false
if ((Test-Path $main_elf) -and (Test-Path $main_csv)) {
    $seed_out = (& $python (Join-Path $repo 'scripts\seed-main-entries.py') $main_elf '--symbols' $main_csv '--entries' $entries) -join ' '
    Say $seed_out
    if ($seed_out -notmatch ', 0 added') { $main_seeded = $true }
}

# 3b. menu overlays: the game loads them at runtime and the pipeline only captures
# 16 KiB windows, so they are registered from OL.BIN (full image + text range + init).
$overlays = Join-Path $games "$GameId\overlays"
$registered = Join-Path $overlays '.registered'
$overlay_version = 'v2-all-mwo-24'
$need_rebuild = $main_seeded
$have_overlay = (Test-Path $registered) -and (Test-Path $overlays) -and
    (((Get-Content -Raw $registered -ErrorAction SilentlyContinue) -replace '[\r\n]', '') -eq $overlay_version) -and
    ((Get-ChildItem $overlays -Filter '*.bin' -ErrorAction SilentlyContinue | Measure-Object).Count -gt 0)
if (-not $have_overlay) {
    EmitProgress 62 'preparing the game menu'
    $ol = Join-Path $Data "$GameId-OL.BIN"
    RunStep 'reading the game menu' "cd '$repo_posix' && '$python' scripts/extract-disc.py '$iso_posix' '$($ol -replace '\\','/')' --pick OL.BIN" 62 63
    if ($script:last_code -ne 0) { Say 'could not read the game menu'; exit 1 }
    Say 'registering game overlays'
    $reg_args = @((Join-Path $repo 'scripts\register-overlay.py'), $ol, '--all', $overlays)
    $sym_dir = Join-Path $repo 'decomp\symbols'
    if ((Test-Path $main_elf) -and (Test-Path $sym_dir)) {
        $reg_args += @('--symbols-dir', $sym_dir)
    } else {
        $reg_args += @('--discover-gaps')
    }
    $tokens = & $python @reg_args
    if ($LASTEXITCODE -ne 0) { Say 'could not register the game menu'; exit 1 }
    if ($tokens) {
        Add-Content -Path $entries -Value $tokens
        $need_rebuild = $true
    }
    New-Item -ItemType Directory -Force $overlays | Out-Null
    Set-Content -Path $registered -Value $overlay_version -NoNewline -Encoding ascii
}

# 3c. VU1 AOT microprograms from the boot ELF so clean installs skip [vu-live] hitches.
$vu1_dir = Join-Path $games "$GameId\vu1"
$vu1_registered = Join-Path $vu1_dir '.registered'
$vu1_version = 'v1-elf-vu1-aot'
$boot_elf = $main_elf
if (-not (Test-Path $boot_elf)) { $boot_elf = Join-Path $games "$GameId\disc\SLPM_660.33" }
$have_vu1 = (Test-Path $vu1_registered) -and
    (((Get-Content -Raw $vu1_registered -ErrorAction SilentlyContinue) -replace '[\r\n]', '') -eq $vu1_version)
if ((Test-Path $boot_elf) -and (-not $have_vu1)) {
    EmitProgress 66 'extracting VU1 microprograms AOT'
    Say 'extracting VU1 microprograms from boot ELF'
    & $python (Join-Path $repo 'scripts\register-vu1.py') $boot_elf $vu1_dir 2>&1 | ForEach-Object {
        $text = [string]$_
        Write-Output $text
        Add-Content -Path $Log -Value $text -Encoding utf8
    }
    if ($LASTEXITCODE -ne 0) { Say 'could not extract VU1 microprograms'; exit 1 }
    New-Item -ItemType Directory -Force $vu1_dir | Out-Null
    Set-Content -Path $vu1_registered -Value $vu1_version -NoNewline -Encoding ascii
    $need_rebuild = $true
}

if ($need_rebuild) {
    RunStep "finishing the build" "cd '$game_posix' && bash scripts/port.sh $GameId '$iso_posix' --native-only --no-explore" 67 70
    if ($script:last_code -ne 0) { Say 'the build failed while finishing AOT registration'; exit 1 }
}

# 4. ISO content, so the ISO is no longer needed
$marker = Join-Path $disc_dir '.extracted'
if (Test-Path $marker) {
    Say "the game content was already copied into $disc_dir"
    EmitProgress 99 'content already copied'
} else {
    EmitProgress 70 'copying the game content (4.5 GB, once)'
    RunStep 'copying the game content' "cd '$repo_posix' && '$python' scripts/extract-disc.py '$iso_posix' '$disc_posix' --progress-base 70 --progress-end 99" 70 99
    if ($script:last_code -ne 0) { Say 'could not copy the game content (disk space?)'; exit 1 }
}

if (Test-Path $patch) {
    $patch_hash = (Get-FileHash -Algorithm SHA256 -Path $patch).Hash.ToLowerInvariant()
    $hash_file = Join-Path $Game ("build\native-$GameId\.patch-hash")
    Set-Content -Path $hash_file -Value $patch_hash -NoNewline -Encoding ascii
}

EmitProgress 100 'ready to play'
Say "done: $($run.FullName)"
Say "game content: $disc_dir"
exit 0
