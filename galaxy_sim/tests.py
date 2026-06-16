"""Headless smoke tests (no window). Run:  python -m galaxy_sim.tests

Guards the core invariants from the development guide:
  * seeded generation is reproducible (guide section 8)
  * every generator yields finite, correctly-shaped arrays
  * a single galaxy stays bound and finite over time (guide section 19 "fly-apart" risk)
  * camera world<->screen is an exact round-trip
  * presets save/load and reproduce identical stars
"""

from __future__ import annotations

import os
import tempfile

import numpy as np

from .core.galaxy import Galaxy, GALAXY_TYPES
from .core.simulation import Simulation
from .core import generators
from .render.camera import Camera
from . import presets


def check(name, cond):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}")
    if not cond:
        raise AssertionError(name)


def test_determinism():
    a = generators.generate(Galaxy(type="spiral", seed=42, star_count=2000, arm_count=3))
    b = generators.generate(Galaxy(type="spiral", seed=42, star_count=2000, arm_count=3))
    check("spiral determinism (positions)", np.array_equal(a[0], b[0]))
    check("spiral determinism (velocities)", np.array_equal(a[1], b[1]))
    c = generators.generate(Galaxy(type="spiral", seed=43, star_count=2000, arm_count=3))
    check("different seed differs", not np.array_equal(a[0], c[0]))


def test_generators():
    for t in GALAXY_TYPES:
        g = Galaxy(type=t, seed=7, star_count=1500)
        pos, vel, br, sz, col = generators.generate(g)
        check(f"{t}: star count", pos.shape == (1500, 2))
        check(f"{t}: finite pos/vel", np.isfinite(pos).all() and np.isfinite(vel).all())
        check(f"{t}: color shape/dtype", col.shape == (1500, 3) and col.dtype == np.uint8)
        check(f"{t}: brightness in range", float(br.min()) >= 0 and float(br.max()) < 5)


def test_stability():
    sim = Simulation()
    sim.add_galaxy(Galaxy(type="spiral", seed=1, star_count=3000, radius=260, mass=9000))
    sim.is_paused = False
    rel0 = np.hypot(*(sim.pos - sim.gpos[0]).T)
    r0 = float(rel0.mean())
    for _ in range(800):
        sim.update(0.016)
    rel1 = np.hypot(*(sim.pos - sim.gpos[0]).T)
    r1 = float(rel1.mean())
    check("positions finite after 800 steps", bool(np.isfinite(sim.pos).all()))
    # mean radius should stay within a sane band (not collapse, not explode)
    check(f"galaxy stays bound (r {r0:.0f}->{r1:.0f})", 0.5 * r0 < r1 < 2.0 * r0)


def test_collision_finite():
    from . import scenarios
    sim = Simulation()
    scenarios.collision(sim, 6000, seed=5)
    sim.is_paused = False
    for _ in range(500):
        sim.update(0.016)
    check("collision stays finite", bool(np.isfinite(sim.pos).all()))


def test_camera_roundtrip():
    cam = Camera((250, 48, 780, 752))
    cam.center = np.array([123.0, -45.0])
    cam.zoom = 0.73
    pts = np.array([[0.0, 0.0], [100.0, 200.0], [-300.0, 50.0]])
    back = cam.screen_to_world(cam.world_to_screen(pts))
    check("camera round-trip", np.allclose(pts, back, atol=1e-6))


def test_preset_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        old = presets.PRESET_DIR
        presets.PRESET_DIR = d
        try:
            g = Galaxy(type="barred", seed=999, star_count=1234, arm_count=2,
                       mass=12345, radius=222)
            presets.save_preset(g, "My Test")
            check("preset listed", "My_Test" in presets.list_user_presets())
            g2 = presets.load_preset("My_Test")
            a = generators.generate(g)
            b = generators.generate(g2)
            check("preset reproduces identical stars", np.array_equal(a[0], b[0]))
        finally:
            presets.PRESET_DIR = old


