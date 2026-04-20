"""Canvas-drawn widgets — Button with variants, AppTile, Slider, ProgressBar.

Tkinter can't do CSS, so all rounded surfaces are canvas polygons. Every
widget is cheap to construct and stateless-ish — redraw calls are fine.
"""

from __future__ import annotations

import math
import tkinter as tk
from typing import Callable, Literal, Optional

from .theme import FONT_FAMILY, FS, T

Variant = Literal["ghost", "primary", "success", "danger", "text"]


def rrect(c: tk.Canvas, x1: float, y1: float, x2: float, y2: float,
          r: float, **kw) -> int:
    pts = [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]
    return c.create_polygon(pts, smooth=True, **kw)


# ---------------------------------------------------------------------------
# Unified Button — single component, five variants per the design brief.
# ---------------------------------------------------------------------------

_VARIANT_STYLES = {
    "ghost": {
        "bg": T["bg_elevated"], "hover": T["bg_hover"],
        "border": T["border_default"], "fg": T["text_primary"],
    },
    "primary": {
        "bg": T["accent"], "hover": T["accent_h"],
        "border": T["accent"], "fg": T["text_on_accent"],
    },
    "success": {
        "bg": T["success"], "hover": T["success_h"],
        "border": T["success"], "fg": T["text_on_success"],
    },
    "danger": {
        "bg": T["bg_app"], "hover": "#1C1113",
        "border": T["danger_border"], "fg": T["danger"],
    },
    "text": {
        "bg": T["bg_app"], "hover": T["bg_app"],
        "border": T["bg_app"], "fg": T["text_tertiary"],
    },
}


