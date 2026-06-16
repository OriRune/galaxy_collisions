"""Built-in galaxy presets (guide section 17) and save/load of user favorites.

A preset is just a galaxy's parameters + seed; the same seed reproduces the same galaxy
(guide section 8). User presets are stored as JSON files under ``presets/``.
"""

from __future__ import annotations

import json
import os
import re

from .core.galaxy import Galaxy

PRESET_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "presets")


# Built-in single-galaxy presets. Values chosen to look attractive immediately.
BUILTIN_PRESETS: dict[str, dict] = {
    "Classic Spiral": dict(type="spiral", star_count=9000, radius=300, arm_count=4,
                           mass=11000, rotation_speed=1.0, seed=101),
    "Barred Spiral": dict(type="barred", star_count=10000, radius=320, arm_count=2,
                          mass=12000, rotation_speed=1.0, seed=202),
    "Soft Elliptical": dict(type="elliptical", star_count=8000, radius=240,
                            mass=10000, rotation_speed=0.3, seed=303),
    "Dwarf Companion": dict(type="dwarf", star_count=2500, radius=110, mass=2500,
                            rotation_speed=0.6, seed=404),
    "Chaotic Irregular": dict(type="irregular", star_count=6000, radius=240,
                              mass=6000, rotation_speed=0.5, seed=505),
}


def builtin_galaxy(name: str) -> Galaxy:
    return Galaxy(name=name, **BUILTIN_PRESETS[name])


# --------------------------------------------------------------------------- IO
def _ensure_dir():
    os.makedirs(PRESET_DIR, exist_ok=True)


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "preset"


def save_preset(galaxy: Galaxy, name: str) -> str:
    """Save a galaxy's parameters as a named user preset; returns the file path."""
    _ensure_dir()
    data = galaxy.to_dict()
    data["name"] = name
    path = os.path.join(PRESET_DIR, _safe_name(name) + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return path


def list_user_presets() -> list[str]:
    if not os.path.isdir(PRESET_DIR):
        return []
    out = []
    for fn in sorted(os.listdir(PRESET_DIR)):
        if fn.endswith(".json"):
            out.append(fn[:-5])
    return out


def load_preset(file_stem: str) -> Galaxy:
    path = os.path.join(PRESET_DIR, file_stem + ".json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return Galaxy.from_dict(data)
