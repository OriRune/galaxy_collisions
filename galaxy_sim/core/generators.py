"""Seeded procedural star generators for each galaxy type (guide section 8).

Each generator returns flat numpy arrays describing the stars *relative to the galaxy
center, before bulk position/velocity is applied*:

    local_pos    (n, 2) float64   positions in world units, centered on origin
    local_vel    (n, 2) float64   orbital velocities (rotation already applied)
    brightness   (n,)   float32   0..1-ish base brightness
    size         (n,)   float32   relative point size
    color        (n, 3) uint8     per-star RGB tint

Determinism: every random draw comes from ``np.random.default_rng(seed)`` so the same
seed + parameters reproduce the exact same galaxy.
"""

from __future__ import annotations

import numpy as np

from .galaxy import Galaxy
from .. import config


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _circular_speed(radius: np.ndarray, mass: float) -> np.ndarray:
    """Softened circular orbital speed v = sqrt(G M r^2 / (r^2 + eps^2)^1.5).

    This matches the softened force law used in physics.py so freshly generated stars
    start on near-circular orbits and the galaxy holds together (guide section 19).
    """
    eps2 = config.SOFTENING ** 2
    r2 = radius * radius
    accel = config.G_CONST * mass / np.power(r2 + eps2, 1.5)  # = a / r
    return np.sqrt(accel * r2)


def _base_colors(rng: np.random.Generator, n: int, radius_frac: np.ndarray,
                 hue_bias: float) -> np.ndarray:
    """Per-star color: warm bright cores fading to cool blue-white in the disk."""
    core = np.array(config.STAR_TINT_CORE)
    disk = np.array(config.STAR_TINT)
    t = np.clip(radius_frac, 0.0, 1.0)[:, None]      # 0 at center -> 1 at edge
    base = core * (1 - t) + disk * t
    # subtle per-star jitter + a global hue bias toward warm/cool
    jitter = 1.0 + (rng.standard_normal((n, 1)) * 0.05)
    warm = np.array([1.06, 1.0, 0.92])
    cool = np.array([0.92, 0.97, 1.08])
    bias = warm * hue_bias + cool * (1 - hue_bias) if hue_bias else 1.0
    rgb = np.clip(base * jitter * bias, 0, 1) * 255.0
    return rgb.astype(np.uint8)


def _rotate(local_pos: np.ndarray, direction: int) -> np.ndarray:
    """Return unit tangential velocity direction for circular orbits."""
    # tangent = direction * perpendicular(position_hat)
    x, y = local_pos[:, 0], local_pos[:, 1]
    r = np.hypot(x, y)
    r = np.where(r < 1e-6, 1e-6, r)
    tx = -y / r
    ty = x / r
    return direction * np.stack([tx, ty], axis=1)


