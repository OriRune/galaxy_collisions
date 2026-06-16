"""Minimal informational overlay (guide section 11 — basic labels only)."""

from __future__ import annotations

import pygame

from .. import config


def draw_hud(surf, font, app):
    """Draw a quiet stats line in the viewport corner."""
    sim = app.sim
    gtype = app.selected.type if app.selected else (app.draft.type if app.draft else "-")
    speed = sim.time_scale if not sim.is_paused else 0.0
    lines = [
        f"FPS {app.fps:4.0f}",
        f"Stars {sim.star_count:,}",
        f"Galaxies {len(sim.galaxies)}",
        f"Speed {speed:.2f}x" + ("  (paused)" if sim.is_paused else ""),
        f"Gravity {sim.gravity_strength:.2f}x",
        f"Selected {gtype}",
    ]
    x = app.viewport.x + 12
    y = app.viewport.y + 10
    for ln in lines:
        img = font.render(ln, True, config.COL_TEXT_DIM)
        surf.blit(img, (x, y))
        y += 18

    # scrub state
    if getattr(app, "_scrubbing", False) and app._history:
        img = font.render(f"◀ SCRUB {app._scrub_index + 1}/{len(app._history)} ▶",
                          True, config.COL_ACCENT)
        surf.blit(img, (x, y)); y += 18

    # recording indicator (top-right of the viewport)
    if getattr(app, "recording", False):
        txt = f"● REC  {app._rec_frame}"
        img = font.render(txt, True, (255, 90, 90))
        surf.blit(img, img.get_rect(topright=(app.viewport.right - 12, app.viewport.y + 10)))

    # transient toast (e.g. "Saved …")
    toast = getattr(app, "_toast", "")
    if toast and pygame.time.get_ticks() < getattr(app, "_toast_until", 0):
        img = font.render(toast, True, config.COL_TEXT)
        surf.blit(img, img.get_rect(midbottom=(app.viewport.centerx,
                                               app.viewport.bottom - 30)))


def draw_help(surf, font, app):
    """Bottom hint line; toggled with H."""
    hint = ("drag = move  ·  shift+drag = velocity  ·  wheel = zoom  ·  right-drag = pan  ·  "
            "space = play/pause  ·  ←/→ = rewind/scrub  ·  1-4 = modes  ·  ctrl+Z = undo  ·  "
            "ctrl+S = save scene  ·  P = screenshot  ·  O = record  ·  A = auto-cam  ·  "
            "T = trails  ·  H = help")
    img = font.render(hint, True, config.COL_TEXT_DIM)
    surf.blit(img, img.get_rect(midbottom=(app.viewport.centerx, app.viewport.bottom - 8)))
