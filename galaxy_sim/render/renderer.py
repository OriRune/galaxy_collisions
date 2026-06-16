"""Particle-glow renderer (guide section 9).

Pipeline, all in numpy for speed and beauty:

  1. Project star world positions to viewport pixels (vectorized, via the Camera).
  2. Additively accumulate ``color * brightness`` into a float HDR buffer (density -> glow).
  3. Trails: a persistence buffer fades each frame and new points are added on top.
  4. Bloom: downsample -> separable box blur -> upsample -> add back for soft glow.
  5. Tone-map (Reinhard, cheap) and convert to a pygame Surface for blitting.

The result is the calm "glowing points in dark space" look with smooth motion trails.
"""

from __future__ import annotations

import numpy as np
import pygame

from .. import config


def _build_tone_lut(n: int = 4096, hdr_max: float = 6.0):
    """Precompute ACES filmic + sRGB gamma as a uint8 lookup table.
    Applied per-pixel via array indexing instead of repeated float math."""
    x = np.linspace(0.0, hdr_max, n, dtype=np.float64)
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    mapped = np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)
    gamma = mapped ** (1.0 / 2.2)
    lut = (gamma * 255.0).astype(np.uint8)
    scale = np.float32(n / hdr_max)
    return lut, scale


_TONE_LUT, _TONE_LUT_SCALE = _build_tone_lut()


# Soft-splat kernel: a 5-tap plus shape (center + 4 edge neighbors). Per star we blend
# between a 1px delta (crisp point) and this kernel by a "spread" factor from the star's
# size, so large cores glow softly while small disk stars stay sharp. The corner taps of a
# full 3x3 carry little weight and nearly double the scatter cost, so they're omitted.
# Center index is first; edge weights sum to 1 so the spread kernel preserves energy.
_K_OFFSETS = np.array([(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)], dtype=np.int64)
_K_EDGE_W = np.float32(0.18)   # weight of each edge tap at full spread (center gets the rest)


def _box_blur_axis(img: np.ndarray, r: int, axis: int) -> np.ndarray:
    if r < 1:
        return img
    k = 2 * r + 1
    pad = [(0, 0)] * img.ndim
    pad[axis] = (r + 1, r)
    p = np.pad(img, pad, mode="edge")
    cs = np.cumsum(p, axis=axis)
    n = img.shape[axis]
    hi = [slice(None)] * img.ndim
    lo = [slice(None)] * img.ndim
    hi[axis] = slice(k, k + n)
    lo[axis] = slice(0, n)
    return (cs[tuple(hi)] - cs[tuple(lo)]) / k


def _box_blur(img: np.ndarray, r: int, passes: int) -> np.ndarray:
    out = img
    for _ in range(passes):
        out = _box_blur_axis(out, r, 0)
        out = _box_blur_axis(out, r, 1)
    return out


def _downsample(img: np.ndarray, f: int) -> np.ndarray:
    # Subsampling (stride) is much cheaper than block-mean and is fine for bloom,
    # since the result is heavily blurred anyway.
    if f <= 1:
        return img
    return img[::f, ::f]


def _upsample_to(small: np.ndarray, shape) -> np.ndarray:
    h, w = shape[0], shape[1]
    if small.shape[0] == 0 or small.shape[1] == 0:
        return np.zeros(shape, dtype=small.dtype)
    sh, sw = small.shape[0], small.shape[1]
    # Proper nearest-neighbor: map each output index back to the input grid.
    # The old repeat(h//sh + 1) trick over-scaled by ~1.5x, putting bloom centroids
    # at 1.5x the star position — exactly the "ghost offset down-right" artifact.
    y_idx = np.arange(h) * sh // h
    x_idx = np.arange(w) * sw // w
    return small[y_idx[:, None], x_idx[None, :]]


