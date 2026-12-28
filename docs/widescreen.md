# Widescreen (16:9) and HUD guide

How *The Sword of Etheria* is presented in 16:9 with the launcher's **Widescreen (16:9)**
option and the runtime `--widescreen` / `--hud-wide` flags.

## Quick answer

**With the default 16:9 settings nothing is stretched:** the 3D scene uses a wider **Hor+
FOV**, the 2D HUD/dialogues stay in a centred **4:3 safe area**, and FMVs/menus are shown
in 4:3 with black pillarbox bars.

| Mode | 3D scene / gameplay | 2D HUD, dialogues, texts | Pure 2D frames (main menu, stage select, FMV) |
|---|---|---|---|
| **4:3** (Widescreen off) | Original 4:3 | Original 4:3 | Original 4:3 |
| **16:9 + HUD layer `4:3 safe (centred)`** (default when Widescreen is on) | Wider horizontal field (Hor+ ×4/3), correct proportions | Centred 4:3 safe area, correct proportions; the side bands show the 3D scene | 4:3 centred with clean black pillarbox bars |
| **16:9 + HUD layer `Full width`** (`--hud-wide`) | Same Hor+ FOV | Fills the full width without the 4:3 squeeze (can stretch horizontally) | Fills the full width (can stretch horizontally) |

**21:9 is not offered** (disabled, as allowed by the spec).

## How to enable it

- **Launcher**: open the **Video** tab and check **Widescreen (16:9)**; choose **HUD layer**:
  - **4:3 safe (centred)** — recommended default, no stretching (see table above).
  - **Full width** — extends the 2D layer to the edges, without the 4:3 safe area.
  The settings persist in `launcher.ini` (`widescreen = 1`, `hud = safe|wide`).
  The **Upscale FMV & HUD** checkbox (off by default) enables the runtime 2D sampling
  upscale described below; it is independent of widescreen and of the resolution/filter
  settings.
- **Runtime directly**:
  - `--widescreen` enables the Hor+ FOV and the 4:3 HUD safe area.
  - `--hud-wide` (only with `--widescreen`) disables the safe area and uses full width.
  - Without `--widescreen` the game keeps its original 4:3 presentation.

## What happens under the hood

- **3D (Hor+)**: the generated game C++ is patched so the camera projection receives
  `FOV × 4/3` when `--widescreen` is active (`scripts/patch-horplus.py`); the extracted
  ELF is not modified and 4:3 behaviour is unchanged. Lateral frustum/culling was checked
  with rotated cameras and shows no pop-in.
- **2D safe area**: the 2D layer (HUD, menus, dialogues, FMV) is detected by its uniform
  `q` projection and squeezed ×0.75 around the 512-pixel frame centre, so the 16:9
  presentation leaves it at its original proportions inside the centred 4:3 window.
  Full-screen 2D overlays over a 3D scene (fades, glows) are not squeezed; pure 2D frames
  trigger the black pillarbox in the window blit, GPU readbacks and CPU rasterizer.
- **Frame-buffer copies**: the 2D pass also draws screen-space tiles that sample one of the
  two display frame buffers (a 512×512 `PSMCT32` texture whose `TBP` is `DISPFB1` or
  `DISPFB2`) to blend the frame. Those tiles stay at their screen positions and are not
  squeezed: they copy the already-composed picture, so squeezing them would compress the
  4:3 HUD a second time (a ghost copy at `x·0.5625` and bare side bands).
- **Full-width mode**: `--hud-wide` disables the safe-area squeeze and pillarbox; it is
  opt-in and not edge-anchored, so 2D elements are stretched to the full 16:9 width. Its 2D
  composite covers 25 % more pixels than the 4:3 safe area; the small 128×128 self-feedback
  blur passes it draws stay in one GPU batch per pass with a single snapshot, so full width
  costs about 1 ms/frame more chip time than the safe area on the test GPU (frozen analysis:
  `docs/analysis/07-runtime-nativo.md`, §HUD a ancho completo: blur 2D en batch).
- **FMV mesh**: the `.PSS` video is drawn as 112 triangles of 64×64 pixels. When the
  internal resolution is a non-power-of-two scale (3×, 5×, 6×), the GS rasterizer gives the
  triangle that owns each shared edge a tiny tolerance so sub-pixel samples on the diagonal
  are neither lost (cracks) nor drawn twice; 1×, 2× and 4× keep the plain top-left rule.
- **FMV/HUD 2D upscale** (`PS2_UPSCALE2D=1`, launcher `upscale2d = 1`): the 2D-layer
  primitives whose texture is an asset (FMV video and overlays, subtitles, HUD, dialogue
  panels, menus; uniform `q` 2D layer with TME) sample their texture with a 4×4 Catmull-Rom
  cubic clamped to the four nearest texels (anti-ringing) instead of nearest/bilinear;
  palette textures are expanded through the CLUT before filtering. Copies of the display
  frame buffer and the in-frame off-screen glow/blur buffers (0x3F00/0x3E00) are excluded,
  the 3D scene is untouched, and the option is a documented no-op at `PS2_SCALE=1` and with
  the CPU rasterizer. Full-screen video costs GPU time at higher scales (see the frozen
  analysis, §Upscale opt-in de FMV y HUD 2D).

## Measured checks

Deterministic comparisons of the 4:3 area (4:3 vs `--widescreen`, PAL):

| Scene | SSIM (4:3 area) | Side bands |
|---|---:|---|
| Main menu | 0.97437 | black (max 0) |
| Stage select | 0.96890 | black (max 0) |
| FMV `.PSS` | 0.98276 | black (max 0) |
| Two-portrait dialogue | 0.95308 / 0.95345 | 3D scene |
| Gameplay with HUD | 0.86475 | 3D scene |
| Top-left HUD crop | 0.89955 | — |

`--hud-wide` passed 13120 frames with the extended mode (no squeeze).

HUD duplication check (`scripts/hud-ghost-metrics.py`, edge correlation ≥ 0.20 means a ghost
copy is present): the pre-fix 16:9 safe frames of chapter 1/2 and the arena score
0.36–0.55 (ghost), the same frames after the frame-buffer-copy guard score −0.10–0.12 (no
ghost), and 4:3 / `--hud-wide` score −0.05–0.03. Full technical detail, reproduction
commands and screenshots live in the frozen analysis document:
[`docs/analysis/07-runtime-nativo.md`](analysis/07-runtime-nativo.md) (§Widescreen Hor+ y
capa 2D 4:3), and the archived change is
[`aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/`](../aspec/changes/archive/2026-12-25-graphics-upscale-widescreen/).

## Limits

- Only 16:9 is exposed; 21:9 remains disabled.
- Full-width HUD is an explicit opt-in mode; it removes the 4:3 safe area rather than
  re-anchoring individual HUD elements to the edges.
- The 4:3 safe area reproduces the game's own 4:3 2D artwork as-is: lines the game draws in
  4:3 (a 3D light beam seen through a translucent dialogue box, a 1 px panel border strip)
  look identical in 16:9; the squeeze neither removes nor adds seams.
- Widescreen is independent of internal resolution (`1×–6×`), presentation filters
  (integer/bilinear/CAS) and the **Upscale FMV & HUD** 2D upscale option in the Video tab.
- **Upscale FMV & HUD** reconstructs the 2D textures at the internal resolution; it does
  not invent detail or replace assets/video (the `.PSS` stays 512×448), and is off by
  default so the original PS2 look (off = byte-identical) is kept.
