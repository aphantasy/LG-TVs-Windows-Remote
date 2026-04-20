"""In-window drawer panels: rename TV, favorites manager, all apps,
inputs picker, keyboard overlay, confirm.

Everything lives inside the main window — no ``tk.Toplevel`` windows.
"""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from .. import apps, config
from .drawer import Drawer
from .theme import FONT_FAMILY, FS, T
from .widgets import AppTile, Button, rrect


# ---------------------------------------------------------------------------
# Rename TV
# ---------------------------------------------------------------------------

def rename_tv_drawer(root: tk.Misc, ip: str, current: str,
                     on_save: Callable[[str], None]) -> None:
    d = Drawer(root, title="Rename TV", width=380, height=210)
    b = d.body

    tk.Label(b, text=f"Nickname for {ip}",
             bg=T["bg_surface"], fg=T["text_secondary"],
             font=(FONT_FAMILY, FS["xs"])).pack(anchor="w")
    tk.Label(b, text="e.g. Living room, Bedroom, Office",
             bg=T["bg_surface"], fg=T["text_tertiary"],
             font=(FONT_FAMILY, FS["xs"])).pack(anchor="w", pady=(2, 10))

    entry = tk.Entry(b, bg=T["bg_elevated"], fg=T["text_primary"],
                     insertbackground=T["text_primary"], relief="flat",
                     font=(FONT_FAMILY, FS["md"]))
    entry.insert(0, current or "")
    entry.pack(fill="x", ipady=8)
    entry.focus_set()
    entry.select_range(0, "end")

    row = tk.Frame(b, bg=T["bg_surface"])
    row.pack(fill="x", pady=(14, 0))

    def _skip() -> None:
        d.close()

    def _save() -> None:
        val = entry.get().strip()
        d.close()
        on_save(val)

    Button(row, text="Skip", variant="ghost", width=90, height=32,
           radius=T["r_sm"], parent_bg=T["bg_surface"],
           command=_skip).pack(side="left")
    Button(row, text="Save", variant="primary", width=100, height=32,
           radius=T["r_sm"], parent_bg=T["bg_surface"],
           command=_save).pack(side="right")
    entry.bind("<Return>", lambda _e: _save())


# ---------------------------------------------------------------------------
# Confirm
# ---------------------------------------------------------------------------

def confirm_drawer(root: tk.Misc, *, title: str, message: str,
                   confirm_label: str, confirm_variant: str = "danger",
                   on_confirm: Callable[[], None]) -> None:
    d = Drawer(root, title=title, width=380, height=180)
    b = d.body
    tk.Label(b, text=message, bg=T["bg_surface"], fg=T["text_primary"],
             font=(FONT_FAMILY, FS["md"]),
             wraplength=340, justify="left",
             anchor="w").pack(fill="x", pady=(4, 16))
    row = tk.Frame(b, bg=T["bg_surface"])
    row.pack(fill="x")
    Button(row, text="Cancel", variant="ghost", width=90, height=32,
           radius=T["r_sm"], parent_bg=T["bg_surface"],
           command=d.close).pack(side="left")

    def _go() -> None:
        d.close()
        on_confirm()

    Button(row, text=confirm_label, variant=confirm_variant,
           width=120, height=32, radius=T["r_sm"],
           parent_bg=T["bg_surface"], command=_go).pack(side="right")


# ---------------------------------------------------------------------------
# Inputs picker
# ---------------------------------------------------------------------------

def inputs_drawer(root: tk.Misc, inputs: list[dict],
                  on_pick: Callable[[str, str], None]) -> None:
    d = Drawer(root, title="Inputs", width=380,
               height=min(480, 90 + len(inputs) * 46))
    b = d.body
    for item in inputs:
        label = item.get("label") or item.get("id") or "Input"
        iid = item.get("id") or ""
        connected = bool(item.get("connected", False))
        txt = f"{label}{'  ·  active' if connected else ''}"

        def _pick(x=iid, lab=label) -> None:
            d.close()
            on_pick(x, lab)

        Button(b, text=txt, variant="ghost",
               width=340, height=40, radius=T["r_sm"],
               align="left", parent_bg=T["bg_surface"],
               command=_pick).pack(pady=3)


# ---------------------------------------------------------------------------
# TV selector
# ---------------------------------------------------------------------------

