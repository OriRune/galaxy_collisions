"""Collision effects: starburst flashes and core merging (guide section 6 — believable).

These run once per simulation step (after the physics integration). They are deliberately
cheap and approximate: O(N) per close encounter, a handful of galaxies. The point is the
*look* of a collision — stars flaring near the contact point and two cores becoming one —
not astrophysical accuracy.
"""

from __future__ import annotations

import numpy as np

from .. import config


def resolve_collisions(sim):
    """Decay flashes, flare stars near close encounters, and merge slow, close cores."""
    if sim.flash.shape[0]:
        sim.flash *= np.float32(config.FLASH_FADE)

    n = sim.gpos.shape[0]
    if n < 2:
        return

    for i in range(n):
        for j in range(i + 1, n):
            d = sim.gpos[j] - sim.gpos[i]
            r = float(np.hypot(d[0], d[1]))
            if r < config.FLASH_RADIUS:
                _apply_flash(sim, i, j, r)
            if config.MERGING_ENABLED and r < config.MERGE_RADIUS:
                relv = sim.gvel[i] - sim.gvel[j]
                if float(np.hypot(relv[0], relv[1])) < config.MERGE_REL_SPEED:
                    _merge_pair(sim, i, j)
                    return      # arrays/list changed — resume next step


def _apply_flash(sim, i, j, r):
    """Brighten stars near the (mass-weighted) contact point. Uses a max, not a sum, so
    repeated frames during an encounter hold a steady glow that fades after separation."""
    mi, mj = sim.gmass[i], sim.gmass[j]
    cp = (sim.gpos[i] * mi + sim.gpos[j] * mj) / (mi + mj)
    intensity = 1.0 - r / config.FLASH_RADIUS              # stronger as centers close
    dx = sim.pos[:, 0] - cp[0]
    dy = sim.pos[:, 1] - cp[1]
    dist = np.sqrt(dx * dx + dy * dy)
    near = dist < config.FLASH_RADIUS
    if not np.any(near):
        return
    target = (config.FLASH_GAIN * intensity) * (1.0 - dist[near] / config.FLASH_RADIUS)
    sim.flash[near] = np.maximum(sim.flash[near], target.astype(np.float32))


def _merge_pair(sim, i, j):
    """Merge center ``j`` into ``i`` (momentum-conserving) and drop ``j``.

    Stars are not moved — they simply now orbit the single combined center, which is the
    physically sensible outcome and produces a smooth coalescence.
    """
    mi, mj = sim.gmass[i], sim.gmass[j]
    M = mi + mj
    sim.gvel[i] = (sim.gvel[i] * mi + sim.gvel[j] * mj) / M     # conserve momentum
    sim.gpos[i] = (sim.gpos[i] * mi + sim.gpos[j] * mj) / M     # center of mass
    sim.gmass[i] = M

    gi, gj = sim.galaxies[i], sim.galaxies[j]
    sim.galaxy_id[gj.star_start:gj.star_end] = gi.id
    # Let the survivor own both star slices when they are contiguous (the common case).
    if gi.star_end == gj.star_start:
        gi.star_end = gj.star_end
    elif gj.star_end == gi.star_start:
        gi.star_start = gj.star_start

    # Fold mass + black hole into the survivor so effective_mass() still equals gmass[i].
    bh = ((gi.black_hole_mass if gi.has_black_hole else 0.0)
          + (gj.black_hole_mass if gj.has_black_hole else 0.0))
    gi.has_black_hole = bh > 0.0
    gi.black_hole_mass = float(bh)
    gi.mass = float(M - bh)
    gi.position = (float(sim.gpos[i, 0]), float(sim.gpos[i, 1]))
    gi.velocity = (float(sim.gvel[i, 0]), float(sim.gvel[i, 1]))

    keep = [k for k in range(len(sim.galaxies)) if k != j]
    sim.gpos = sim.gpos[keep]
    sim.gvel = sim.gvel[keep]
    sim.gmass = sim.gmass[keep]
    del sim.galaxies[j]

    # A bright burst at the new core.
    dx = sim.pos[:, 0] - sim.gpos[i, 0]
    dy = sim.pos[:, 1] - sim.gpos[i, 1]
    dist = np.sqrt(dx * dx + dy * dy)
    near = dist < config.FLASH_RADIUS
    if np.any(near):
        burst = (config.FLASH_GAIN * 1.3) * (1.0 - dist[near] / config.FLASH_RADIUS)
        sim.flash[near] = np.maximum(sim.flash[near], burst.astype(np.float32))
