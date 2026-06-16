"""Save / load whole *scenes* (every galaxy + global settings), not just one galaxy.

A scene stores each galaxy's parameters together with its current bulk position and
velocity (kept in sync by the physics step), plus the global gravity/time settings. On
load the galaxies are regenerated from those configurations — so a scene captures a *setup*
to replay, not the exact mid-collision particle state (use undo for that). Scenes live as
JSON under ``scenes/`` alongside the single-galaxy ``presets/``.
"""

from __future__ import annotations

import json
import os
import re

from .core.galaxy import Galaxy

SCENE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scenes")
SCENE_VERSION = 1


def _ensure_dir():
    os.makedirs(SCENE_DIR, exist_ok=True)


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "scene"


def scene_to_dict(sim) -> dict:
    """Serialize the live simulation to a plain dict (galaxies + global settings)."""
    return {
        "version": SCENE_VERSION,
        "gravity_strength": float(sim.gravity_strength),
        "time_scale": float(sim.time_scale),
        "galaxies": [g.to_dict() for g in sim.galaxies],
    }


def apply_scene(sim, data: dict):
    """Rebuild ``sim`` from a scene dict produced by :func:`scene_to_dict`."""
    galaxies = [Galaxy.from_dict(g) for g in data.get("galaxies", [])]
    sim.load_galaxies(galaxies)
    sim.gravity_strength = float(data.get("gravity_strength", sim.gravity_strength))
    sim.time_scale = float(data.get("time_scale", sim.time_scale))


# --------------------------------------------------------------------------- IO
def save_scene(sim, name: str) -> str:
    """Save the current scene as a named JSON file; returns the file path."""
    _ensure_dir()
    data = scene_to_dict(sim)
    data["name"] = name
    path = os.path.join(SCENE_DIR, _safe_name(name) + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return path


def list_scenes() -> list[str]:
    if not os.path.isdir(SCENE_DIR):
        return []
    return [fn[:-5] for fn in sorted(os.listdir(SCENE_DIR)) if fn.endswith(".json")]


def load_scene(file_stem: str) -> dict:
    path = os.path.join(SCENE_DIR, file_stem + ".json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