def _finalize(local_pos, brightness, size, color, g: Galaxy, dispersion=0.0,
              spin=1.0, rng=None):
    """Build orbital velocities from positions and add optional random dispersion."""
    r = np.hypot(local_pos[:, 0], local_pos[:, 1])
    speed = _circular_speed(r, g.effective_mass()) * g.rotation_speed * spin
    vel = _rotate(local_pos, g.rotation_direction) * speed[:, None]
    if dispersion and rng is not None:
        vel = vel + rng.standard_normal(local_pos.shape) * dispersion
    return local_pos, vel, brightness, size, color


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------
def generate_spiral(g: Galaxy, rng: np.random.Generator, barred: bool = False):
    """Dense core + logarithmic spiral arms with organic scatter (guide section 8)."""
    n = g.star_count
    R = g.radius * g.scale

    # Split stars between a central bulge and the arms.
    n_bulge = int(n * 0.28)
    n_arm = n - n_bulge

    # --- Bulge: exponential falloff, roughly round ---
    br = np.abs(rng.normal(0, 0.16, n_bulge)) * R
    bth = rng.uniform(0, 2 * np.pi, n_bulge)
    bx = np.cos(bth) * br
    by = np.sin(bth) * br * 0.9

    # --- Bar (barred spiral only): elongated central structure ---
    bar_x = bar_y = np.array([])
    if barred:
        n_bar = int(n_arm * 0.30)
        n_arm -= n_bar
        bar_len = R * 0.5
        t = rng.uniform(-1, 1, n_bar)
        thick = R * 0.07
        bar_x = t * bar_len + rng.normal(0, thick, n_bar)
        bar_y = rng.normal(0, thick * 0.8, n_bar)

    # --- Arms: logarithmic spiral ---
    arms = max(1, g.arm_count)
    twist = 2.4                       # how many radians of wrap over the disk
    per_arm = n_arm // arms
    counts = [per_arm] * arms
    counts[0] += n_arm - per_arm * arms   # remainder into first arm

    ax_list, ay_list = [], []
    bar_offset = (R * 0.5) if barred else 0.0
    for a in range(arms):
        cnt = counts[a]
        if cnt <= 0:
            continue
        # radius distribution biased outward from the core/bar end
        frac = rng.power(0.7, cnt)            # more stars further out, organic
        rr = bar_offset + frac * (R - bar_offset)
        base_angle = (2 * np.pi / arms) * a
        theta = base_angle + twist * (rr / R)
        # angular + radial scatter so arms feel organic, widening outward
        scatter = (0.12 + 0.18 * (rr / R))
        theta = theta + rng.normal(0, scatter, cnt)
        rr = rr + rng.normal(0, R * 0.025, cnt)
        ax_list.append(np.cos(theta) * rr)
        ay_list.append(np.sin(theta) * rr)

    ax = np.concatenate(ax_list) if ax_list else np.array([])
    ay = np.concatenate(ay_list) if ay_list else np.array([])

    x = np.concatenate([bx, bar_x, ax])
    y = np.concatenate([by, bar_y, ay])
    local_pos = np.stack([x, y], axis=1).astype(np.float64)

    r = np.hypot(x, y)
    rfrac = r / max(R, 1e-6)
    # core stars brighter; mild random variation
    brightness = (0.55 + 0.45 * np.exp(-rfrac * 2.2)).astype(np.float32)
    brightness *= (0.8 + 0.4 * rng.random(len(x))).astype(np.float32)
    core_boost = 1.0 + (config.CORE_GAIN - 1.0) * np.exp(-rfrac * 4.0)
    brightness *= core_boost.astype(np.float32)
    size = (0.7 + 0.9 * np.exp(-rfrac * 2.5)).astype(np.float32)
    color = _base_colors(rng, len(x), rfrac, g.hue_bias)

    return _finalize(local_pos, brightness, size, color, g, rng=rng)


def generate_barred(g: Galaxy, rng: np.random.Generator):
    return generate_spiral(g, rng, barred=True)


def generate_elliptical(g: Galaxy, rng: np.random.Generator):
    """Smooth oval cloud, dense core, little net rotation (guide section 8)."""
    n = g.star_count
    R = g.radius * g.scale

    # 3D-ish gaussian blob projected to 2D, with axis ratio for an oval.
    r = np.abs(rng.normal(0, 0.42, n)) * R
    th = rng.uniform(0, 2 * np.pi, n)
    axis_ratio = 0.65
    x = np.cos(th) * r
    y = np.sin(th) * r * axis_ratio
    local_pos = np.stack([x, y], axis=1).astype(np.float64)

    rr = np.hypot(x, y)
    rfrac = rr / max(R, 1e-6)
    brightness = (0.5 + 0.5 * np.exp(-rfrac * 2.4)).astype(np.float32)
    brightness *= (0.85 + 0.3 * rng.random(n)).astype(np.float32)
    core_boost = 1.0 + (config.CORE_GAIN - 1.0) * np.exp(-rfrac * 4.0)
    brightness *= core_boost.astype(np.float32)
    size = (0.7 + 0.7 * np.exp(-rfrac * 2.8)).astype(np.float32)
    color = _base_colors(rng, n, rfrac, max(g.hue_bias, 0.4))  # warmer, old stars

    # Very slow ordered rotation + notable random dispersion (pressure-supported look).
    return _finalize(local_pos, brightness, size, color, g,
                     dispersion=_circular_speed(np.array([R * 0.4]), g.effective_mass())[0] * 0.25,
                     spin=0.25, rng=rng)


