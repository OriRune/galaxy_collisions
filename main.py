"""Galaxia — a calm 2D galaxy physics sandbox.

Run:  python main.py

Controls:
  Space ............ play / pause
  N ................ step one frame (when paused)
  R ................ reset current scene
  A ................ toggle auto-camera
  T ................ toggle star trails
  H ................ toggle help line
  0 ................ reset camera
  mouse wheel ...... zoom        right-drag ... pan
  left-drag galaxy . move it     shift+drag ... set its velocity vector
  [ / ] ............ gravity down / up
"""

from __future__ import annotations

import os
import sys
import time
import random

import numpy as np
import pygame

from galaxy_sim import config, presets, scenarios, scene_io
from galaxy_sim.core.galaxy import Galaxy, GALAXY_TYPES
from galaxy_sim.core.simulation import Simulation
from galaxy_sim.render.camera import Camera
from galaxy_sim.render.renderer import Renderer
from galaxy_sim.ui.panels import UI
from galaxy_sim.ui import hud


def make_renderer(size):
    """Create the configured render backend, falling back to numpy if GPU is unavailable."""
    if config.RENDER_BACKEND == "gpu":
        try:
            from galaxy_sim.render.gpu_renderer import GpuRenderer
            r = GpuRenderer(size)
            print("[galaxia] GPU render backend active (moderngl).")
            return r
        except Exception as exc:                       # missing dep, no GL context, etc.
            print(f"[galaxia] GPU backend unavailable ({exc}); using numpy renderer.")
    return Renderer(size)


