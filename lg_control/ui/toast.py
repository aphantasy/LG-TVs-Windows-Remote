"""Non-blocking toast notifications — slide in top-right, auto-dismiss."""

from __future__ import annotations

import tkinter as tk
from typing import Literal

from .theme import FONT_FAMILY, T
from .widgets import rrect

Kind = Literal["info", "success", "error"]

# Pre-blended backgrounds for the three toast kinds (no alpha in tkinter).
_BG = {
    "info":    "#0E2A4A",
    "success": "#0F3D21",
    "error":   "#4A0E14",
}
_ACCENT = {
    "info":    T["accent"],
    "success": T["success"],
    "error":   T["danger"],
}


class ToastHost:
    """Owns the stack of active toasts for a root window."""

    def __init__(self, root: tk.Misc) -> None:
        self.root = root
        self._stack: list[_Toast] = []

    def show(self, message: str, *, kind: Kind = "info",
             duration_ms: int = 2800) -> None:
        t = _Toast(self.root, message, kind=kind, duration_ms=duration_ms,
                   on_close=self._remove)
        self._stack.append(t)
        self._reflow()

    def _remove(self, t: "_Toast") -> None:
        try:
            self._stack.remove(t)
        except ValueError:
            pass
        self._reflow()

    def _reflow(self) -> None:
        y = 18
        for t in self._stack:
            t.place_at(y)
            y += t.height + 8


class _Toast(tk.Canvas):
    PAD_X, PAD_Y = 14, 10
    RADIUS = 12

    def __init__(self, root: tk.Misc, message: str, *, kind: Kind,
                 duration_ms: int, on_close) -> None:
        self.root = root
        self.kind = kind
        self.message = message
        self._on_close = on_close
        self._closed = False

        font = (FONT_FAMILY, 10)
        # Measure via a throwaway hidden label
        probe = tk.Label(root, text=message, font=font)
        probe.update_idletasks()
        text_w = min(320, max(140, probe.winfo_reqwidth()))
        text_h = probe.winfo_reqheight()
        probe.destroy()

        self.width = text_w + self.PAD_X * 2 + 8
        self.height = text_h + self.PAD_Y * 2

        super().__init__(root, width=self.width, height=self.height,
                         bg=root.cget("bg") if isinstance(root, (tk.Tk, tk.Toplevel, tk.Frame)) else T["bg_app"],
                         highlightthickness=0)

        rrect(self, 1, 1, self.width - 1, self.height - 1, self.RADIUS,
              fill=_BG[kind], outline="")
        # Accent stripe
        self.create_rectangle(4, 8, 8, self.height - 8,
                              fill=_ACCENT[kind], outline="")
        self.create_text(self.PAD_X + 6, self.height // 2,
                         text=message, fill=T["text_primary"], font=font,
                         anchor="w")

        self.bind("<Button-1>", lambda _e: self.close())
        self.after(duration_ms, self.close)

    def place_at(self, y: int) -> None:
        if self._closed:
            return
        try:
            rw = self.root.winfo_width()
            x = max(20, rw - self.width - 18)
            self.place(x=x, y=y)
            self.lift()
        except tk.TclError:
            pass

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.destroy()
        except tk.TclError:
            pass
        self._on_close(self)
