"""Global configuration: window, palette, performance tiers, and physics tunables.

These values are intentionally gathered in one place so the simulation can be tuned for
beauty and smoothness without hunting through the code (see guide section 19 risks).
"""

# ---------------------------------------------------------------------------
# Window / layout
# ---------------------------------------------------------------------------
WINDOW_W = 1280
WINDOW_H = 800
TARGET_FPS = 60
WINDOW_TITLE = "Galaxia — Galaxy Sandbox"

LEFT_PANEL_W = 250          # creation panel
RIGHT_PANEL_W = 250         # selected-galaxy panel
TOP_BAR_H = 48              # play/pause/speed bar

# ---------------------------------------------------------------------------
# Palette (calm, dark, minimalist). RGB 0-255.
# ---------------------------------------------------------------------------
COL_SPACE = (3, 4, 10)          # deep background
COL_PANEL = (16, 18, 28)        # panel fill
COL_PANEL_EDGE = (40, 44, 60)
COL_TEXT = (200, 208, 224)
COL_TEXT_DIM = (120, 128, 148)
COL_ACCENT = (120, 170, 255)    # soft blue accent
COL_ACCENT_WARM = (255, 180, 120)
COL_WIDGET = (32, 36, 50)
COL_WIDGET_HOT = (52, 60, 84)

# Star tint applied to the HDR luminance buffer when tone-mapping. Slightly blue-white
# with a warm core; gives the calm "glowing points in dark space" look.
STAR_TINT = (0.72, 0.80, 1.0)   # cool blue-white
STAR_TINT_CORE = (1.0, 0.92, 0.78)  # warm core highlight

# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
# Render backend: "numpy" (default, always available) or "gpu" (experimental moderngl
# point-sprite path — needs `pip install moderngl` and a working GPU/OpenGL context). The
# app falls back to numpy automatically if the GPU backend can't be created.
RENDER_BACKEND = "numpy"

RENDER_SCALE = 0.5          # internal HDR buffer scale vs viewport (upscaled at the end)
BLOOM_DOWNSCALE = 4         # bloom buffer is internal/this on each axis (heavily blurred
                            # anyway, so a coarse buffer ~halves bloom cost with no visible
                            # change — the single biggest per-frame saving)
BLOOM_PASSES = 3            # separable blur iterations
BLOOM_STRENGTH = 0.45       # how much bloom is added back
TRAIL_FADE_DEFAULT = 0.65   # persistence multiply per frame at 60 FPS (higher = longer trails)
EXPOSURE = 1.1              # tone-map exposure multiplier
CORE_GAIN = 2.0             # extra brightness for galaxy cores

# Soft, size-aware star splatting. Each star's generated ``size`` controls how much it
# spreads into a small 3x3 kernel: tiny disk stars stay crisp 1px points, large bright
# cores soften into glowing blobs. 0 = always crisp points, 1 = full spread for big stars.
STAR_SPLAT_SOFTNESS = 1.0
STAR_SIZE_REF = 0.7         # size at/below which a star stays a crisp point
STAR_SPLAT_MIN_SPREAD = 0.2  # below this spread a star is splatted as a cheap 1px point

# Background ambiance composited into the HDR buffer (a faint, screen-locked "skybox"):
# a soft nebula gradient + sparse static stars so deep space reads as depth, not flat black.
BG_ENABLED = True
BG_NEBULA_STRENGTH = 0.06   # peak HDR value of the soft nebula gradient
BG_STAR_COUNT = 700         # number of faint static background stars
BG_STAR_BRIGHTNESS = 0.13   # HDR brightness of background stars
BG_SEED = 1234              # deterministic layout

# ---------------------------------------------------------------------------
# Performance tiers (star-count guidance, guide section 18)
# ---------------------------------------------------------------------------
TIERS = {
    "Low": 3000,
    "Medium": 9000,
    "High": 20000,
}
DEFAULT_TIER = "Medium"

# Hard caps to keep the app responsive.
MIN_STARS = 200
MAX_STARS = 60000

# ---------------------------------------------------------------------------
# Physics tunables (abstract units — tuned for pleasing motion, not realism)
# ---------------------------------------------------------------------------
G_CONST = 1.0               # base gravitational constant
GRAVITY_STRENGTH_DEFAULT = 1.0
TIME_SCALE_DEFAULT = 1.0
DT = 0.016                  # base integration step (abstract seconds)
SOFTENING = 18.0            # gravitational softening (world units) — prevents fly-apart
CENTER_SOFTENING = 60.0     # softening between galaxy centers
SPEED_STEPS = [0.0, 0.25, 0.5, 1.0, 2.0, 4.0]  # selectable time-scale presets

# ---------------------------------------------------------------------------
# Collision dynamics (believable, not accurate — guide section 6)
# ---------------------------------------------------------------------------
MERGING_ENABLED = True       # let galaxy centers coalesce when they get close and slow
MERGE_RADIUS = 70.0          # centers nearer than this may merge...
MERGE_REL_SPEED = 28.0       # ...if their relative speed is low enough to stay bound
DYN_FRICTION = 1.5           # tangential drag on overlapping centers (0 = off) so orbiting
                             # encounters lose angular momentum and spiral in to a merge
FRICTION_RANGE = 160.0       # world-unit scale over which friction "overlap" acts

# Collision starburst: stars near a close encounter or merge briefly brighten.
FLASH_RADIUS = 320.0         # stars within this of the contact point flash
FLASH_GAIN = 1.6             # peak added brightness at the contact point
FLASH_FADE = 0.90            # per-frame (at 60fps) decay of the flash term

# ---------------------------------------------------------------------------
# Capture / export
# ---------------------------------------------------------------------------
CAPTURE_DIR_NAME = "captures"   # screenshots and recorded frames land here

# ---------------------------------------------------------------------------
# Default galaxy parameters (used by sliders & random generation)
# ---------------------------------------------------------------------------
DEFAULT_RADIUS = 260.0
DEFAULT_MASS = 9000.0
DEFAULT_ARMS = 3
DEFAULT_ROTATION_SPEED = 1.0    # multiplier on circular velocity
MASS_MIN, MASS_MAX = 1000.0, 30000.0
RADIUS_MIN, RADIUS_MAX = 60.0, 600.0
ARMS_MIN, ARMS_MAX = 1, 7
SPIN_MIN, SPIN_MAX = 0.3, 1.6