def tv_selector_drawer(root: tk.Misc, *, tvs: list[str],
                       on_pick: Callable[[str], None],
                       on_scan: Callable[[], None],
                       on_add: Callable[[], None]) -> None:
    d = Drawer(root, title="Switch TV", width=380,
               height=min(460, 180 + len(tvs) * 42))
    b = d.body
    if not tvs:
        tk.Label(b, text="No known TVs yet.", bg=T["bg_surface"],
                 fg=T["text_tertiary"],
                 font=(FONT_FAMILY, FS["sm"])).pack(pady=(6, 12))
    for ip in tvs:
        name = config.display_name(ip)
        label = name if name == ip else f"{name}  ·  {ip}"

        def _pick(x=ip) -> None:
            d.close()
            on_pick(x)

        Button(b, text=label, variant="ghost", width=340, height=38,
               radius=T["r_sm"], align="left", parent_bg=T["bg_surface"],
               command=_pick).pack(pady=2)

    sep = tk.Frame(b, bg=T["border_subtle"], height=1)
    sep.pack(fill="x", pady=10)

    def _scan() -> None:
        d.close()
        on_scan()

    def _add() -> None:
        d.close()
        on_add()

    Button(b, text="Scan network", variant="ghost", width=340, height=36,
           radius=T["r_sm"], align="left", parent_bg=T["bg_surface"],
           command=_scan).pack(pady=2)
    Button(b, text="Add by IP address", variant="ghost", width=340, height=36,
           radius=T["r_sm"], align="left", parent_bg=T["bg_surface"],
           command=_add).pack(pady=2)


# ---------------------------------------------------------------------------
# Manual IP entry
# ---------------------------------------------------------------------------

def set_ip_drawer(root: tk.Misc, on_submit: Callable[[str], None]) -> None:
    d = Drawer(root, title="Add TV by IP", width=380, height=190)
    b = d.body
    tk.Label(b, text="Enter the TV's local IPv4 address.",
             bg=T["bg_surface"], fg=T["text_tertiary"],
             font=(FONT_FAMILY, FS["xs"]),
             anchor="w").pack(fill="x")
    entry = tk.Entry(b, bg=T["bg_elevated"], fg=T["text_primary"],
                     insertbackground=T["text_primary"], relief="flat",
                     font=(FONT_FAMILY, FS["md"]))
    entry.pack(fill="x", pady=(8, 10), ipady=8)
    entry.focus_set()
    row = tk.Frame(b, bg=T["bg_surface"])
    row.pack(fill="x")

    def _go() -> None:
        ip = entry.get().strip()
        if not ip:
            return
        d.close()
        on_submit(ip)

    Button(row, text="Cancel", variant="ghost", width=90, height=32,
           radius=T["r_sm"], parent_bg=T["bg_surface"],
           command=d.close).pack(side="left")
    Button(row, text="Connect", variant="primary", width=110, height=32,
           radius=T["r_sm"], parent_bg=T["bg_surface"],
           command=_go).pack(side="right")
    entry.bind("<Return>", lambda _e: _go())


# ---------------------------------------------------------------------------
# Favorites manager
# ---------------------------------------------------------------------------

