"""Lightweight custom UI widgets drawn directly with pygame (guide section 16).

The aesthetic goal is "visually quiet": flat dark panels, soft accent highlights, plain
labels. Widgets are stateful objects with ``handle_event`` and ``draw``. ``handle_event``
returns True when it consumes the event so the viewport can ignore clicks on the UI.
"""

from __future__ import annotations

import pygame

from .. import config


class Widget:
    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.visible = True
        self.enabled = True

    def handle_event(self, event, mouse):
        return False

    def draw(self, surf, font, mouse):
        pass


class Label(Widget):
    def __init__(self, rect, text, color=None, center=False):
        super().__init__(rect)
        self.text = text
        self.color = color or config.COL_TEXT_DIM
        self.center = center

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        img = font.render(self.text, True, self.color)
        if self.center:
            r = img.get_rect(center=self.rect.center)
        else:
            r = img.get_rect(midleft=(self.rect.x, self.rect.centery))
        surf.blit(img, r)


class Button(Widget):
    def __init__(self, rect, text, callback, toggle_state=None):
        super().__init__(rect)
        self.text = text
        self.callback = callback
        # toggle_state: optional callable returning bool for "active" highlight
        self.toggle_state = toggle_state

    def handle_event(self, event, mouse):
        if not (self.visible and self.enabled):
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(mouse):
                self.callback()
                return True
        return False

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        hot = self.rect.collidepoint(mouse)
        active = self.toggle_state() if self.toggle_state else False
        bg = config.COL_ACCENT if active else (config.COL_WIDGET_HOT if hot else config.COL_WIDGET)
        pygame.draw.rect(surf, bg, self.rect, border_radius=6)
        pygame.draw.rect(surf, config.COL_PANEL_EDGE, self.rect, width=1, border_radius=6)
        col = (10, 12, 18) if active else config.COL_TEXT
        img = font.render(self.text, True, col)
        surf.blit(img, img.get_rect(center=self.rect.center))


class Toggle(Widget):
    def __init__(self, rect, label, value, callback):
        super().__init__(rect)
        self.label = label
        self.value = value
        self.callback = callback

    def handle_event(self, event, mouse):
        if not (self.visible and self.enabled):
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(mouse):
            self.value = not self.value
            self.callback(self.value)
            return True
        return False

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        box = pygame.Rect(self.rect.x, self.rect.centery - 9, 18, 18)
        pygame.draw.rect(surf, config.COL_WIDGET, box, border_radius=4)
        pygame.draw.rect(surf, config.COL_PANEL_EDGE, box, width=1, border_radius=4)
        if self.value:
            inner = box.inflate(-6, -6)
            pygame.draw.rect(surf, config.COL_ACCENT, inner, border_radius=3)
        img = font.render(self.label, True, config.COL_TEXT)
        surf.blit(img, img.get_rect(midleft=(box.right + 10, self.rect.centery)))


class TextInput(Widget):
    """A minimal click-to-focus text field. Commits on Enter or when focus is lost.

    Typing never marks the UI dirty, so the widget instance (and its focus) survives
    between frames; only an explicit rebuild replaces it. ``numeric`` restricts input to
    digits, which is all we need for seed entry.
    """

    def __init__(self, rect, text, on_commit, numeric=False, max_len=12):
        super().__init__(rect)
        self.text = str(text)
        self.on_commit = on_commit
        self.numeric = numeric
        self.max_len = max_len
        self.focused = False

    def _commit(self):
        self.on_commit(self.text)

    def handle_event(self, event, mouse):
        if not (self.visible and self.enabled):
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(mouse):
                self.focused = True
                return True
            if self.focused:           # click elsewhere: commit and release focus
                self.focused = False
                self._commit()
            return False
        if self.focused and event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self._commit()
                self.focused = False
            elif event.key == pygame.K_ESCAPE:
                self.focused = False
            elif event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            else:
                ch = event.unicode
                if (ch and ch.isprintable() and len(self.text) < self.max_len
                        and (not self.numeric or ch.isdigit())):
                    self.text += ch
            return True
        return False

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        r = self.rect
        bg = config.COL_WIDGET_HOT if self.focused else config.COL_WIDGET
        edge = config.COL_ACCENT if self.focused else config.COL_PANEL_EDGE
        pygame.draw.rect(surf, bg, r, border_radius=6)
        pygame.draw.rect(surf, edge, r, width=1, border_radius=6)
        shown = self.text + ("|" if self.focused else "")
        img = font.render(shown, True, config.COL_TEXT)
        surf.blit(img, img.get_rect(midleft=(r.x + 8, r.centery)))


