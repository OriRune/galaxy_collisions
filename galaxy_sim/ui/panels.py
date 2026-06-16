"""Panel layout: top control bar, left creation panel, right selected-galaxy panel.

Widgets are rebuilt from ``app`` state whenever ``app.ui_dirty`` is set, so the panels
always reflect the current mode and selection. Callbacks call back into the ``app``
controller (see main.py) to mutate the simulation.
"""

from __future__ import annotations

import pygame

from .. import config
from ..core.galaxy import GALAXY_TYPES
from .. import presets, scene_io
from .widgets import Label, Button, Toggle, Slider, Dropdown, TextInput


ROW_H = 26
GAP = 12


class Column:
    """Simple vertical layout helper inside a panel."""

    def __init__(self, x, y, w, pad=16):
        self.x = x + pad
        self.y = y + pad
        self.w = w - 2 * pad

    def row(self, h=ROW_H, gap=GAP):
        r = pygame.Rect(self.x, self.y, self.w, h)
        self.y += h + gap
        return r

    def half(self, h=ROW_H, gap=GAP):
        left = pygame.Rect(self.x, self.y, self.w // 2 - 4, h)
        right = pygame.Rect(self.x + self.w // 2 + 4, self.y, self.w // 2 - 4, h)
        self.y += h + gap
        return left, right


class UI:
    def __init__(self, app):
        self.app = app
        self.top = []
        self.left = []
        self.right = []
        self.dropdowns = []

    # ----------------------------------------------------------------- build
    def build(self):
        app = self.app
        self.top, self.left, self.right, self.dropdowns = [], [], [], []
        self._build_top()
        self._build_left()
        self._build_right()

    def _build_top(self):
        app = self.app
        x = config.LEFT_PANEL_W + 10
        y = 8
        h = config.TOP_BAR_H - 16

        def btn(w, text, cb, toggle=None):
            nonlocal x
            b = Button((x, y, w, h), text, cb, toggle_state=toggle)
            x += w + 6
            self.top.append(b)
            return b

        btn(86, "Play/Pause", app.toggle_play,
            toggle=lambda: not app.sim.is_paused)
        btn(56, "Step", app.step_once)
        btn(64, "Reset", app.reset)
        btn(34, "-", app.slower)
        # speed readout label (updated live in draw)
        self._speed_label = Label((x, y, 70, h), "", color=config.COL_TEXT, center=True)
        self.top.append(self._speed_label)
        x += 76
        btn(34, "+", app.faster)
        x += 14
        for m in app.MODES:
            btn(96, m.title(), (lambda mm=m: app.set_mode(mm)),
                toggle=(lambda mm=m: app.mode == mm))

        # Performance tier (star budget) — global, lives at the end of the top bar.
        x += 14
        tiers = list(config.TIERS.keys())
        idx = tiers.index(app.tier) if app.tier in tiers else 0
        tier_dd = Dropdown((x, y, 110, h), "Tier", tiers, idx, app.set_tier)
        self.top.append(tier_dd)
        self.dropdowns.append(tier_dd)

    def _build_left(self):
        app = self.app
        # Content is positioned with a scroll offset so the (often tall) panel can exceed
        # the window height; UI.draw clips to the panel and the wheel scrolls it.
        col = Column(0, config.TOP_BAR_H - app.left_scroll, config.LEFT_PANEL_W)

        # --- global controls (all modes) ---
        spd = 0.0 if app.sim.is_paused else app.sim.time_scale
        self.left.append(Slider(col.row(38), "Speed", 0.0, max(config.SPEED_STEPS), spd,
                                app.set_time_scale, fmt="{:.2f}x"))
        self.left.append(Slider(col.row(38), "Gravity", 0.0, 3.0, app.sim.gravity_strength,
                                app.set_gravity, fmt="{:.2f}x"))
        shot_btn, rec_btn = col.half(28)
        self.left.append(Button(shot_btn, "Screenshot", app.screenshot))
        self.left.append(Button(rec_btn, "Record", app.toggle_record,
                                toggle_state=lambda: app.recording))
        col.y += 8

        if app.mode == "random":
            self.left.append(Label(col.row(), "Random scenarios", color=config.COL_TEXT))
            self.left.append(Button(col.row(34), "One galaxy", lambda: app.reroll("single")))
            self.left.append(Button(col.row(34), "Collision", lambda: app.reroll("collision")))
            self.left.append(Button(col.row(34), "Cluster", lambda: app.reroll("multi")))
            col.y += 6
            self.left.append(Button(col.row(40), "↻  Reroll", app.reroll_same))
            col.y += 6
            self.left.append(Label(col.row(18), "Seed (Enter to apply)",
                                   color=config.COL_TEXT_DIM))
            seed_in, go_btn = col.half(30)
            ti = TextInput(seed_in, app._last_seed, app.set_scenario_seed, numeric=True)
            self.left.append(ti)
            self.left.append(Button(go_btn, "Go", lambda t=ti: app.set_scenario_seed(t.text)))
            self._finish_left(col)
            return

        self.left.append(Label(col.row(), "Create galaxy", color=config.COL_TEXT))

        dd = Dropdown(col.row(30), "Type", GALAXY_TYPES,
                      GALAXY_TYPES.index(app.draft.type), app.set_type)
        self.left.append(dd)
        self.dropdowns.append(dd)
        col.y += 4

        self.left.append(Slider(col.row(40), "Stars", config.MIN_STARS, 20000,
                                app.draft.star_count, app.set_stars, integer=True,
                                fmt="{:.0f}"))
        self.left.append(Slider(col.row(40), "Size", config.RADIUS_MIN, config.RADIUS_MAX,
                                app.draft.radius, app.set_radius, fmt="{:.0f}"))
        self.left.append(Slider(col.row(40), "Arms", config.ARMS_MIN, config.ARMS_MAX,
                                app.draft.arm_count, app.set_arms, integer=True))
        self.left.append(Slider(col.row(40), "Mass", config.MASS_MIN, config.MASS_MAX,
                                app.draft.mass, app.set_mass, fmt="{:.0f}"))
        self.left.append(Slider(col.row(40), "Spin", config.SPIN_MIN, config.SPIN_MAX,
                                app.draft.rotation_speed, app.set_spin, fmt="{:.2f}"))

        self.left.append(Label(col.row(18), "Seed (Enter to apply)", color=config.COL_TEXT_DIM))
        seed_in, rnd_btn = col.half(30)
        self.left.append(TextInput(seed_in, app.draft.seed, app.set_draft_seed, numeric=True))
        self.left.append(Button(rnd_btn, "Randomize", app.randomize_seed))

        self.left.append(Toggle(col.row(), "Black hole", app.draft.has_black_hole,
                                app.set_black_hole))

        if app.mode in ("collision", "builder"):
            self.left.append(Button(col.row(36), "+  Add galaxy", app.add_from_draft))
        if app.mode == "builder":
            self.left.append(Button(col.row(32), "Save as preset", app.save_draft_preset))

        col.y += 6
        self.left.append(Label(col.row(20), "Presets", color=config.COL_TEXT))
        for name in presets.BUILTIN_PRESETS:
            self.left.append(Button(col.row(28), name, (lambda n=name: app.apply_preset(n))))
        user = presets.list_user_presets()
        if user:
            self.left.append(Label(col.row(20), "Saved", color=config.COL_TEXT_DIM))
            for stem in user:
                self.left.append(Button(col.row(26), stem,
                                        (lambda s=stem: app.load_user_preset(s))))

        col.y += 6
        self.left.append(Label(col.row(20), "Scenes", color=config.COL_TEXT))
        self.left.append(Button(col.row(30), "Save scene", app.save_scene))
        for stem in scene_io.list_scenes():
            self.left.append(Button(col.row(26), stem, (lambda s=stem: app.load_scene(s))))

        self._finish_left(col)

    def _finish_left(self, col):
        """Record total content height so the app can clamp the scroll offset."""
        # col.y already includes the scroll offset; add it back for the true content height.
        self.app.left_content_h = (col.y + self.app.left_scroll) - config.TOP_BAR_H + 16

    def _build_right(self):
        app = self.app
        if app.selected is None:
            return
        x = config.WINDOW_W - config.RIGHT_PANEL_W
        col = Column(x, config.TOP_BAR_H, config.RIGHT_PANEL_W)
        g = app.selected
        self.right.append(Label(col.row(), f"Selected: {g.type}", color=config.COL_TEXT))
        self.right.append(Label(col.row(20), g.name, color=config.COL_TEXT_DIM))
        col.y += 4
        self.right.append(Slider(col.row(40), "Mass", config.MASS_MIN, config.MASS_MAX,
                                 g.mass, app.set_selected_mass, fmt="{:.0f}"))
        self.right.append(Slider(col.row(40), "Scale", 0.4, 2.5, g.scale,
                                 app.set_selected_scale, fmt="{:.2f}"))
        self.right.append(Slider(col.row(40), "Spin", config.SPIN_MIN, config.SPIN_MAX,
                                 g.rotation_speed, app.set_selected_spin, fmt="{:.2f}"))
        self.right.append(Toggle(col.row(), "Black hole", g.has_black_hole,
                                 app.set_selected_black_hole))
        col.y += 6
        self.right.append(Button(col.row(32), "Save as preset", app.save_selected_preset))
        self.right.append(Button(col.row(32), "Delete galaxy", app.delete_selected))

    # ----------------------------------------------------------------- events
    def handle_event(self, event, mouse):
        # Dropdown option lists take priority while open.
        for dd in self.dropdowns:
            if dd.open and dd.handle_event(event, mouse):
                self.app.ui_dirty = True
                return True
        for w in (*self.top, *self.left, *self.right):
            if w.handle_event(event, mouse):
                return True
        return False

    def point_in_panels(self, mouse):
        x, y = mouse
        if y < config.TOP_BAR_H:
            return True
        if x < config.LEFT_PANEL_W:
            return True
        if self.app.selected is not None and x > config.WINDOW_W - config.RIGHT_PANEL_W:
            return True
        # an open dropdown's list extends into the viewport
        for dd in self.dropdowns:
            if dd.open:
                for r in dd._option_rects():
                    if r.collidepoint(mouse):
                        return True
        return False

    # ----------------------------------------------------------------- draw
    def draw(self, surf, font, mouse):
        app = self.app
        # panel backgrounds
        pygame.draw.rect(surf, config.COL_PANEL, (0, 0, config.WINDOW_W, config.TOP_BAR_H))
        pygame.draw.rect(surf, config.COL_PANEL,
                         (0, config.TOP_BAR_H, config.LEFT_PANEL_W,
                          config.WINDOW_H - config.TOP_BAR_H))
        if app.selected is not None:
            pygame.draw.rect(surf, config.COL_PANEL,
                             (config.WINDOW_W - config.RIGHT_PANEL_W, config.TOP_BAR_H,
                              config.RIGHT_PANEL_W, config.WINDOW_H - config.TOP_BAR_H))
        # edges
        pygame.draw.line(surf, config.COL_PANEL_EDGE, (0, config.TOP_BAR_H),
                         (config.WINDOW_W, config.TOP_BAR_H))
        pygame.draw.line(surf, config.COL_PANEL_EDGE, (config.LEFT_PANEL_W, config.TOP_BAR_H),
                         (config.LEFT_PANEL_W, config.WINDOW_H))

        # live speed label
        if hasattr(self, "_speed_label"):
            spd = app.sim.time_scale
            self._speed_label.text = "Pause" if app.sim.is_paused else f"{spd:.2f}x"

        for w in (*self.top, *self.right):
            w.draw(surf, font, mouse)
        # left panel content is scrollable -> clip it to the panel so it can't overdraw
        # the top bar or spill into the viewport.
        clip = pygame.Rect(0, config.TOP_BAR_H, config.LEFT_PANEL_W,
                           config.WINDOW_H - config.TOP_BAR_H)
        surf.set_clip(clip)
        for w in self.left:
            w.draw(surf, font, mouse)
        surf.set_clip(None)
        # dropdown option lists on top
        for dd in self.dropdowns:
            dd.draw_overlay(surf, font, mouse)