class _FavoritesPanel:
    """Reorder + remove favorites. Adding happens from the All apps drawer."""

    MAX = 12

    def __init__(self, root: tk.Misc, all_apps: list[apps.AppMeta],
                 favorites: list[str],
                 on_save: Callable[[list[str]], None]) -> None:
        self.all_apps = all_apps
        self.favs = list(favorites)
        self.on_save = on_save
        self.d = Drawer(root, title="Manage favorites",
                        width=0.94, height=0.92)
        self._build()
        self._render()

    def _build(self) -> None:
        b = self.d.body
        tk.Label(
            b,
            text=(f"Up to {self.MAX} tiles shown on the home screen. "
                  "Use All apps to pin more."),
            bg=T["bg_surface"], fg=T["text_tertiary"],
            font=(FONT_FAMILY, FS["xs"]),
            anchor="w").pack(fill="x")

        # Scrollable list of current favorites (reorder + remove).
        wrap = tk.Frame(b, bg=T["bg_surface"])
        wrap.pack(fill="both", expand=True, pady=(10, 10))
        self._canvas = tk.Canvas(wrap, bg=T["bg_surface"],
                                 highlightthickness=0, bd=0)
        sb = tk.Scrollbar(wrap, orient="vertical",
                          command=self._canvas.yview,
                          bg=T["bg_surface"], troughcolor=T["bg_app"],
                          activebackground=T["bg_hover"], bd=0,
                          highlightthickness=0)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._fav_list = tk.Frame(self._canvas, bg=T["bg_surface"])
        self._fav_wid = self._canvas.create_window(
            (0, 0), window=self._fav_list, anchor="nw")
        # Keep scrollregion in sync AND size the inner frame to the canvas
        # width so row children with fill="x" expand correctly.
        self._fav_list.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(
                scrollregion=self._canvas.bbox("all")))
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfig(self._fav_wid, width=e.width))
        self._canvas.bind_all(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-e.delta / 120), "units"))

        row = tk.Frame(b, bg=T["bg_surface"])
        row.pack(fill="x")
        Button(row, text="Cancel", variant="ghost", width=96, height=32,
               radius=T["r_sm"], parent_bg=T["bg_surface"],
               command=self.d.close).pack(side="left")
        Button(row, text="Save", variant="primary", width=96, height=32,
               radius=T["r_sm"], parent_bg=T["bg_surface"],
               command=self._save).pack(side="right")

    def _render(self) -> None:
        for w in self._fav_list.winfo_children():
            w.destroy()

        by_id = {m.app_id: m for m in self.all_apps}
        if not self.favs:
            tk.Label(self._fav_list,
                     text="Nothing pinned yet. Open All apps to pin some.",
                     bg=T["bg_surface"], fg=T["text_tertiary"],
                     font=(FONT_FAMILY, FS["sm"])).pack(pady=24)
            return

        for i, app_id in enumerate(self.favs):
            meta = by_id.get(app_id)
            if meta is None:
                continue
            self._fav_row(self._fav_list, meta, i)

    def _fav_row(self, parent, meta, idx) -> None:
        row = tk.Frame(parent, bg=T["bg_surface"], height=40)
        row.pack(fill="x", pady=2)
        row.pack_propagate(False)

        chip = tk.Canvas(row, width=26, height=26, bg=T["bg_surface"],
                         highlightthickness=0)
        rrect(chip, 0, 0, 26, 26, 4, fill=meta.color, outline="")
        chip.create_text(13, 13, text=(meta.monogram or "?")[:4],
                         fill="#ffffff",
                         font=(FONT_FAMILY, FS["xs"]))
        chip.pack(side="left", padx=(10, 10), pady=7)

        tk.Label(row, text=meta.name, bg=T["bg_surface"],
                 fg=T["text_primary"],
                 font=(FONT_FAMILY, FS["sm"]),
                 anchor="w").pack(side="left")

        def _up() -> None:
            if idx > 0:
                self.favs[idx], self.favs[idx - 1] = \
                    self.favs[idx - 1], self.favs[idx]
                self._render()

        def _down() -> None:
            if idx < len(self.favs) - 1:
                self.favs[idx], self.favs[idx + 1] = \
                    self.favs[idx + 1], self.favs[idx]
                self._render()

        def _rm() -> None:
            del self.favs[idx]
            self._render()

        Button(row, text="✕", variant="ghost", width=30, height=26,
               radius=T["r_sm"], parent_bg=T["bg_surface"],
               command=_rm).pack(side="right", padx=(4, 10))
        Button(row, text="▼", variant="ghost", width=30, height=26,
               radius=T["r_sm"], parent_bg=T["bg_surface"],
               command=_down).pack(side="right", padx=2)
        Button(row, text="▲", variant="ghost", width=30, height=26,
               radius=T["r_sm"], parent_bg=T["bg_surface"],
               command=_up).pack(side="right", padx=2)

    def _save(self) -> None:
        self.on_save(list(self.favs))
        self.d.close()


def favorites_drawer(root: tk.Misc, all_apps: list[apps.AppMeta],
                     favorites: list[str],
                     on_save: Callable[[list[str]], None]) -> None:
    _FavoritesPanel(root, all_apps, favorites, on_save)


# ---------------------------------------------------------------------------
# All apps drawer
# ---------------------------------------------------------------------------