class Slider(Widget):
    def __init__(self, rect, label, vmin, vmax, value, callback,
                 integer=False, fmt="{:.0f}"):
        super().__init__(rect)
        self.label = label
        self.vmin = vmin
        self.vmax = vmax
        self.value = value
        self.callback = callback
        self.integer = integer
        self.fmt = fmt
        self.dragging = False

    @property
    def _track(self):
        # track sits in the lower part of the widget rect; label above
        return pygame.Rect(self.rect.x, self.rect.bottom - 8, self.rect.w, 5)

    def _frac(self):
        return (self.value - self.vmin) / (self.vmax - self.vmin + 1e-9)

    def _set_from_x(self, x):
        t = self._track
        frac = (x - t.x) / max(t.w, 1)
        frac = min(1.0, max(0.0, frac))
        v = self.vmin + frac * (self.vmax - self.vmin)
        if self.integer:
            v = round(v)
        self.value = v
        self.callback(v)

    def handle_event(self, event, mouse):
        if not (self.visible and self.enabled):
            return False
        hit = pygame.Rect(self.rect.x, self.rect.bottom - 16, self.rect.w, 22)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and hit.collidepoint(mouse):
            self.dragging = True
            self._set_from_x(mouse[0])
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        if event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(mouse[0])
            return True
        return False

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        valtxt = self.fmt.format(self.value)
        lbl = font.render(self.label, True, config.COL_TEXT_DIM)
        val = font.render(valtxt, True, config.COL_TEXT)
        surf.blit(lbl, (self.rect.x, self.rect.y))
        surf.blit(val, val.get_rect(topright=(self.rect.right, self.rect.y)))
        t = self._track
        pygame.draw.rect(surf, config.COL_WIDGET, t, border_radius=3)
        fill = pygame.Rect(t.x, t.y, int(t.w * self._frac()), t.h)
        pygame.draw.rect(surf, config.COL_ACCENT, fill, border_radius=3)
        hx = t.x + int(t.w * self._frac())
        pygame.draw.circle(surf, config.COL_TEXT, (hx, t.centery), 6)


class Dropdown(Widget):
    def __init__(self, rect, label, options, index, callback):
        super().__init__(rect)
        self.label = label
        self.options = options
        self.index = index
        self.callback = callback
        self.open = False

    @property
    def value(self):
        return self.options[self.index]

    def _option_rects(self):
        rects = []
        for i in range(len(self.options)):
            rects.append(pygame.Rect(self.rect.x, self.rect.bottom + i * self.rect.h,
                                     self.rect.w, self.rect.h))
        return rects

    def handle_event(self, event, mouse):
        if not (self.visible and self.enabled):
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.open:
                for i, r in enumerate(self._option_rects()):
                    if r.collidepoint(mouse):
                        self.index = i
                        self.open = False
                        self.callback(self.value)
                        return True
                self.open = False
                return self.rect.collidepoint(mouse)
            if self.rect.collidepoint(mouse):
                self.open = True
                return True
        return False

    def draw(self, surf, font, mouse):
        if not self.visible:
            return
        pygame.draw.rect(surf, config.COL_WIDGET, self.rect, border_radius=6)
        pygame.draw.rect(surf, config.COL_PANEL_EDGE, self.rect, width=1, border_radius=6)
        txt = font.render(self.value, True, config.COL_TEXT)
        surf.blit(txt, txt.get_rect(midleft=(self.rect.x + 10, self.rect.centery)))
        # caret
        cx, cy = self.rect.right - 16, self.rect.centery
        pygame.draw.polygon(surf, config.COL_TEXT_DIM,
                            [(cx - 4, cy - 2), (cx + 4, cy - 2), (cx, cy + 3)])

    def draw_overlay(self, surf, font, mouse):
        """Draw the open option list on top of everything else."""
        if not (self.visible and self.open):
            return
        for i, r in enumerate(self._option_rects()):
            hot = r.collidepoint(mouse)
            pygame.draw.rect(surf, config.COL_WIDGET_HOT if hot else config.COL_PANEL, r)
            pygame.draw.rect(surf, config.COL_PANEL_EDGE, r, width=1)
            txt = font.render(self.options[i], True, config.COL_TEXT)
            surf.blit(txt, txt.get_rect(midleft=(r.x + 10, r.centery)))