class App:
    MODES = ["single", "collision", "builder", "random"]

    def __init__(self):
        pygame.init()
        pygame.display.set_caption(config.WINDOW_TITLE)
        self.screen = pygame.display.set_mode((config.WINDOW_W, config.WINDOW_H))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Segoe UI", 15)
        self.font_small = pygame.font.SysFont("Segoe UI", 13)

        self.viewport = self._compute_viewport()
        self.camera = Camera(self.viewport.copy())
        self.renderer = make_renderer(self.viewport.size)
        self.sim = Simulation()

        self.tier = config.DEFAULT_TIER
        self.mode = "single"
        self.selected: Galaxy | None = None
        self.draft = Galaxy(type="spiral", seed=101, star_count=config.TIERS[self.tier],
                            radius=config.DEFAULT_RADIUS, mass=config.DEFAULT_MASS,
                            arm_count=config.DEFAULT_ARMS)

        self.fps = 0.0
        self.show_help = True
        self.ui_dirty = True
        self.running = True

        # drag state
        self._drag_galaxy = None
        self._drag_mode = None          # "move" | "velocity"
        self._panning = False
        self._last_mouse = (0, 0)

        # undo: a bounded stack of faithful sim snapshots
        self._undo_stack = []
        self._last_scenario = "collision"
        self._last_seed = 0

        # left-panel scroll (the panel can be taller than the window)
        self.left_scroll = 0
        self.left_content_h = 0

        # capture / export
        self.recording = False
        self._rec_dir = None
        self._rec_frame = 0
        self._last_star_surf = None
        self._toast = ""
        self._toast_until = 0

        # scrub / rewind history (periodic faithful snapshots while playing)
        self._history = []          # list of (sim_time, snapshot)
        self._hist_interval = 0.3   # sim-seconds between recorded snapshots
        self._hist_max = 45
        self._scrubbing = False
        self._scrub_index = 0

        self.ui = UI(self)

        # Open on an attractive default: a spinning classic spiral.
        self.apply_preset("Classic Spiral")
        self.sim.is_paused = False
        self.camera.auto = True

    # ------------------------------------------------------------- layout
    def _compute_viewport(self):
        right = config.RIGHT_PANEL_W if self.selected_present() else 0
        return pygame.Rect(config.LEFT_PANEL_W,
                           config.TOP_BAR_H,
                           config.WINDOW_W - config.LEFT_PANEL_W - right,
                           config.WINDOW_H - config.TOP_BAR_H)

    def selected_present(self):
        return getattr(self, "selected", None) is not None

    def _refresh_viewport(self):
        self.viewport = self._compute_viewport()
        self.camera.set_viewport(self.viewport.copy())
        self.renderer.resize(self.viewport.size)

    def scroll_left(self, wheel_y):
        """Scroll the (possibly tall) left panel; clamped to its content height."""
        panel_h = config.WINDOW_H - config.TOP_BAR_H
        max_scroll = max(0, self.left_content_h - panel_h)
        self.left_scroll = int(min(max_scroll, max(0, self.left_scroll - wheel_y * 40)))
        self.ui_dirty = True

    # ------------------------------------------------------------- modes
    def set_mode(self, mode):
        if mode == self.mode and mode in ("collision", "builder"):
            return
        self._push_undo()
        self.mode = mode
        self.selected = None
        if mode == "single":
            self.sync_single()
        elif mode == "random":
            self.reroll(self._last_scenario)
        # builder/collision keep current scene
        self.ui_dirty = True

    def sync_single(self):
        """In single mode the scene is exactly one galaxy mirroring the draft."""
        self.sim.clear()
        g = self._galaxy_from_draft(position=(0.0, 0.0))
        self.sim.add_galaxy(g)
        self.selected = None
        self.camera.auto = True

    def _galaxy_from_draft(self, position=None, velocity=None):
        d = self.draft.to_dict()
        g = Galaxy.from_dict(d)
        if position is not None:
            g.position = position
        if velocity is not None:
            g.velocity = velocity
        return g

    # ------------------------------------------------------------- draft setters
    def _draft_changed(self):
        if self.mode == "single":
            self.sync_single()

    def set_type(self, t):
        self.draft.type = t
        self.ui_dirty = True
        self._draft_changed()

    def set_stars(self, v):
        self.draft.star_count = int(np.clip(v, config.MIN_STARS, config.MAX_STARS))
        self._draft_changed()

    def set_radius(self, v):
        self.draft.radius = float(v)
        self._draft_changed()

    def set_arms(self, v):
        self.draft.arm_count = int(v)
        self._draft_changed()

    def set_mass(self, v):
        self.draft.mass = float(v)
        self._draft_changed()

    def set_spin(self, v):
        self.draft.rotation_speed = float(v)
        self._draft_changed()

    def set_black_hole(self, v):
        self.draft.has_black_hole = bool(v)
        self.draft.black_hole_mass = 3000.0 if v else 0.0
        self._draft_changed()

    def randomize_seed(self):
        self.draft.seed = random.randint(0, 1_000_000)
        self.ui_dirty = True
        self._draft_changed()

    def set_draft_seed(self, text):
        try:
            self.draft.seed = max(0, int(text))
        except (ValueError, TypeError):
            return
        self.ui_dirty = True
        self._draft_changed()

    def set_tier(self, tier):
        """Pick a performance tier; updates the default star budget for new galaxies."""
        if tier not in config.TIERS:
            return
        self.tier = tier
        self.draft.star_count = int(np.clip(config.TIERS[tier],
                                            config.MIN_STARS, config.MAX_STARS))
        self.ui_dirty = True
        self._draft_changed()

    # ------------------------------------------------------------- global controls
    def set_time_scale(self, v):
        v = float(v)
        if v <= 0:
            self.sim.is_paused = True
        else:
            self.sim.is_paused = False
            self.sim.time_scale = v

    def set_gravity(self, v):
        self.sim.gravity_strength = float(np.clip(v, 0.0, 3.0))

    # ------------------------------------------------------------- presets
    def apply_preset(self, name):
        kwargs = presets.BUILTIN_PRESETS[name]
        self.draft = Galaxy(name=name, **kwargs)
        if self.mode == "random":
            self.mode = "single"
        if self.mode in ("collision", "builder"):
            self.add_from_draft()
        else:
            self.sync_single()
        self.ui_dirty = True

    def load_user_preset(self, stem):
        g = presets.load_preset(stem)
        self.draft = g
        if self.mode in ("collision", "builder"):
            self.add_from_draft()
        else:
            self.sync_single()
        self.ui_dirty = True

    def save_draft_preset(self):
        name = self._auto_preset_name(self.draft)
        presets.save_preset(self.draft, name)
        self.ui_dirty = True

    def save_selected_preset(self):
        if self.selected:
            name = self._auto_preset_name(self.selected)
            presets.save_preset(self.selected, name)
            self.ui_dirty = True

    def _auto_preset_name(self, g):
        return f"{g.type}-{g.seed}"

    # ------------------------------------------------------------- add/select/delete
    def add_from_draft(self):
        # place new galaxy near current camera center with a small spread
        cx, cy = self.camera.center
        off = 180 if len(self.sim.galaxies) else 0
        ang = random.uniform(0, 6.28)
        pos = (cx + np.cos(ang) * off, cy + np.sin(ang) * off)
        g = self._galaxy_from_draft(position=pos)
        self.sim.add_galaxy(g)
        self.select(g)

    def select(self, g):
        self.selected = g
        self._refresh_viewport()
        self.ui_dirty = True

    def deselect(self):
        if self.selected is not None:
            self.selected = None
            self._refresh_viewport()
            self.ui_dirty = True

    def delete_selected(self):
        if self.selected:
            self._push_undo()
            self.sim.remove_galaxy(self.selected)
            self.selected = None
            self._refresh_viewport()
            self.ui_dirty = True

    # selected galaxy setters (require regenerate for structural params)
    def set_selected_mass(self, v):
        if self.selected:
            self.selected.mass = float(v)
            self.sim.regenerate()

    def set_selected_scale(self, v):
        if self.selected:
            self.selected.scale = float(v)
            self.sim.regenerate()

    def set_selected_spin(self, v):
        if self.selected:
            self.selected.rotation_speed = float(v)
            self.sim.regenerate()

    def set_selected_black_hole(self, v):
        if self.selected:
            self.selected.has_black_hole = bool(v)
            self.selected.black_hole_mass = 3000.0 if v else 0.0
            self.sim.regenerate()

    # ------------------------------------------------------------- scenarios
    def reroll(self, kind, seed=None):
        self._push_undo()
        self._last_scenario = kind
        if seed is None:
            seed = random.randint(0, 1_000_000)
        self._last_seed = seed
        total = config.TIERS[self.tier]
        getattr(scenarios, kind)(self.sim, total, seed=seed)
        self.selected = None
        self.mode = "random"
        self.camera.auto = True
        self.sim.is_paused = False
        self.renderer.clear_trails()
        self._refresh_viewport()
        self.ui_dirty = True

    def reroll_same(self):
        self.reroll(self._last_scenario)

    def set_scenario_seed(self, text):
        """Replay the current scenario kind with an explicit seed (reproducibility)."""
        try:
            seed = max(0, int(text))
        except (ValueError, TypeError):
            return
        self.reroll(self._last_scenario, seed=seed)

    # ------------------------------------------------------------- undo & scenes
    def _push_undo(self):
        self._undo_stack.append(self.sim.snapshot())
        if len(self._undo_stack) > 16:
            self._undo_stack.pop(0)

    def undo(self):
        if not self._undo_stack:
            return
        self.sim.restore(self._undo_stack.pop())
        self.selected = None
        self.renderer.clear_trails()
        self._refresh_viewport()
        self.ui_dirty = True

    def save_scene(self):
        name = f"scene-{len(self.sim.galaxies)}gal-{random.randint(1000, 9999)}"
        scene_io.save_scene(self.sim, name)
        self.ui_dirty = True

    def load_scene(self, stem):
        self._push_undo()
        scene_io.apply_scene(self.sim, scene_io.load_scene(stem))
        self.mode = "builder"      # loaded scenes are editable
        self.selected = None
        self.camera.auto = True
        self.renderer.clear_trails()
        self._refresh_viewport()
        self.ui_dirty = True

    # ------------------------------------------------------------- capture / export
    def _captures_dir(self):
        base = os.path.dirname(os.path.abspath(__file__))
        d = os.path.join(base, config.CAPTURE_DIR_NAME)
        os.makedirs(d, exist_ok=True)
        return d

    def _toast_msg(self, text, secs=2.5):
        self._toast = text
        self._toast_until = pygame.time.get_ticks() + int(secs * 1000)

    def screenshot(self):
        """Save the current viewport art (no panels/HUD) as a timestamped PNG."""
        surf = self._last_star_surf or self.renderer.render(self.sim, self.camera, 0.016)
        name = time.strftime("galaxia_%Y%m%d_%H%M%S.png")
        pygame.image.save(surf, os.path.join(self._captures_dir(), name))
        self._toast_msg(f"Saved {name}")

    def toggle_record(self):
        if self.recording:
            self.recording = False
            self._toast_msg(f"Recording stopped ({self._rec_frame} frames)")
        else:
            self._rec_dir = os.path.join(self._captures_dir(),
                                         time.strftime("rec_%Y%m%d_%H%M%S"))
            os.makedirs(self._rec_dir, exist_ok=True)
            self._rec_frame = 0
            self.recording = True
            self._toast_msg("Recording… (O to stop)")

    def _record_frame(self):
        if self.recording and self._last_star_surf is not None:
            path = os.path.join(self._rec_dir, f"f{self._rec_frame:06d}.png")
            pygame.image.save(self._last_star_surf, path)
            self._rec_frame += 1

    # ------------------------------------------------------------- scrub / rewind
    def _record_history(self):
        if self.sim.is_paused or self._scrubbing:
            return
        if (not self._history
                or (self.sim.sim_time - self._history[-1][0]) >= self._hist_interval):
            self._history.append((self.sim.sim_time, self.sim.snapshot()))
            if len(self._history) > self._hist_max:
                self._history.pop(0)
            self._scrub_index = len(self._history) - 1

    def scrub(self, direction):
        """Step back/forward through recorded history (pauses the sim while scrubbing)."""
        if not self._history:
            return
        if not self._scrubbing:
            self._scrubbing = True
            self.sim.is_paused = True
            self._scrub_index = len(self._history) - 1
        self._scrub_index = int(np.clip(self._scrub_index + direction,
                                        0, len(self._history) - 1))
        self.sim.restore(self._history[self._scrub_index][1])
        self.renderer.clear_trails()
        self.selected = None
        self._refresh_viewport()
        self.ui_dirty = True

    # ------------------------------------------------------------- transport
    def toggle_play(self):
        if self._scrubbing:
            # resume live from the scrubbed moment; the rewound-past "future" is dropped
            self._history = self._history[:self._scrub_index + 1]
            self._scrubbing = False
            self.sim.is_paused = False
            return
        self.sim.is_paused = not self.sim.is_paused

    def step_once(self):
        self.sim.step_once()

    def reset(self):
        self.sim.regenerate()
        self.renderer.clear_trails()
        self.camera.auto = True

    def slower(self):
        self._shift_speed(-1)

    def faster(self):
        self._shift_speed(+1)

    def _shift_speed(self, d):
        steps = config.SPEED_STEPS
        # find nearest current step
        cur = min(range(len(steps)), key=lambda i: abs(steps[i] - self.sim.time_scale))
        cur = int(np.clip(cur + d, 0, len(steps) - 1))
        ts = steps[cur]
        if ts <= 0:
            self.sim.is_paused = True
        else:
            self.sim.is_paused = False
            self.sim.time_scale = ts
        self.ui_dirty = True

    # ------------------------------------------------------------- input
    def handle_event(self, event):
        mouse = pygame.mouse.get_pos()
        if event.type == pygame.QUIT:
            self.running = False
            return
        if self.ui.handle_event(event, mouse):
            return
        if event.type == pygame.KEYDOWN:
            self._handle_key(event)
            return
        # viewport interactions only if not over panels
        over_panel = self.ui.point_in_panels(mouse)
        over_left = (mouse[0] < config.LEFT_PANEL_W and mouse[1] >= config.TOP_BAR_H)
        if event.type == pygame.MOUSEWHEEL and over_left:
            self.scroll_left(event.y)
        elif event.type == pygame.MOUSEWHEEL and not over_panel:
            factor = 1.1 ** event.y
            self.camera.zoom_at(pygame.mouse.get_pos(), factor)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._mouse_down(event, mouse, over_panel)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._mouse_up(event, mouse)
        elif event.type == pygame.MOUSEMOTION:
            self._mouse_motion(event, mouse)

    def _handle_key(self, event):
        k = event.key
        mods = pygame.key.get_mods()
        if (mods & pygame.KMOD_CTRL) and k == pygame.K_z:
            self.undo()
            return
        if (mods & pygame.KMOD_CTRL) and k == pygame.K_s:
            self.save_scene()
            return
        if pygame.K_1 <= k <= pygame.K_4:
            self.set_mode(self.MODES[k - pygame.K_1])
            return
        if k == pygame.K_LEFT:
            self.scrub(-1)
            return
        if k == pygame.K_RIGHT:
            self.scrub(+1)
            return
        if k == pygame.K_p:
            self.screenshot()
            return
        if k == pygame.K_o:
            self.toggle_record()
            return
        if k == pygame.K_SPACE:
            self.toggle_play()
        elif k == pygame.K_n:
            self.step_once()
        elif k == pygame.K_r:
            self.reset()
        elif k == pygame.K_a:
            self.camera.auto = not self.camera.auto
        elif k == pygame.K_t:
            self.renderer.trail_enabled = not self.renderer.trail_enabled
            if not self.renderer.trail_enabled:
                self.renderer.clear_trails()
        elif k == pygame.K_h:
            self.show_help = not self.show_help
        elif k == pygame.K_0:
            self.camera.reset()
        elif k == pygame.K_LEFTBRACKET:
            self.sim.gravity_strength = max(0.0, self.sim.gravity_strength - 0.1)
            self.ui_dirty = True
        elif k == pygame.K_RIGHTBRACKET:
            self.sim.gravity_strength = min(3.0, self.sim.gravity_strength + 0.1)
            self.ui_dirty = True
        elif k == pygame.K_ESCAPE:
            self.deselect()

    def _mouse_down(self, event, mouse, over_panel):
        if over_panel:
            return
        if event.button == 1:
            world = tuple(self.camera.screen_to_world(mouse))
            pick_r = 40 / max(self.camera.zoom, 1e-6)
            g = self.sim.galaxy_at(world[0], world[1], max(pick_r, 30 / self.camera.zoom))
            if g is not None:
                self.select(g)
                self._drag_galaxy = g
                mods = pygame.key.get_mods()
                self._drag_mode = "velocity" if (mods & pygame.KMOD_SHIFT) else "move"
            else:
                self.deselect()
        elif event.button in (2, 3):
            self._panning = True
            self._last_mouse = mouse

    def _mouse_up(self, event, mouse):
        if event.button == 1:
            self._drag_galaxy = None
            self._drag_mode = None
        elif event.button in (2, 3):
            self._panning = False

    def _mouse_motion(self, event, mouse):
        if self._panning:
            dx = mouse[0] - self._last_mouse[0]
            dy = mouse[1] - self._last_mouse[1]
            self.camera.pan_pixels(dx, dy)
            self._last_mouse = mouse
        elif self._drag_galaxy is not None:
            world = self.camera.screen_to_world(mouse)
            g = self._drag_galaxy
            if self._drag_mode == "move":
                self.sim.set_galaxy_position(g, float(world[0]), float(world[1]))
                self.camera.auto = False
            else:  # velocity: vector from galaxy center to cursor
                vx = (float(world[0]) - g.position[0]) * 0.03
                vy = (float(world[1]) - g.position[1]) * 0.03
                self.sim.set_galaxy_velocity(g, vx, vy)

    # ------------------------------------------------------------- loop
    def run(self):
        while self.running:
            dt = self.clock.tick(config.TARGET_FPS) / 1000.0
            self.fps = self.clock.get_fps()
            for event in pygame.event.get():
                self.handle_event(event)

            if self.ui_dirty:
                self.ui.build()
                self.ui_dirty = False

            self.sim.update(dt)
            self._record_history()
            self.camera.update(self.sim, dt)

            self.screen.fill(config.COL_SPACE)
            star_surf = self.renderer.render(self.sim, self.camera, dt)
            self._last_star_surf = star_surf
            self._record_frame()
            self.screen.blit(star_surf, self.viewport.topleft)
            self._draw_overlays()

            self.ui.draw(self.screen, self.font, pygame.mouse.get_pos())
            hud.draw_hud(self.screen, self.font_small, self)
            if self.show_help:
                hud.draw_help(self.screen, self.font_small, self)

            pygame.display.flip()
        pygame.quit()

    def _draw_overlays(self):
        """Draw galaxy-center markers, selection ring, and velocity vectors."""
        for i, g in enumerate(self.sim.galaxies):
            if self.sim.gpos.shape[0] <= i:
                continue
            sp = self.camera.world_to_screen(self.sim.gpos[i])
            if not self.viewport.collidepoint(sp):
                continue
            selected = g is self.selected
            col = config.COL_ACCENT if selected else config.COL_TEXT_DIM
            pygame.draw.circle(self.screen, col, (int(sp[0]), int(sp[1])),
                               9 if selected else 5, 1)
            # velocity vector
            v = self.sim.gvel[i]
            if abs(v[0]) + abs(v[1]) > 0.5:
                end = self.camera.world_to_screen(self.sim.gpos[i] + v * 18)
                pygame.draw.line(self.screen, col, (sp[0], sp[1]), (end[0], end[1]), 1)


def main():
    App().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