class Button(tk.Canvas):
    """Rectangular button with hover + press feedback.

    Use ``variant`` to pick style. ``parent_bg`` must be the literal bg color
    of the widget behind this button — tkinter has no alpha.
    """

    def __init__(self, master, *, text: str = "", command: Optional[Callable] = None,
                 variant: Variant = "ghost",
                 width: int = 90, height: int = 32, radius: int = 6,
                 font_size: int = FS["sm"], weight: int = 500,
                 align: Literal["center", "left"] = "center",
                 icon: str = "",
                 parent_bg: Optional[str] = None, **kw) -> None:
        bg_of = parent_bg or T["bg_app"]
        super().__init__(master, width=width, height=height, bg=bg_of,
                         highlightthickness=0, cursor="hand2", **kw)
        self._cmd = command
        self._text = text
        self._icon = icon
        # NOTE: tkinter.Canvas reserves ``self._w`` for the widget's Tcl path.
        # Store our pixel dimensions under different names.
        self._bw, self._bh, self._br = width, height, radius
        self._align = align
        self._enabled = True
        self._style = _VARIANT_STYLES[variant]
        font_weight = "bold" if weight >= 600 else "normal"
        self._font = (FONT_FAMILY, font_size, font_weight)
        self._icon_font = (FONT_FAMILY, font_size + 1, "normal")
        self._fill = self._style["bg"]
        self._draw(self._fill)
        self.bind("<Enter>", lambda e: self._enabled and self._draw(self._style["hover"]))
        self.bind("<Leave>", lambda e: self._enabled and self._draw(self._style["bg"]))
        self.bind("<ButtonPress-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)

    def _press(self, _e) -> None:
        if not self._enabled:
            return
        self._draw(self._style["hover"], pressed=True)

    def _release(self, _e) -> None:
        if not self._enabled:
            return
        self._draw(self._style["hover"])
        if self._cmd:
            try:
                self._cmd()
            except Exception:
                pass

    def _draw(self, fill: str, *, pressed: bool = False) -> None:
        self.delete("all")
        s = self._style
        # Border (only for ghost + danger + text; primary/success are flat)
        if s["border"] != s["bg"] and s["border"] != T["bg_app"]:
            rrect(self, 0.5, 0.5, self._bw - 0.5, self._bh - 0.5, self._br,
                  fill=s["border"], outline="")
            rrect(self, 1.5, 1.5, self._bw - 1.5, self._bh - 1.5, self._br - 1,
                  fill=fill, outline="")
        else:
            rrect(self, 0, 0, self._bw, self._bh, self._br,
                  fill=fill, outline="")
        fg = s["fg"] if self._enabled else T["text_disabled"]

        if self._align == "left":
            x_start = 12
            y_mid = self._bh / 2
            if self._icon:
                self.create_text(x_start, y_mid, text=self._icon,
                                 fill=T["text_tertiary"],
                                 font=self._icon_font, anchor="w")
                x_start += 18
            self.create_text(x_start, y_mid, text=self._text, fill=fg,
                             font=self._font, anchor="w")
        else:
            self.create_text(self._bw / 2, self._bh / 2, text=self._text,
                             fill=fg, font=self._font)

    def set_text(self, t: str) -> None:
        self._text = t
        self._draw(self._style["bg"])

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(cursor="hand2" if enabled else "arrow")
        self._draw(self._style["bg"])

    def set_variant(self, variant: Variant) -> None:
        self._style = _VARIANT_STYLES[variant]
        self._draw(self._style["bg"])


# ---------------------------------------------------------------------------
# AppTile — square brand-color tile + label underneath.
# ---------------------------------------------------------------------------

class AppTile(tk.Frame):
    """Column: colored square with glyph, label below. Right-click for menu."""

    def __init__(self, master, *, size: int, name: str, glyph: str,
                 color: str, on_click: Optional[Callable] = None,
                 on_rclick: Optional[Callable] = None,
                 parent_bg: Optional[str] = None,
                 dashed: bool = False,
                 highlighted: bool = False) -> None:
        bg_of = parent_bg or T["bg_app"]
        super().__init__(master, bg=bg_of)
        self._size = size
        self._name = (name or "").strip() or "—"
        self._glyph = glyph or "?"
        self._color = color
        self._dashed = dashed
        self._hover = False
        self._highlighted = highlighted
        self._on_click = on_click
        self._on_rclick = on_rclick

        self.icon = tk.Canvas(self, width=size, height=size, bg=bg_of,
                              highlightthickness=0, cursor="hand2")
        self.icon.pack()
        self.label = tk.Label(self, text=_truncate(self._name, 11),
                              bg=bg_of, fg=T["text_secondary"],
                              font=(FONT_FAMILY, FS["xs"]))
        self.label.pack(pady=(5, 0))

        self.icon.bind("<Enter>", self._on_enter)
        self.icon.bind("<Leave>", self._on_leave)
        self.icon.bind("<Button-1>", self._click)
        self.icon.bind("<Button-3>", self._rclick)
        self.label.bind("<Button-1>", self._click)
        self.label.bind("<Button-3>", self._rclick)
        self._redraw()

    def _font_for_glyph(self, g: str) -> tuple:
        n = len(g)
        if n <= 1:
            return (FONT_FAMILY, int(self._size * 0.45), "normal")
        if n == 2:
            return (FONT_FAMILY, int(self._size * 0.32), "normal")
        if n <= 4:
            return (FONT_FAMILY, int(self._size * 0.22), "normal")
        return (FONT_FAMILY, int(self._size * 0.18), "normal")

    def _redraw(self) -> None:
        c = self.icon
        c.delete("all")
        s = self._size
        if self._dashed:
            # Faux-dashed outline via tk canvas dash option on rectangle.
            c.create_rectangle(1, 1, s - 1, s - 1, outline=T["border_strong"],
                               width=1, dash=(3, 3))
            c.create_text(s / 2, s / 2, text=self._glyph,
                          fill=T["text_tertiary"],
                          font=(FONT_FAMILY, int(s * 0.4), "normal"))
            return
        # Base tile
        rrect(c, 0, 0, s, s, T["r_lg"], fill=self._color, outline="")
        # Dim slightly on hover by drawing a translucent-ish overlay.
        if self._hover:
            rrect(c, 0, 0, s, s, T["r_lg"], fill=_lighten(self._color, 0.08),
                  outline="")
        # Highlighted ring
        if self._highlighted:
            rrect(c, 0, 0, s, s, T["r_lg"], fill="",
                  outline=T["accent"], width=2)
        # Pick a legible text color — white on dark, black on bright yellows/greens
        text_fg = _contrast_fg(self._color)
        c.create_text(s / 2, s / 2, text=self._glyph, fill=text_fg,
                      font=self._font_for_glyph(self._glyph))

    def _on_enter(self, _e) -> None:
        self._hover = True
        self._redraw()

    def _on_leave(self, _e) -> None:
        self._hover = False
        self._redraw()

    def _click(self, _e) -> None:
        if self._on_click:
            try:
                self._on_click()
            except Exception:
                pass

    def _rclick(self, e) -> None:
        if self._on_rclick:
            try:
                self._on_rclick(e)
            except Exception:
                pass

    def set_highlighted(self, on: bool) -> None:
        self._highlighted = on
        self._redraw()


# ---------------------------------------------------------------------------
# Volume slider — 4px track, 14px thumb per brief.
# ---------------------------------------------------------------------------

class VolumeSlider(tk.Canvas):
    def __init__(self, master, *, w: int = 260, h: int = 20,
                 on_change: Optional[Callable[[int], None]] = None,
                 parent_bg: Optional[str] = None, **kw) -> None:
        bg_of = parent_bg or T["bg_surface"]
        super().__init__(master, width=w, height=h, bg=bg_of,
                         highlightthickness=0, cursor="hand2", **kw)
        self._sw, self._sh = w, h
        self._val = 0
        self._muted = False
        self._on_change = on_change
        self._pad = 8
        self._track_h = 4
        self._thumb_r = 7
        self._draw()
        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_press)
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, e) -> None:
        self._sw = e.width
        self._draw()

    def set_val(self, v: int) -> None:
        self._val = max(0, min(100, int(v)))
        self._draw()

    def get_val(self) -> int:
        return self._val

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        self._draw()

    def _val_to_x(self, v: int) -> float:
        return self._pad + v / 100 * (self._sw - 2 * self._pad)

    def _x_to_val(self, x: int) -> int:
        return max(0, min(100, round((x - self._pad) /
                                     (self._sw - 2 * self._pad) * 100)))

    def _draw(self) -> None:
        self.delete("all")
        y = self._sh // 2
        th = self._track_h
        p = self._pad
        right = self._sw - p
        fx = self._val_to_x(self._val)
        fill_color = T["text_tertiary"] if self._muted else T["accent"]
        rrect(self, p, y - th // 2, right, y + th // 2, 2,
              fill=T["bg_elevated"], outline="")
        if self._val > 0:
            rrect(self, p, y - th // 2, max(p + 1, fx), y + th // 2, 2,
                  fill=fill_color, outline="")
        r = self._thumb_r
        self.create_oval(fx - r, y - r, fx + r, y + r,
                         fill=T["text_primary"], outline="")

    def _on_press(self, e) -> None:
        self._val = self._x_to_val(e.x)
        self._draw()
        if self._on_change:
            self._on_change(self._val)