class _AllAppsPanel:
    COLS = 6
    TILE = 72

    def __init__(self, root: tk.Misc, *, apps_list: list[apps.AppMeta],
                 favorites: list[str],
                 on_launch: Callable[[apps.AppMeta], None],
                 on_toggle_favorite: Callable[[apps.AppMeta], None]) -> None:
        self.apps_list = apps_list
        self.favorites = set(favorites)
        self.on_launch = on_launch
        self.on_toggle_favorite = on_toggle_favorite
        self.d = Drawer(root, title="All apps",
                        width=0.94, height=0.92)
        self._build()
        self._render("")

    def _build(self) -> None:
        b = self.d.body
        tk.Label(
            b, text="Click to launch. Right-click to pin or unpin.",
            bg=T["bg_surface"], fg=T["text_tertiary"],
            font=(FONT_FAMILY, FS["xs"]),
            anchor="w").pack(fill="x", pady=(0, 6))

        self._search = tk.Entry(b, bg=T["bg_elevated"], fg=T["text_primary"],
                                insertbackground=T["text_primary"],
                                relief="flat", font=(FONT_FAMILY, FS["md"]))
        self._search.pack(fill="x", ipady=8)
        self._search.focus_set()
        self._search.bind("<KeyRelease>",
                          lambda _e: self._render(self._search.get()))

        wrap = tk.Frame(b, bg=T["bg_surface"])
        wrap.pack(fill="both", expand=True, pady=(8, 0))
        self._canvas = tk.Canvas(wrap, bg=T["bg_surface"],
                                 highlightthickness=0, bd=0)
        sb = tk.Scrollbar(wrap, orient="vertical",
                          command=self._canvas.yview,
                          bg=T["bg_surface"], troughcolor=T["bg_app"],
                          activebackground=T["bg_hover"], bd=0,
                          highlightthickness=0)
        self._canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._grid_frame = tk.Frame(self._canvas, bg=T["bg_surface"])
        self._grid_wid = self._canvas.create_window(
            (0, 0), window=self._grid_frame, anchor="nw")
        # Keep scrollregion in sync and force grid frame to match canvas width
        # so the right-most column can't be clipped when label widths push
        # the grid frame's natural size past the canvas.
        self._grid_frame.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(
                scrollregion=self._canvas.bbox("all")))
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfig(self._grid_wid, width=e.width))
        self._canvas.bind_all(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-e.delta / 120), "units"))

    def _render(self, query: str) -> None:
        for w in self._grid_frame.winfo_children():
            w.destroy()
        q = (query or "").strip().lower()
        matched = [
            m for m in self.apps_list
            if (not q) or q in m.name.lower() or q in m.app_id.lower()
        ]
        if not matched:
            tk.Label(self._grid_frame, text="No apps match that search.",
                     bg=T["bg_surface"], fg=T["text_tertiary"],
                     font=(FONT_FAMILY, FS["sm"])).pack(pady=24)
            return
        for i, meta in enumerate(matched):
            pinned = meta.app_id in self.favorites
            tile = AppTile(self._grid_frame, size=self.TILE,
                           name=meta.name, glyph=meta.monogram,
                           color=meta.color,
                           parent_bg=T["bg_surface"],
                           highlighted=pinned,
                           on_click=lambda m=meta: self._launch(m),
                           on_rclick=lambda e, m=meta: self._menu(e, m))
            r, c = divmod(i, self.COLS)
            tile.grid(row=r, column=c, padx=6, pady=8, sticky="n")
        for c in range(self.COLS):
            self._grid_frame.columnconfigure(c, weight=1)

    def _launch(self, meta) -> None:
        self.d.close()
        self.on_launch(meta)

    def _menu(self, e, meta) -> None:
        m = tk.Menu(self.d.panel, tearoff=0,
                    bg=T["bg_surface"], fg=T["text_primary"],
                    activebackground=T["accent"],
                    activeforeground=T["text_on_accent"],
                    bd=0, font=(FONT_FAMILY, FS["sm"]))
        pinned = meta.app_id in self.favorites
        m.add_command(label="Unpin from favorites" if pinned else "Pin to favorites",
                      command=lambda: self._toggle(meta))
        m.add_command(label="Launch",
                      command=lambda: self._launch(meta))
        m.tk_popup(e.x_root, e.y_root)

    def _toggle(self, meta) -> None:
        self.on_toggle_favorite(meta)
        if meta.app_id in self.favorites:
            self.favorites.discard(meta.app_id)
        else:
            self.favorites.add(meta.app_id)
        # Refresh so the pinned ring updates immediately.
        self._render(self._search.get())


def all_apps_drawer(root: tk.Misc, *, apps_list: list[apps.AppMeta],
                    favorites: list[str],
                    on_launch: Callable[[apps.AppMeta], None],
                    on_toggle_favorite: Callable[[apps.AppMeta], None]) -> None:
    _AllAppsPanel(root, apps_list=apps_list, favorites=favorites,
                  on_launch=on_launch, on_toggle_favorite=on_toggle_favorite)


