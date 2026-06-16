"""Galaxy data model (guide section 15).

A ``Galaxy`` holds the *parameters* and *seed* that fully describe how to procedurally
generate its stars. The actual star particle arrays live in the ``Simulation`` as flat
numpy arrays for vectorized physics; each galaxy records the index slice it owns there.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field, asdict
from typing import Optional

import numpy as np

# Galaxy types supported in the first release (guide section 7).
GALAXY_TYPES = ["spiral", "barred", "elliptical", "irregular", "dwarf"]

_id_counter = itertools.count(1)


def next_galaxy_id() -> int:
    return next(_id_counter)


@dataclass
class Galaxy:
    """A procedurally-generated galaxy and its simulation state.

    Position/velocity are the bulk (center-of-mass) state in world units; the stars are
    generated relative to this and inherit it. ``rotation_direction`` is +1 (CCW) or -1.
    """

    type: str = "spiral"
    seed: int = 0
    name: str = "Galaxy"

    # Bulk kinematics (world units).
    position: tuple[float, float] = (0.0, 0.0)
    velocity: tuple[float, float] = (0.0, 0.0)

    # Structure.
    rotation_direction: int = 1
    rotation_speed: float = 1.0
    mass: float = 9000.0
    radius: float = 260.0
    scale: float = 1.0
    star_count: int = 3000
    arm_count: int = 3

    # Optional central black hole (guide section 7).
    has_black_hole: bool = False
    black_hole_mass: float = 0.0

    # Color tint bias (0..1) blended with the global star tint for subtle variety.
    hue_bias: float = 0.0

    # Assigned at construction / by the simulation.
    id: int = field(default_factory=next_galaxy_id)

    # Index range [start, end) into the simulation's flat star arrays. Set by Simulation.
    star_start: int = 0
    star_end: int = 0

    def effective_mass(self) -> float:
        """Total gravitating mass of the center, including any black hole."""
        return self.mass + (self.black_hole_mass if self.has_black_hole else 0.0)

    def to_dict(self) -> dict:
        d = asdict(self)
        # Drop runtime-only fields; presets reproduce from params + seed.
        for k in ("id", "star_start", "star_end"):
            d.pop(k, None)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Galaxy":
        allowed = {f for f in cls.__dataclass_fields__ if f not in ("id", "star_start", "star_end")}
        clean = {k: v for k, v in d.items() if k in allowed}
        # tuples survive JSON as lists.
        if "position" in clean:
            clean["position"] = tuple(clean["position"])
        if "velocity" in clean:
            clean["velocity"] = tuple(clean["velocity"])
        return cls(**clean)
