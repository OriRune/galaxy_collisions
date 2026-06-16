"""The Simulation: owns galaxies and the flat star particle arrays (guide section 15).

All star particles across every galaxy live in shared numpy arrays so physics can be
vectorized in one pass. Galaxy centers are kept in small parallel arrays. Whenever the set
of galaxies changes (add / remove / regenerate), the flat arrays are rebuilt.
"""

from __future__ import annotations

import numpy as np

from . import generators, physics, effects
from .galaxy import Galaxy
from .. import config


class Simulation:
    def __init__(self):
        self.galaxies: list[Galaxy] = []

        # Flat star arrays (rebuilt by _rebuild).
        self.pos = np.zeros((0, 2), dtype=np.float64)
        self.vel = np.zeros((0, 2), dtype=np.float64)
        self.brightness = np.zeros((0,), dtype=np.float32)
        self.size = np.zeros((0,), dtype=np.float32)
        self.color = np.zeros((0, 3), dtype=np.uint8)
        self.galaxy_id = np.zeros((0,), dtype=np.int32)
        # Transient per-star brightness boost from collisions/merges (decays each frame).
        self.flash = np.zeros((0,), dtype=np.float32)

        # Galaxy-center arrays.
        self.gpos = np.zeros((0, 2), dtype=np.float64)
        self.gvel = np.zeros((0, 2), dtype=np.float64)
        self.gmass = np.zeros((0,), dtype=np.float64)

        # Global controls.
        self.gravity_strength = config.GRAVITY_STRENGTH_DEFAULT
        self.time_scale = config.TIME_SCALE_DEFAULT
        self.is_paused = True
        self.sim_time = 0.0

    # ------------------------------------------------------------------ build
    @property
    def star_count(self) -> int:
        return self.pos.shape[0]

    def add_galaxy(self, g: Galaxy) -> Galaxy:
        self.galaxies.append(g)
        self._rebuild()
        return g

    def remove_galaxy(self, g: Galaxy):
        if g in self.galaxies:
            self.galaxies.remove(g)
            self._rebuild()

    def clear(self):
        self.galaxies.clear()
        self._rebuild()
        self.sim_time = 0.0

    def regenerate(self):
        """Re-run generation for all galaxies (e.g. after a parameter/seed change)."""
        self._rebuild()
        self.sim_time = 0.0

    # ----------------------------------------------------------- snapshot / undo
    def snapshot(self) -> dict:
        """Capture the *exact* live state (mid-collision particle positions included).

        Unlike a saved scene (which stores configurations and regenerates), this copies the
        flat arrays verbatim so ``restore`` reproduces the moment precisely — used for undo.
        """
        gal = []
        for g in self.galaxies:
            d = g.to_dict()
            d["_ss"], d["_se"] = g.star_start, g.star_end
            gal.append(d)
        return dict(
            galaxies=gal,
            pos=self.pos.copy(), vel=self.vel.copy(),
            brightness=self.brightness.copy(), size=self.size.copy(),
            color=self.color.copy(), galaxy_id=self.galaxy_id.copy(),
            flash=self.flash.copy(),
            gpos=self.gpos.copy(), gvel=self.gvel.copy(), gmass=self.gmass.copy(),
            gravity_strength=self.gravity_strength, time_scale=self.time_scale,
            is_paused=self.is_paused, sim_time=self.sim_time,
        )

    def restore(self, snap: dict):
        """Restore a state captured by :meth:`snapshot` (arrays copied back verbatim)."""
        self.galaxies = []
        for d in snap["galaxies"]:
            g = Galaxy.from_dict(d)
            g.star_start, g.star_end = d["_ss"], d["_se"]
            self.galaxies.append(g)
        for name in ("pos", "vel", "brightness", "size", "color", "galaxy_id",
                     "flash", "gpos", "gvel", "gmass"):
            setattr(self, name, snap[name].copy())
        self.gravity_strength = snap["gravity_strength"]
        self.time_scale = snap["time_scale"]
        self.is_paused = snap["is_paused"]
        self.sim_time = snap["sim_time"]

    def load_galaxies(self, galaxies):
        """Replace the scene with the given galaxies and rebuild once."""
        self.galaxies = list(galaxies)
        self._rebuild()
        self.sim_time = 0.0

    def _rebuild(self):
        """Regenerate flat arrays from the current galaxies and their parameters."""
        pos_l, vel_l, br_l, sz_l, col_l, gid_l = [], [], [], [], [], []
        gpos_l, gvel_l, gmass_l = [], [], []

        cursor = 0
        for gx in self.galaxies:
            p, v, b, s, c = generators.generate(gx)
            n = p.shape[0]
            gx.star_start = cursor
            gx.star_end = cursor + n
            cursor += n

            pos_l.append(p)
            vel_l.append(v)
            br_l.append(b)
            sz_l.append(s)
            col_l.append(c)
            gid_l.append(np.full(n, gx.id, dtype=np.int32))

            gpos_l.append(np.asarray(gx.position, dtype=np.float64))
            gvel_l.append(np.asarray(gx.velocity, dtype=np.float64))
            gmass_l.append(gx.effective_mass())

        if pos_l:
            self.pos = np.concatenate(pos_l).astype(np.float64)
            self.vel = np.concatenate(vel_l).astype(np.float64)
            self.brightness = np.concatenate(br_l).astype(np.float32)
            self.size = np.concatenate(sz_l).astype(np.float32)
            self.color = np.concatenate(col_l).astype(np.uint8)
            self.galaxy_id = np.concatenate(gid_l).astype(np.int32)
            self.flash = np.zeros(self.pos.shape[0], dtype=np.float32)
            self.gpos = np.stack(gpos_l).astype(np.float64)
            self.gvel = np.stack(gvel_l).astype(np.float64)
            self.gmass = np.asarray(gmass_l, dtype=np.float64)
        else:
            self.pos = np.zeros((0, 2), dtype=np.float64)
            self.vel = np.zeros((0, 2), dtype=np.float64)
            self.brightness = np.zeros((0,), dtype=np.float32)
            self.size = np.zeros((0,), dtype=np.float32)
            self.color = np.zeros((0, 3), dtype=np.uint8)
            self.galaxy_id = np.zeros((0,), dtype=np.int32)
            self.flash = np.zeros((0,), dtype=np.float32)
            self.gpos = np.zeros((0, 2), dtype=np.float64)
            self.gvel = np.zeros((0, 2), dtype=np.float64)
            self.gmass = np.zeros((0,), dtype=np.float64)

    # ------------------------------------------------------------------ edit
    def set_galaxy_position(self, g: Galaxy, x: float, y: float):
        """Move a galaxy and its stars rigidly (used for drag-to-position)."""
        dx = x - g.position[0]
        dy = y - g.position[1]
        g.position = (x, y)
        i = self.galaxies.index(g)
        if self.gpos.shape[0] > i:
            self.gpos[i] = (x, y)
        if g.star_end > g.star_start:
            self.pos[g.star_start:g.star_end, 0] += dx
            self.pos[g.star_start:g.star_end, 1] += dy

    def set_galaxy_velocity(self, g: Galaxy, vx: float, vy: float):
        """Set a galaxy's bulk velocity, shifting its stars' velocities to match."""
        dvx = vx - g.velocity[0]
        dvy = vy - g.velocity[1]
        g.velocity = (vx, vy)
        i = self.galaxies.index(g)
        if self.gvel.shape[0] > i:
            self.gvel[i] = (vx, vy)
        if g.star_end > g.star_start:
            self.vel[g.star_start:g.star_end, 0] += dvx
            self.vel[g.star_start:g.star_end, 1] += dvy

    def galaxy_at(self, x: float, y: float, pick_radius: float):
        """Return the galaxy whose center is closest within ``pick_radius``, or None."""
        best, best_d = None, pick_radius ** 2
        for i, gx in enumerate(self.galaxies):
            if self.gpos.shape[0] <= i:
                continue
            dx = self.gpos[i, 0] - x
            dy = self.gpos[i, 1] - y
            d2 = dx * dx + dy * dy
            if d2 < best_d:
                best, best_d = gx, d2
        return best

    def bounds(self):
        """Axis-aligned world bounds of all stars, or None if empty."""
        if self.star_count == 0:
            return None
        mn = self.pos.min(axis=0)
        mx = self.pos.max(axis=0)
        return (float(mn[0]), float(mn[1]), float(mx[0]), float(mx[1]))

    # ------------------------------------------------------------------ step
    def update(self, real_dt: float):
        """Advance one frame's worth of simulation respecting pause + time scale."""
        if self.is_paused or self.time_scale <= 0:
            return
        dt = config.DT * self.time_scale
        physics.step(self, dt)
        effects.resolve_collisions(self)
        self.sim_time += dt

    def step_once(self):
        """Advance exactly one base step regardless of pause (frame-by-frame)."""
        dt = config.DT * max(self.time_scale, 1.0)
        physics.step(self, dt)
        effects.resolve_collisions(self)
        self.sim_time += dt