class Renderer:
    """Renders the star field. The HDR pipeline runs at an internal resolution
    (``config.RENDER_SCALE`` of the viewport) and the final image is smooth-scaled up,
    which keeps the soft glow look while staying fast enough for 60 fps."""

    def __init__(self, size):
        self.trail = None
        self.trail_enabled = True
        self.trail_fade = config.TRAIL_FADE_DEFAULT
        self.bloom_strength = config.BLOOM_STRENGTH
        self.exposure = config.EXPOSURE
        self.point_gain = 1.05
        self.scale = config.RENDER_SCALE
        self._alloc(size)

    def _alloc(self, size):
        self.w, self.h = max(1, int(size[0])), max(1, int(size[1]))
        self.rw = max(1, int(self.w * self.scale))
        self.rh = max(1, int(self.h * self.scale))
        self.trail = np.zeros((self.rh, self.rw, 3), dtype=np.float32)
        self.bg = self._build_background()

    def _build_background(self):
        """A faint, screen-locked ambiance buffer (soft nebula + sparse static stars).

        Composited into the HDR buffer just before tone-mapping so it shares the same
        exposure/gamma as the galaxies. Rebuilt only on (re)alloc, never per frame.
        """
        if not config.BG_ENABLED:
            return None
        H, W = self.rh, self.rw
        rng = np.random.default_rng(config.BG_SEED)
        bg = np.zeros((H, W, 3), dtype=np.float32)

        # A few low-frequency colored gaussian blobs -> soft nebula.
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        nebula_cols = np.array([[0.10, 0.16, 0.34],
                                [0.26, 0.12, 0.30],
                                [0.10, 0.22, 0.30]], dtype=np.float32)
        for i in range(3):
            cx, cy = rng.uniform(0, W), rng.uniform(0, H)
            sx, sy = rng.uniform(0.3, 0.6) * W, rng.uniform(0.3, 0.6) * H
            g = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
            bg += g[:, :, None] * nebula_cols[i][None, None, :]
        peak = float(bg.max()) or 1.0
        bg *= np.float32(config.BG_NEBULA_STRENGTH / peak)

        # Sparse, faint static stars with slight color variation.
        ns = min(config.BG_STAR_COUNT, W * H // 4)
        if ns > 0:
            px = rng.integers(0, W, ns)
            py = rng.integers(0, H, ns)
            twinkle = (0.4 + 0.6 * rng.random(ns)).astype(np.float32) * config.BG_STAR_BRIGHTNESS
            scol = np.clip(0.8 + 0.4 * rng.random((ns, 3)), 0.0, 1.0).astype(np.float32)
            np.add.at(bg, (py, px), scol * twinkle[:, None])
        return bg

    def _splat(self, trail, ix, iy, vals, spread, W, H):
        """Additively splat stars with a per-star soft 5-tap kernel (size -> spread).

        All taps are gathered into one flat index / weight array (built by broadcasting,
        no per-tap Python work) so the scatter is three vectorized ``bincount`` passes.
        """
        T = _K_OFFSETS.shape[0]                       # taps
        # Per-tap, per-star weight (T, M): edges carry spread*edge_w, center keeps the rest
        # so total energy per star is exactly 1 regardless of spread.
        w = np.empty((T, spread.shape[0]), dtype=np.float32)
        edge = spread * _K_EDGE_W
        w[0] = 1.0 - 4.0 * edge                       # center tap (index 0)
        w[1:] = edge[None, :]
        cx = np.clip(ix[None, :] + _K_OFFSETS[:, 0, None], 0, W - 1)
        cy = np.clip(iy[None, :] + _K_OFFSETS[:, 1, None], 0, H - 1)
        flat = (cy * W + cx).reshape(-1)              # (T*M,)
        wv = (w[:, :, None] * vals[None, :, :]).reshape(-1, 3)   # (T*M, 3)
        tf = trail.reshape(W * H, 3)
        for c in range(3):
            tf[:, c] += np.bincount(flat, weights=wv[:, c],
                                    minlength=W * H).astype(np.float32)

    def resize(self, size):
        if int(size[0]) != self.w or int(size[1]) != self.h:
            self._alloc(size)

    def clear_trails(self):
        if self.trail is not None:
            self.trail.fill(0.0)

    def render(self, sim, camera, dt: float = 0.016667) -> pygame.Surface:
        H, W = self.rh, self.rw
        s = self.scale
        trail = self.trail

        # Fade the persistence buffer (trails / motion blur).
        # Raise to (dt * 60) so fade is consistent regardless of frame rate.
        fade = self.trail_fade if self.trail_enabled else 0.0
        if fade <= 0.0:
            trail.fill(0.0)
        else:
            trail *= fade ** (dt * 60.0)

        # --- splat stars into the internal buffer (size-aware soft kernel) ---
        if sim.star_count > 0:
            screen = camera.world_to_screen(sim.pos)  # window pixels
            ix = np.floor((screen[:, 0] - camera.vx) * s).astype(np.int64)
            iy = np.floor((screen[:, 1] - camera.vy) * s).astype(np.int64)
            inside = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
            if np.any(inside):
                ix = ix[inside]
                iy = iy[inside]
                bright = sim.brightness[inside]
                if sim.flash.shape[0] == sim.brightness.shape[0]:
                    bright = bright + sim.flash[inside]   # collision starburst
                bright = bright * self.point_gain
                col = sim.color[inside].astype(np.float32) * (1.0 / 255.0)
                vals = col * bright[:, None]
                # per-star spread: small disk stars stay crisp, big cores soften
                size = sim.size[inside]
                spread = np.clip((size - config.STAR_SIZE_REF) * config.STAR_SPLAT_SOFTNESS,
                                 0.0, 1.0).astype(np.float32)
                tf = trail.reshape(W * H, 3)
                # Only the minority of large/core stars need the 5-tap soft kernel; the many
                # dim disk stars get a single cheap center tap (and the disabled path is then
                # exactly the original single-pixel splat).
                soft = spread > config.STAR_SPLAT_MIN_SPREAD
                if not soft.all():
                    crisp = ~soft
                    flat = iy[crisp] * W + ix[crisp]
                    cv = vals[crisp]
                    for c in range(3):
                        tf[:, c] += np.bincount(flat, weights=cv[:, c],
                                                minlength=W * H).astype(np.float32)
                if soft.any():
                    self._splat(trail, ix[soft], iy[soft], vals[soft], spread[soft], W, H)

        # --- bloom (corrected upsampling — no ghost offset) ---
        small = _downsample(trail, config.BLOOM_DOWNSCALE)
        small = _box_blur(small, 2, config.BLOOM_PASSES)
        bloom = _upsample_to(small, (H, W, 3))
        combined = trail + bloom * self.bloom_strength
        if self.bg is not None:
            combined = combined + self.bg   # faint ambiance, shares exposure/gamma

        # --- ACES filmic + gamma via precomputed LUT (fast per-pixel) ---
        idx = np.minimum((combined * (self.exposure * _TONE_LUT_SCALE)).astype(np.int32),
                         len(_TONE_LUT) - 1)
        out = _TONE_LUT[idx]

        surf = pygame.surfarray.make_surface(np.transpose(out, (1, 0, 2)))
        if (self.rw, self.rh) != (self.w, self.h):
            surf = pygame.transform.smoothscale(surf, (self.w, self.h))
        return surf
