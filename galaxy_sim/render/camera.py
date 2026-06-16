"""Camera: world<->viewport transforms, pan, zoom, and auto-camera (guide section 11).

The viewport is the simulation area (the window minus the side/top panels). World units
map to pixels through a single uniform ``zoom`` and a world-space ``center`` that sits at
the viewport's middle.
"""

from __future__ import annotations

import numpy as np


class Camera:
    def __init__(self, viewport_rect):
        # viewport_rect = (x, y, w, h) in screen pixels
        self.set_viewport(viewport_rect)
        self.center = np.array([0.0, 0.0])   # world point shown at viewport center
        self.zoom = 1.0                       # pixels per world unit
        self.target_center = self.center.copy()
        self.target_zoom = self.zoom
        self.auto = True
        self._fit_tick = 0

    def set_viewport(self, rect):
        self.vx, self.vy, self.vw, self.vh = rect

    # ------------------------------------------------------------- transforms
    def world_to_screen(self, world):
        """world: (..., 2) array or tuple -> screen pixels (float)."""
        w = np.asarray(world, dtype=np.float64)
        sx = (w[..., 0] - self.center[0]) * self.zoom + self.vx + self.vw / 2.0
        sy = (w[..., 1] - self.center[1]) * self.zoom + self.vy + self.vh / 2.0
        return np.stack([sx, sy], axis=-1)

    def screen_to_world(self, screen):
        s = np.asarray(screen, dtype=np.float64)
        wx = (s[..., 0] - self.vx - self.vw / 2.0) / self.zoom + self.center[0]
        wy = (s[..., 1] - self.vy - self.vh / 2.0) / self.zoom + self.center[1]
        return np.stack([wx, wy], axis=-1)

    # ----------------------------------------------------------------- controls
    def pan_pixels(self, dx, dy):
        """Pan by a pixel delta (drag)."""
        self.auto = False
        self.center[0] -= dx / self.zoom
        self.center[1] -= dy / self.zoom
        self.target_center = self.center.copy()

    def zoom_at(self, screen_pt, factor):
        """Zoom toward a screen point (mouse wheel), keeping that point fixed."""
        self.auto = False
        before = self.screen_to_world(screen_pt)
        self.zoom = float(np.clip(self.zoom * factor, 0.02, 40.0))
        self.target_zoom = self.zoom
        after = self.screen_to_world(screen_pt)
        self.center += before - after
        self.target_center = self.center.copy()

    def reset(self):
        self.center = np.array([0.0, 0.0])
        self.target_center = self.center.copy()
        self.zoom = 1.0
        self.target_zoom = 1.0
        self.auto = False

    # --------------------------------------------------------------- auto-camera
    def fit_bounds(self, bounds, margin=1.25, smooth=True):
        """Frame world-space bounds (minx,miny,maxx,maxy) within the viewport."""
        if bounds is None:
            return
        minx, miny, maxx, maxy = bounds
        cx = (minx + maxx) / 2.0
        cy = (miny + maxy) / 2.0
        w = max(maxx - minx, 1.0) * margin
        h = max(maxy - miny, 1.0) * margin
        zoom = min(self.vw / w, self.vh / h)
        zoom = float(np.clip(zoom, 0.02, 40.0))
        self.target_center = np.array([cx, cy])
        self.target_zoom = zoom
        if not smooth:
            self.center = self.target_center.copy()
            self.zoom = self.target_zoom

    def update(self, sim, dt):
        """Ease toward auto-camera targets each frame for calm motion."""
        if self.auto and sim is not None:
            # Recompute world bounds only every other frame: it scans every star, while
            # the easing below keeps motion smooth between refreshes regardless.
            self._fit_tick += 1
            if self._fit_tick % 2 == 1:
                self.fit_bounds(sim.bounds(), smooth=True)
        # critically-damped-ish easing
        k = min(1.0, dt * 3.5)
        self.center += (self.target_center - self.center) * k
        self.zoom += (self.target_zoom - self.zoom) * k