def generate_irregular(g: Galaxy, rng: np.random.Generator):
    """Several offset clumps, asymmetric, chaotic velocities (guide section 8)."""
    n = g.star_count
    R = g.radius * g.scale
    n_clumps = rng.integers(3, 6)

    centers = rng.uniform(-0.6, 0.6, (n_clumps, 2)) * R
    weights = rng.uniform(0.5, 1.0, n_clumps)
    weights /= weights.sum()
    counts = np.floor(weights * n).astype(int)
    counts[0] += n - counts.sum()

    xs, ys = [], []
    for c, cnt in zip(centers, counts):
        spread = rng.uniform(0.12, 0.30) * R
        pts = rng.normal(0, spread, (cnt, 2)) + c
        xs.append(pts[:, 0])
        ys.append(pts[:, 1])
    x = np.concatenate(xs)
    y = np.concatenate(ys)
    local_pos = np.stack([x, y], axis=1).astype(np.float64)

    rr = np.hypot(x, y)
    rfrac = rr / max(R, 1e-6)
    brightness = (0.6 + 0.4 * rng.random(len(x))).astype(np.float32)
    core_boost = 1.0 + (config.CORE_GAIN - 1.0) * np.exp(-rfrac * 4.0)
    brightness *= core_boost.astype(np.float32)
    size = (0.7 + 0.6 * rng.random(len(x))).astype(np.float32)
    color = _base_colors(rng, len(x), rfrac, g.hue_bias)

    # Weak ordered rotation, strong chaotic dispersion.
    disp = _circular_speed(np.array([R * 0.4]), g.effective_mass())[0] * 0.5
    return _finalize(local_pos, brightness, size, color, g,
                     dispersion=disp, spin=0.4, rng=rng)


def generate_dwarf(g: Galaxy, rng: np.random.Generator):
    """Small, soft, low-mass blob — a good collision companion (guide section 8)."""
    n = g.star_count
    R = g.radius * g.scale
    r = np.abs(rng.normal(0, 0.38, n)) * R
    th = rng.uniform(0, 2 * np.pi, n)
    x = np.cos(th) * r
    y = np.sin(th) * r * 0.85
    local_pos = np.stack([x, y], axis=1).astype(np.float64)

    rr = np.hypot(x, y)
    rfrac = rr / max(R, 1e-6)
    brightness = (0.45 + 0.4 * np.exp(-rfrac * 2.0)).astype(np.float32)
    brightness *= (0.85 + 0.3 * rng.random(n)).astype(np.float32)
    core_boost = 1.0 + (config.CORE_GAIN - 1.0) * np.exp(-rfrac * 4.0)
    brightness *= core_boost.astype(np.float32)
    size = (0.6 + 0.5 * np.exp(-rfrac * 2.2)).astype(np.float32)
    color = _base_colors(rng, n, rfrac, g.hue_bias)

    disp = _circular_speed(np.array([R * 0.4]), g.effective_mass())[0] * 0.2
    return _finalize(local_pos, brightness, size, color, g,
                     dispersion=disp, spin=0.5, rng=rng)


_DISPATCH = {
    "spiral": generate_spiral,
    "barred": generate_barred,
    "elliptical": generate_elliptical,
    "irregular": generate_irregular,
    "dwarf": generate_dwarf,
}


def generate(g: Galaxy):
    """Generate a galaxy's stars in *world* coordinates with bulk motion applied.

    Returns (pos, vel, brightness, size, color) ready to drop into the simulation arrays.
    """
    rng = np.random.default_rng(g.seed)
    gen = _DISPATCH.get(g.type, generate_spiral)
    local_pos, local_vel, brightness, size, color = gen(g, rng)

    pos = local_pos + np.asarray(g.position, dtype=np.float64)
    vel = local_vel + np.asarray(g.velocity, dtype=np.float64)
    return pos, vel, brightness, size, color