def test_snapshot_restore():
    """A snapshot taken mid-run restores the exact particle state."""
    from . import scenarios
    sim = Simulation()
    scenarios.collision(sim, 4000, seed=7)
    sim.is_paused = False
    for _ in range(120):
        sim.update(0.016)
    snap = sim.snapshot()
    pos_at_snap = sim.pos.copy()
    for _ in range(120):           # diverge
        sim.update(0.016)
    check("state changed after stepping", not np.array_equal(sim.pos, pos_at_snap))
    sim.restore(snap)
    check("restore reproduces positions", np.array_equal(sim.pos, pos_at_snap))
    check("restore reproduces galaxy count", len(sim.galaxies) == len(snap["galaxies"]))


def test_scene_roundtrip():
    """A saved scene reloads to the same galaxy configuration."""
    from . import scene_io
    with tempfile.TemporaryDirectory() as d:
        old = scene_io.SCENE_DIR
        scene_io.SCENE_DIR = d
        try:
            sim = Simulation()
            sim.add_galaxy(Galaxy(type="spiral", seed=11, star_count=2000, mass=9000))
            sim.add_galaxy(Galaxy(type="dwarf", seed=22, star_count=1000, mass=2500,
                                  position=(300.0, 50.0), velocity=(-1.0, 0.5)))
            sim.gravity_strength = 1.4
            scene_io.save_scene(sim, "My Scene")
            check("scene listed", "My_Scene" in scene_io.list_scenes())

            sim2 = Simulation()
            scene_io.apply_scene(sim2, scene_io.load_scene("My_Scene"))
            check("scene galaxy count", len(sim2.galaxies) == 2)
            check("scene star count", sim2.star_count == sim.star_count)
            check("scene gravity restored", abs(sim2.gravity_strength - 1.4) < 1e-9)
            a = generators.generate(sim.galaxies[1])
            b = generators.generate(sim2.galaxies[1])
            check("scene reproduces identical stars", np.array_equal(a[0], b[0]))
        finally:
            scene_io.SCENE_DIR = old


def test_merge_conserves():
    """Merging two cores conserves mass + momentum, drops the count, and flares stars."""
    from .core import effects
    sim = Simulation()
    sim.add_galaxy(Galaxy(type="dwarf", seed=1, star_count=500, mass=4000,
                          position=(-30.0, 0.0), velocity=(2.0, 0.0)))
    sim.add_galaxy(Galaxy(type="dwarf", seed=2, star_count=500, mass=2000,
                          position=(30.0, 0.0), velocity=(-1.0, 0.5)))
    m0 = float(sim.gmass.sum())
    p0 = (sim.gmass[:, None] * sim.gvel).sum(axis=0)
    effects._merge_pair(sim, 0, 1)
    p1 = (sim.gmass[:, None] * sim.gvel).sum(axis=0)
    check("merge drops galaxy count", len(sim.galaxies) == 1)
    check("merge keeps array lengths in sync",
          sim.gpos.shape[0] == 1 and sim.gmass.shape[0] == 1)
    check("merge conserves mass", abs(float(sim.gmass.sum()) - m0) < 1e-6)
    check("merge conserves momentum", np.allclose(p0, p1, atol=1e-6))
    check("merge flares nearby stars", float(sim.flash.max()) > 0.0)


def test_collision_merges():
    """Two close, slow galaxies coalesce within a short run."""
    sim = Simulation()
    sim.add_galaxy(Galaxy(type="dwarf", seed=1, star_count=400, mass=5000,
                          position=(-45.0, 0.0)))
    sim.add_galaxy(Galaxy(type="dwarf", seed=2, star_count=400, mass=5000,
                          position=(45.0, 0.0)))
    sim.is_paused = False
    merged = False
    for _ in range(1000):
        sim.update(0.016)
        if len(sim.galaxies) == 1:
            merged = True
            break
    check("close slow galaxies merge", merged)
    check("merged scene finite", bool(np.isfinite(sim.pos).all()))


def main():
    test_determinism()
    test_generators()
    test_stability()
    test_collision_finite()
    test_camera_roundtrip()
    test_preset_roundtrip()
    test_snapshot_restore()
    test_scene_roundtrip()
    test_merge_conserves()
    test_collision_merges()
    print("\nAll tests passed.")


if __name__ == "__main__":
    main()