# ---------------------------------------------------------------------------
# Progress bar — thin, no thumb, used by Now Playing.
# ---------------------------------------------------------------------------

class ProgressBar(tk.Canvas):
    def __init__(self, master, *, w: int = 300, h: int = 4, r: int = 2,
                 parent_bg: Optional[str] = None, **kw) -> None:
        bg_of = parent_bg or T["bg_surface"]
        super().__init__(master, width=w, height=h, bg=bg_of,
                         highlightthickness=0, **kw)
        self._pw, self._ph, self._pr = w, h, r
        self._frac = 0.0
        self.bind("<Configure>", self._on_configure)
        self._draw()

    def _on_configure(self, e) -> None:
        self._pw = e.width
        self._draw()

    def set_fraction(self, frac: float) -> None:
        self._frac = max(0.0, min(1.0, frac))
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        r = self._pr
        w, h = self._pw, self._ph
        rrect(self, 0, 0, w, h, r, fill=T["bg_elevated"], outline="")
        fw = int(w * self._frac)
        if fw > 0:
            rrect(self, 0, 0, max(r, fw), h, r,
                  fill=T["accent"], outline="")


# ---------------------------------------------------------------------------
# Status dot (kept for backwards compat — one-liner)
# ---------------------------------------------------------------------------

class DPad(tk.Canvas):
    """Circular directional pad with a center OK button.

    One canvas, no nested widgets. Hit-testing is radial: the center disc
    is OK; anything outside it but within the outer radius snaps to the
    nearest cardinal direction via ``atan2``. Hover lights the active
    quadrant as a pie slice so there are no gaps in the hit area.
    """

    SIZE = 148
    _INNER_R = 30
    _OUTER_R = 68

    def __init__(self, master, *, on_press: Callable[[str], None],
                 parent_bg: Optional[str] = None, **kw) -> None:
        bg_of = parent_bg or T["bg_surface"]
        super().__init__(master, width=self.SIZE, height=self.SIZE, bg=bg_of,
                         highlightthickness=0, cursor="hand2", **kw)
        self._on_press = on_press
        self._hover: Optional[str] = None
        self._pressed: Optional[str] = None
        self._draw()
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda _e: self._set_hover(None))
        self.bind("<ButtonPress-1>", self._on_down)
        self.bind("<ButtonRelease-1>", self._on_up)

    # ----- geometry -----

    def _region_at(self, x: float, y: float) -> Optional[str]:
        cx = cy = self.SIZE / 2
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if d > self._OUTER_R:
            return None
        if d <= self._INNER_R:
            return "OK"
        # Math-y angle (east=0, north=90). atan2 with -dy flips screen axis.
        a = math.degrees(math.atan2(-dy, dx))
        if -45 <= a < 45:
            return "RIGHT"
        if 45 <= a < 135:
            return "UP"
        if a >= 135 or a < -135:
            return "LEFT"
        return "DOWN"

    def _set_hover(self, region: Optional[str]) -> None:
        if region != self._hover:
            self._hover = region
            self._draw()

    # ----- events -----

    def _on_motion(self, e) -> None:
        self._set_hover(self._region_at(e.x, e.y))

    def _on_down(self, e) -> None:
        self._pressed = self._region_at(e.x, e.y)
        self._draw()

    def _on_up(self, e) -> None:
        region = self._region_at(e.x, e.y)
        fired = self._pressed if self._pressed == region else None
        self._pressed = None
        self._draw()
        if fired:
            try:
                self._on_press(fired)
            except Exception:
                pass

    # ----- render -----

    def _draw(self) -> None:
        self.delete("all")
        cx = cy = self.SIZE / 2
        r, ir = self._OUTER_R, self._INNER_R

        # 1px ring → outer disc, then fill on top to leave a hairline border.
        self.create_oval(cx - r, cy - r, cx + r, cy + r,
                         fill=T["border_default"], outline="")
        self.create_oval(cx - r + 1, cy - r + 1, cx + r - 1, cy + r - 1,
                         fill=T["bg_elevated"], outline="")

        # Hover / press tint on the active quadrant.
        active = self._pressed or self._hover
        if active in ("RIGHT", "UP", "LEFT", "DOWN"):
            start = {"RIGHT": -45, "UP": 45, "LEFT": 135, "DOWN": 225}[active]
            color = T["accent"] if self._pressed == active else T["bg_hover"]
            self.create_arc(cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2,
                            start=start, extent=90,
                            fill=color, outline="", style="pieslice")

        # Inner OK button (also covers any hover bleed into the center).
        ok_fill = T["accent_h"] if self._pressed == "OK" else T["accent"]
        if self._hover == "OK" and self._pressed != "OK":
            ok_fill = T["accent_h"]
        self.create_oval(cx - ir, cy - ir, cx + ir, cy + ir,
                         fill=ok_fill, outline="")

        # Arrow glyphs + OK label.
        off = (ir + r) / 2
        arrow_font = (FONT_FAMILY, 13, "normal")
        self.create_text(cx,        cy - off, text="▲", fill=T["text_primary"], font=arrow_font)
        self.create_text(cx,        cy + off, text="▼", fill=T["text_primary"], font=arrow_font)
        self.create_text(cx - off,  cy,       text="◄", fill=T["text_primary"], font=arrow_font)
        self.create_text(cx + off,  cy,       text="►", fill=T["text_primary"], font=arrow_font)
        self.create_text(cx, cy, text="OK", fill=T["text_on_accent"],
                         font=(FONT_FAMILY, 11, "normal"))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _truncate(s: str, n: int) -> str:
    return s if len(s) <= n else s[:n - 1] + "\u2026"


def _hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) != 6:
        return 0, 0, 0
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lighten(color: str, amount: float) -> str:
    r, g, b = _hex_rgb(color)
    r = min(255, int(r + (255 - r) * amount))
    g = min(255, int(g + (255 - g) * amount))
    b = min(255, int(b + (255 - b) * amount))
    return f"#{r:02x}{g:02x}{b:02x}"


def _contrast_fg(bg_color: str) -> str:
    """Return black or white for best contrast against ``bg_color``."""
    r, g, b = _hex_rgb(bg_color)
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#000000" if lum > 0.65 else "#FFFFFF"
