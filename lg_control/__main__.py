"""Entry point: ``python -m lg_control``."""

from __future__ import annotations

import tkinter as tk

from .logging_setup import init_logging
from .ui.main_window import App
from .ui.theme import T


def main() -> None:
    init_logging()
    # NB: we deliberately do NOT call SetProcessDpiAwareness. On HiDPI
    # displays Windows auto-upscales the window, which keeps text crisp
    # enough and guarantees our pixel sizes render at the expected physical
    # size. With awareness on, a 680-pixel window becomes tiny on a 4K panel.
    root = tk.Tk()
    root.configure(bg=T["bg_app"])
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
