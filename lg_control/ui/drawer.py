"""In-window overlay drawer.

Replaces ``tk.Toplevel`` dialogs so the app stays a single OS window.
A ``Drawer`` places a full-bleed backdrop frame over the main content plus
a centered panel card. ESC, backdrop click, and the X button all close it.
Only one drawer can be open at a time — opening a new one closes the old.
"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from .theme import FONT_FAMILY, FS, T
from .widgets import Button, rrect

_open: "Drawer | None" = None  # module-level single-drawer guard


def close_open_drawer() -> bool:
    """Close the currently-open drawer if any. Returns True if one was closed."""
    global _open
    if _open is not None:
        _open.close()
        return True
    return False


class Drawer:
    """Centered-panel overlay inside the main window.

    Usage::

        d = Drawer(root, title="Inputs", width=420, height=360)
        body = d.body
        # add widgets to body...
    """

    def __init__(self, root: tk.Misc, *, title: str,
                 width: int | float = 440, height: int | float = 380,
                 on_close: Optional[Callable[[], None]] = None) -> None:
        """Size inputs: ``> 1`` means absolute pixels; ``0 < x <= 1`` is a
        fraction of the window. Mix freely."""
        global _open
        close_open_drawer()

        self.root = root
        self._on_close = on_close
        self._closed = False

        # Backdrop — opaque near-black to separate drawer from app content.
        self.backdrop = tk.Frame(root, bg="#05060A", bd=0, highlightthickness=0)
        self.backdrop.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.backdrop.lift()
        self.backdrop.bind("<Button-1>", lambda _e: self.close())

        # Panel container — rounded card.
        self.panel = tk.Frame(root, bg=T["bg_surface"], bd=0,
                              highlightthickness=0)
        place_kw: dict = {"relx": 0.5, "rely": 0.5, "anchor": "center"}
        if 0 < width <= 1:
            place_kw["relwidth"] = float(width)
        else:
            place_kw["width"] = int(width)
        if 0 < height <= 1:
            place_kw["relheight"] = float(height)
        else:
            place_kw["height"] = int(height)
        self.panel.place(**place_kw)
        self.panel.lift()
        # Block clicks on the panel from reaching the backdrop below.
        self.panel.bind("<Button-1>", lambda _e: "break")

        # Header
        hdr = tk.Frame(self.panel, bg=T["bg_surface"], height=44)
        hdr.pack(fill="x", padx=14, pady=(12, 6))
        hdr.pack_propagate(False)
        tk.Label(hdr, text=title, bg=T["bg_surface"], fg=T["text_primary"],
                 font=(FONT_FAMILY, FS["md"], "normal"),
                 anchor="w").pack(side="left", fill="y")
        Button(hdr, text="✕", variant="ghost", width=28, height=28,
               radius=T["r_sm"], font_size=FS["sm"], parent_bg=T["bg_surface"],
               command=self.close).pack(side="right")

        # Thin divider under header
        sep = tk.Frame(self.panel, bg=T["border_subtle"], height=1)
        sep.pack(fill="x", padx=14)

        # Body container — callers pack into this
        self.body = tk.Frame(self.panel, bg=T["bg_surface"])
        self.body.pack(fill="both", expand=True, padx=14, pady=(10, 14))

        # ESC closes. Grab focus so shortcuts apply.
        root.bind_all("<Escape>", self._on_escape, add="+")
        self._escape_bound = True

        _open = self

    # ----- lifecycle -----

    def _on_escape(self, _e) -> str | None:
        if self._closed:
            return None
        self.close()
        return "break"

    def close(self) -> None:
        global _open
        if self._closed:
            return
        self._closed = True
        if _open is self:
            _open = None
        try:
            if self._escape_bound:
                self.root.unbind_all("<Escape>")
                self._escape_bound = False
        except tk.TclError:
            pass
        try:
            self.panel.destroy()
        except tk.TclError:
            pass
        try:
            self.backdrop.destroy()
        except tk.TclError:
            pass
        if self._on_close is not None:
            try:
                self._on_close()
            except Exception:
                pass
