"""Random scenario generation (guide section 12 — Random Scenario Mode).

Each function clears the simulation and fills it with a fresh, attractive arrangement.
Everything is seeded so a scenario can be rerolled or reproduced.
"""

from __future__ import annotations

import numpy as np

from .core.galaxy import Galaxy, GALAXY_TYPES
from . import config


def _rng(seed):
    return np.random.default_rng(seed)


def _stars_for_tier(tier_total: int, fraction: float, rng) -> int:
    n = int(tier_total * fraction)
    return int(np.clip(n, config.MIN_STARS, config.MAX_STARS))


def single(sim, tier_total: int, seed=None):
    """One nicely framed galaxy at the origin."""
    rng = _rng(seed)
    sim.clear()
    gtype = rng.choice(["spiral", "barred", "elliptical", "irregular"])
    g = Galaxy(
        type=gtype,
        seed=int(rng.integers(0, 1_000_000)),
        star_count=_stars_for_tier(tier_total, 1.0, rng),
        radius=float(rng.uniform(220, 360)),
        mass=float(rng.uniform(9000, 14000)),
        arm_count=int(rng.integers(2, 6)),
        rotation_direction=int(rng.choice([-1, 1])),
        rotation_speed=float(rng.uniform(0.8, 1.2)),
        has_black_hole=bool(rng.random() < 0.3),
        black_hole_mass=float(rng.uniform(2000, 5000)),
        hue_bias=float(rng.uniform(0, 0.5)),
        name=f"{gtype.title()}",
    )
    sim.add_galaxy(g)
    return sim


def collision(sim, tier_total: int, seed=None):
    """Two galaxies on a slow, majestic collision course (guide section 17)."""
    rng = _rng(seed)
    sim.clear()
    sep = rng.uniform(420, 620)
    # main galaxy
    main_type = rng.choice(["spiral", "barred"])
    main = Galaxy(
        type=main_type,
        seed=int(rng.integers(0, 1_000_000)),
        star_count=_stars_for_tier(tier_total, 0.62, rng),
        radius=float(rng.uniform(260, 340)),
        mass=float(rng.uniform(11000, 15000)),
        arm_count=int(rng.integers(2, 5)),
        rotation_direction=int(rng.choice([-1, 1])),
        position=(-sep / 2, float(rng.uniform(-60, 60))),
        name="Primary",
        hue_bias=0.2,
    )
    # companion
    comp_type = rng.choice(["dwarf", "elliptical", "spiral"])
    comp = Galaxy(
        type=comp_type,
        seed=int(rng.integers(0, 1_000_000)),
        star_count=_stars_for_tier(tier_total, 0.38, rng),
        radius=float(rng.uniform(120, 220)),
        mass=float(rng.uniform(4000, 8000)),
        arm_count=int(rng.integers(2, 4)),
        rotation_direction=int(rng.choice([-1, 1])),
        position=(sep / 2, float(rng.uniform(-60, 60))),
        name="Companion",
        hue_bias=0.4,
    )
    # Aim them toward each other with a little tangential offset for a graceful swing.
    approach = rng.uniform(8, 16)
    tangential = rng.uniform(-6, 6)
    main.velocity = (approach * 0.4, tangential)
    comp.velocity = (-approach * 0.6, -tangential)
    sim.add_galaxy(main)
    sim.add_galaxy(comp)
    return sim


def multi(sim, tier_total: int, seed=None):
    """A small cluster of 3-4 galaxies drifting in a shared field."""
    rng = _rng(seed)
    sim.clear()
    n = int(rng.integers(3, 5))
    for i in range(n):
        gtype = rng.choice(GALAXY_TYPES)
        ang = rng.uniform(0, 2 * np.pi)
        dist = rng.uniform(250, 520)
        pos = (np.cos(ang) * dist, np.sin(ang) * dist)
        # gentle orbital velocity around the cluster center
        vmag = rng.uniform(4, 9)
        vel = (-np.sin(ang) * vmag, np.cos(ang) * vmag)
        g = Galaxy(
            type=gtype,
            seed=int(rng.integers(0, 1_000_000)),
            star_count=_stars_for_tier(tier_total, 1.0 / n, rng),
            radius=float(rng.uniform(120, 280)),
            mass=float(rng.uniform(4000, 11000)),
            arm_count=int(rng.integers(2, 5)),
            rotation_direction=int(rng.choice([-1, 1])),
            position=pos,
            velocity=vel,
            hue_bias=float(rng.uniform(0, 0.6)),
            name=f"{gtype.title()} {i+1}",
        )
        sim.add_galaxy(g)
    return sim
