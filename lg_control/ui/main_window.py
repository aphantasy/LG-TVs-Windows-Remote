"""Main application window — compact 560×720 LG webOS remote.

Layout follows the redesign brief:
  header (device + power) → Now Playing card → apps section (label + show all
  + 6×2 grid) → controls card (d-pad + context buttons + divider + volume) →
  footer text links.

All overlays (TV switch, favorites, all apps, inputs, keyboard, confirm) use
the in-window ``Drawer`` — there is only ever one OS window.
"""

from __future__ import annotations

import logging
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from typing import Callable

from .. import __version__, apps, config, discovery, wol
from ..remote import TVRemote
from . import dialogs
from .drawer import close_open_drawer
from .theme import FONT_FAMILY, FS, T, apply_win11_chrome
from .toast import ToastHost
from .widgets import AppTile, Button, DPad, VolumeSlider, rrect

log = logging.getLogger(__name__)

WINDOW_W, WINDOW_H = 680, 720


def _asset_path(name: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent.parent
    return base / "assets" / name


class App:
    RECONNECT_STEPS = (1, 2, 4, 8, 15, 30)
    FAVS_MAX = 12
    FAV_COLS = 6
    TILE = 76  # tile icon side (~560 - padding - gaps)/6

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"LG Control {__version__}")
        self.root.configure(bg=T["bg_app"])
        self.root.geometry(f"{WINDOW_W}x{WINDOW_H}")
        self.root.resizable(False, False)
        self.root.after(120, lambda: apply_win11_chrome(root))

        ico = _asset_path("bear.ico")
        if ico.exists():
            try:
                self.root.iconbitmap(default=str(ico))
            except tk.TclError:
                pass

        self.tv = TVRemote()
        self.known_tvs: list[str] = []
        self.apps: list[apps.AppMeta] = []
        self.favorites: list[str] = config.load_favorites()
        self.toasts = ToastHost(root)
        self._connected = False
        self._last_play_state = False  # last-known play/pause state (UI-local)
        self._vol_debounce: str | None = None
        self._reconnect_job: str | None = None
        self._reconnect_idx = 0
        self._closed = False
        self._prompted_name_for: set[str] = set()

        self._ui_queue: "queue.Queue[Callable[[], None]]" = queue.Queue()

        config.migrate_legacy_config()
        cfg = config.load_config()
        saved_ip = cfg.get("tv_ip", "")
        self.tv.ip = saved_ip if config.is_valid_private_ip(saved_ip) else ""
        self.tv.client_key = config.load_client_key(self.tv.ip)
        self.known_tvs = [ip for ip in cfg.get("known_tvs", [])
                          if config.is_valid_private_ip(ip)]
        if self.tv.ip and self.tv.ip not in self.known_tvs:
            self.known_tvs.append(self.tv.ip)

        self._build_layout()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._pump_ui_queue()
        self._render_favorites()
        self.root.after(0, self._fit_to_content)
        self._run_async(self.initial_connect)

    def _fit_to_content(self) -> None:
        try:
            self.root.update_idletasks()
            h = self._outer.winfo_reqheight()
            if h > 0:
                self.root.geometry(f"{WINDOW_W}x{h}")
        except tk.TclError:
            pass

    # ---------------------------------------------------------------- layout

    def _build_layout(self) -> None:
        outer = tk.Frame(self.root, bg=T["bg_app"])
        outer.pack(fill="both", expand=True)
        self._outer = outer

        # Top-to-bottom, nothing expands — total height ≤ WINDOW_H so there's
        # no dead space between sections.
        self._build_header(outer)
        self._build_disconnect_banner(outer)
        self._build_main(outer)
        self._build_footer(outer)

    # ---------------------------------------------------------------- removed

    # ``now_playing_card`` and ``NowPlayingPoller`` are intentionally gone —
    # LG webOS doesn't expose usable media metadata for DRM video apps
    # (Netflix, Max, Disney+, Prime, Hulu, …), so the card showed
    # "Nothing playing" for almost every real session. Space/pause shortcut
    # still works via ``toggle_play_pause``.

    def _build_header(self, parent) -> None:
        hdr = tk.Frame(parent, bg=T["bg_app"], height=56)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        # Thin bottom border
        sep = tk.Frame(hdr, bg=T["border_subtle"], height=1)
        sep.pack(side="bottom", fill="x")

        inner = tk.Frame(hdr, bg=T["bg_app"])
        inner.pack(fill="both", expand=True, padx=18, pady=(12, 10))

        # Pack right (power buttons) BEFORE left so they always stay visible;
        # otherwise a long connection string could push them off-screen.
        right = tk.Frame(inner, bg=T["bg_app"])
        right.pack(side="right")
        self._btn_on = Button(right, text="On", variant="success",
                              width=54, height=28, radius=T["r_sm"],
                              parent_bg=T["bg_app"],
                              command=self.power_on)
        self._btn_on.pack(side="right")
        self._btn_off = Button(right, text="Off", variant="danger",
                               width=54, height=28, radius=T["r_sm"],
                               parent_bg=T["bg_app"],
                               command=self.power_off)
        self._btn_off.pack(side="right", padx=(0, 6))

        # Left cluster: device pill + connection metadata
        left = tk.Frame(inner, bg=T["bg_app"])
        left.pack(side="left", fill="x", expand=True)

        self._device_pill = _DevicePill(left, on_click=self.open_tv_switcher)
        self._device_pill.pack(side="left")
        self._conn_meta = tk.Label(
            left, text="", bg=T["bg_app"], fg=T["text_tertiary"],
            font=(FONT_FAMILY, FS["xs"]),
            anchor="w",
        )
        self._conn_meta.pack(side="left", padx=(10, 8), fill="x", expand=True)

    def _build_disconnect_banner(self, parent) -> None:
        # Hidden by default. Packed on demand.
        self._banner = tk.Frame(parent, bg="#3A2A0A", height=30)
        self._banner_lbl = tk.Label(
            self._banner, text="Disconnected · Retrying…",
            bg="#3A2A0A", fg="#FFD98A",
            font=(FONT_FAMILY, FS["xs"]),
        )
        self._banner_lbl.pack(side="left", padx=18, pady=6)
        Button(self._banner, text="Reconnect", variant="ghost",
               width=86, height=22, radius=T["r_sm"],
               font_size=FS["xs"], parent_bg="#3A2A0A",
               command=lambda: self._run_async(self._try_reconnect)
               ).pack(side="right", padx=12, pady=4)

    def _build_main(self, parent) -> None:
        # No ``expand=True`` — otherwise this frame eats the space between its
        # packed children and the footer, leaving a dead strip.
        self._main = tk.Frame(parent, bg=T["bg_app"])
        self._main.pack(fill="x", padx=14, pady=(14, 0))

        # Apps section
        apps_hdr = tk.Frame(self._main, bg=T["bg_app"])
        apps_hdr.pack(fill="x", pady=(0, 8))
        tk.Label(apps_hdr, text="APPS", bg=T["bg_app"],
                 fg=T["text_secondary"],
                 font=(FONT_FAMILY, FS["xs"])).pack(side="left")
        self._showall_btn = Button(
            apps_hdr, text="Show all →", variant="text",
            width=80, height=20, radius=T["r_sm"],
            font_size=FS["sm"], parent_bg=T["bg_app"],
            command=self.open_all_apps,
        )
        # Override the text variant's accent-blue fg
        self._showall_btn._style = dict(self._showall_btn._style)
        self._showall_btn._style["fg"] = T["accent"]
        self._showall_btn._draw(self._showall_btn._style["bg"])
        self._showall_btn.pack(side="right")
        self._apps_count_lbl = tk.Label(
            apps_hdr, text="", bg=T["bg_app"],
            fg=T["text_tertiary"], font=(FONT_FAMILY, FS["xs"]),
        )
        self._apps_count_lbl.pack(side="right", padx=(0, 10))

        # Favorites 6×2 grid
        self._grid = tk.Frame(self._main, bg=T["bg_app"])
        self._grid.pack(fill="x")
        for c in range(self.FAV_COLS):
            self._grid.columnconfigure(c, weight=1, uniform="fav")

        # Controls card (d-pad + context buttons + volume)
        self._build_controls(self._main)

    def _build_controls(self, parent) -> None:
        # Height must fit: 14 top + 148 D-pad + 14 divider pad + 1 line
        # + 12 vol top + 28 row + 14 bottom = 231. Round to 250 for slack.
        card = tk.Canvas(parent, bg=T["bg_app"], highlightthickness=0,
                         height=250)
        card.pack(fill="x", pady=(12, 0))
        card.bind("<Configure>", self._redraw_controls_bg)
        self._controls_card = card

        inner = tk.Frame(card, bg=T["bg_surface"])
        card.create_window((0, 0), window=inner, anchor="nw", tags="inner")

        def _place(_e=None) -> None:
            card.coords("inner", 0, 0)
            card.itemconfigure("inner", width=card.winfo_width())
        card.bind("<Configure>", _place, add="+")

        # Top half: d-pad + context stack
        top = tk.Frame(inner, bg=T["bg_surface"])
        top.pack(fill="x", padx=14, pady=(14, 0))

        # Left: circular D-pad with center OK.
        _DPAD_KEYS = {"UP": "UP", "DOWN": "DOWN", "LEFT": "LEFT",
                      "RIGHT": "RIGHT", "OK": "ENTER"}
        DPad(top, parent_bg=T["bg_surface"],
             on_press=lambda region: self.key(_DPAD_KEYS[region])
             ).pack(side="left", padx=(4, 0))

        # Right: Back / Home stack. Bigger, icon-left buttons.
        context = tk.Frame(top, bg=T["bg_surface"])
        context.pack(side="left", padx=(18, 0), fill="both", expand=True)
        for label, icon, key_name in (
            ("Back", "←", "BACK"),
            ("Home", "⌂", "HOME"),
        ):
            Button(context, text=label, variant="ghost",
                   width=200, height=60, radius=T["r_sm"],
                   align="left", icon=icon, parent_bg=T["bg_surface"],
                   command=lambda k=key_name: self.key(k)
                   ).pack(fill="x", pady=(2, 6))

        # Divider
        div = tk.Frame(inner, bg=T["border_subtle"], height=1)
        div.pack(fill="x", padx=14, pady=(14, 0))

        # Bottom half: volume row
        vol = tk.Frame(inner, bg=T["bg_surface"])
        vol.pack(fill="x", padx=14, pady=(12, 14))

        Button(vol, text="−", variant="ghost", width=28, height=28,
               radius=T["r_sm"], font_size=FS["md"],
               parent_bg=T["bg_surface"],
               command=lambda: self.vol_adjust(-1)
               ).pack(side="left")
        self._vol_slider = VolumeSlider(vol, w=260, h=20,
                                        on_change=self._on_vol_change,
                                        parent_bg=T["bg_surface"])
        self._vol_slider.pack(side="left", padx=10, fill="x", expand=True)
        Button(vol, text="+", variant="ghost", width=28, height=28,
               radius=T["r_sm"], font_size=FS["md"],
               parent_bg=T["bg_surface"],
               command=lambda: self.vol_adjust(1)
               ).pack(side="left")
        self._vol_lbl = tk.Label(vol, text="0",
                                 bg=T["bg_surface"], fg=T["text_primary"],
                                 font=(FONT_FAMILY, FS["sm"]),
                                 width=3, anchor="e")
        self._vol_lbl.pack(side="left", padx=(8, 6))
        self._mute_btn = Button(vol, text="Mute", variant="ghost",
                                width=58, height=24, radius=T["r_sm"],
                                font_size=FS["xs"],
                                parent_bg=T["bg_surface"],
                                command=self.toggle_mute)
        self._mute_btn.pack(side="left")
        self._muted = False

    def _redraw_controls_bg(self, _e=None) -> None:
        c = self._controls_card
        c.delete("bg")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 1 or h <= 1:
            return
        rrect(c, 0, 0, w, h, T["r_lg"],
              fill=T["border_subtle"], outline="", tags="bg")
        rrect(c, 1, 1, w - 1, h - 1, T["r_lg"] - 1,
              fill=T["bg_surface"], outline="", tags="bg")
        c.tag_lower("bg")

    def _build_footer(self, parent) -> None:
        # Pack top-down (no side="bottom") so it sits right under _main with
        # no intervening expand slack.
        bar = tk.Frame(parent, bg=T["bg_app"])
        bar.pack(fill="x", pady=(10, 10))
        wrap = tk.Frame(bar, bg=T["bg_app"])
        wrap.pack()
        entries = (
            ("Inputs", self.open_inputs),
            ("Scan", lambda: self._run_async(self.scan_for_tv)),
            ("Set IP", self.open_set_ip),
            ("Rename", self.rename_current_tv),
        )
        for i, (label, cmd) in enumerate(entries):
            if i > 0:
                tk.Label(wrap, text="·", bg=T["bg_app"],
                         fg=T["footer_dot"],
                         font=(FONT_FAMILY, FS["xs"])
                         ).pack(side="left", padx=6)
            Button(wrap, text=label, variant="text",
                   width=60, height=22, radius=0,
                   font_size=FS["xs"], parent_bg=T["bg_app"],
                   command=cmd).pack(side="left")

    # ---------------------------------------------------------------- render

    def _render_favorites(self) -> None:
        for child in self._grid.winfo_children():
            child.destroy()

        self._apps_count_lbl.configure(
            text=f"{len(self.apps)} installed" if self.apps else "",
        )

        by_id = {m.app_id: m for m in self.apps}
        fav_metas = [by_id[a] for a in self.favorites if a in by_id]

        for i, meta in enumerate(fav_metas[:self.FAVS_MAX]):
            r, c = divmod(i, self.FAV_COLS)
            tile = AppTile(self._grid, size=self.TILE, name=meta.name,
                           glyph=meta.monogram, color=meta.color,
                           parent_bg=T["bg_app"],
                           on_click=lambda m=meta: self.launch_app(m),
                           on_rclick=lambda e, m=meta: self._tile_menu(e, m))
            tile.grid(row=r, column=c, padx=4, pady=4, sticky="n")

        # Grid changed height — resize the window so all sections stay visible.
        self._fit_to_content()

    def _tile_menu(self, e, meta: apps.AppMeta) -> None:
        m = tk.Menu(self.root, tearoff=0, bg=T["bg_surface"],
                    fg=T["text_primary"],
                    activebackground=T["accent"],
                    activeforeground=T["text_on_accent"], bd=0,
                    font=(FONT_FAMILY, FS["sm"]))
        pinned = meta.app_id in self.favorites
        m.add_command(label="Unpin from favorites" if pinned else "Pin to favorites",
                      command=lambda: self._toggle_favorite(meta))
        m.add_separator()
        m.add_command(label="Launch", command=lambda: self.launch_app(meta))
        m.tk_popup(e.x_root, e.y_root)

    def _toggle_favorite(self, meta: apps.AppMeta) -> None:
        if meta.app_id in self.favorites:
            self.favorites.remove(meta.app_id)
        else:
            if len(self.favorites) >= self.FAVS_MAX:
                self.toast(f"Favorites are full ({self.FAVS_MAX} max).",
                           kind="info")
                return
            self.favorites.append(meta.app_id)
        config.save_favorites(self.favorites)
        self._render_favorites()

    # ---------------------------------------------------------------- drawers

    def open_all_apps(self) -> None:
        if not self.apps:
            self.toast("Connect to a TV first to see apps.", kind="info")
            return
        dialogs.all_apps_drawer(
            self.root, apps_list=list(self.apps),
            favorites=self.favorites,
            on_launch=self.launch_app,
            on_toggle_favorite=self._toggle_favorite,
        )

    def open_favorites_manager(self) -> None:
        if not self.apps:
            self.toast("Connect to a TV first to see apps.", kind="info")
            return

        def _save(new_favs: list[str]) -> None:
            self.favorites = new_favs
            config.save_favorites(self.favorites)
            self._render_favorites()
            self.toast("Favorites updated.", kind="success")

        dialogs.favorites_drawer(self.root, list(self.apps),
                                 self.favorites, _save)

    def open_tv_switcher(self) -> None:
        dialogs.tv_selector_drawer(
            self.root, tvs=list(self.known_tvs),
            on_pick=self._switch_tv,
            on_scan=lambda: self._run_async(self.scan_for_tv),
            on_add=self.open_set_ip,
        )

    def open_set_ip(self) -> None:
        dialogs.set_ip_drawer(self.root, self._submit_ip)

    def _submit_ip(self, ip: str) -> None:
        if not config.is_valid_private_ip(ip):
            self.toast("Not a valid private IPv4 address.", kind="error")
            return
        if ip not in self.known_tvs:
            self.known_tvs.append(ip)
            config.save_config({"known_tvs": self.known_tvs})
        self._switch_tv(ip)

    def rename_current_tv(self) -> None:
        ip = self.tv.ip
        if not ip:
            self.toast("Connect to a TV first.", kind="info")
            return

        def _save(new: str) -> None:
            config.save_tv_name(ip, new)
            self._refresh_device_pill()
            if new:
                self.toast(f"Renamed to “{new}”.", kind="success")

        dialogs.rename_tv_drawer(self.root, ip, config.load_tv_name(ip), _save)

    def open_inputs(self) -> None:
        def _load() -> None:
            inputs = self.tv.list_inputs()
            if not inputs:
                self.toast("TV returned no inputs.", kind="error")
                return

            def _switch(iid: str, lab: str) -> None:
                self._run_async(lambda: self.tv.switch_input(iid))
                self.toast(f"Switched to {lab}", kind="success")

            self._ui(lambda: dialogs.inputs_drawer(self.root, inputs, _switch))

        self._run_async(_load)

    # ---------------------------------------------------------------- ui pump

    def _pump_ui_queue(self) -> None:
        try:
            while True:
                fn = self._ui_queue.get_nowait()
                try:
                    fn()
                except Exception:
                    log.exception("UI callback failed")
        except queue.Empty:
            pass
        if not self._closed:
            try:
                self.root.after(30, self._pump_ui_queue)
            except tk.TclError:
                pass

    def _run_async(self, fn: Callable[[], None]) -> None:
        threading.Thread(target=_safe(fn), daemon=True).start()

    def _ui(self, fn: Callable[[], None]) -> None:
        if self._closed:
            return
        self._ui_queue.put(_safe(fn))

    # ---------------------------------------------------------------- status

    def _refresh_device_pill(self) -> None:
        name = config.display_name(self.tv.ip) if self.tv.ip else "No TV"
        self._device_pill.set_name(name, connected=self._connected)
        if self.tv.ip and self._connected:
            self._conn_meta.configure(
                text=f"Connected · {self.tv.ip}", fg=T["text_tertiary"])
        elif self.tv.ip:
            self._conn_meta.configure(text=self.tv.ip, fg=T["text_tertiary"])
        else:
            self._conn_meta.configure(text="")

    def set_status(self, text: str = "", *, connected: bool | None = None) -> None:
        def _apply() -> None:
            if connected is True:
                self._connected = True
                self._hide_banner()
            elif connected is False:
                self._connected = False
            self._refresh_device_pill()
        self._ui(_apply)

    def _show_banner(self, text: str) -> None:
        def _apply() -> None:
            self._banner_lbl.configure(text=text)
            if not self._banner.winfo_ismapped():
                self._banner.pack(fill="x", after=self._outer.winfo_children()[0])
        self._ui(_apply)

    def _hide_banner(self) -> None:
        def _apply() -> None:
            if self._banner.winfo_ismapped():
                self._banner.pack_forget()
        self._ui(_apply)

    def toast(self, message: str, *, kind: str = "info") -> None:
        self._ui(lambda: self.toasts.show(message, kind=kind))  # type: ignore[arg-type]

    # ---------------------------------------------------------------- connect

    def initial_connect(self) -> None:
        if self.tv.ip:
            self._refresh_device_pill()
            if self.tv.connect():
                self._on_connected()
                return
            mac = config.load_mac(self.tv.ip)
            if mac:
                if wol.wake(mac, self.tv.ip, timeout=15) and self.tv.connect():
                    self._on_connected()
                    return

        tvs = discovery.discover_tvs(timeout=4)
        if not tvs:
            self._show_banner("No TV found · Click Scan")
            return

        for ip in tvs:
            if ip not in self.known_tvs:
                self.known_tvs.append(ip)
        config.save_config({"known_tvs": self.known_tvs})
        self.tv.ip = tvs[0]
        self.tv.client_key = config.load_client_key(tvs[0])
        config.save_config({"tv_ip": tvs[0]})
        self.set_status(connected=False)
        if self.tv.connect():
            self._on_connected()
        else:
            self._show_banner("Accept pairing on the TV screen")
            self._schedule_reconnect()

    def _on_connected(self) -> None:
        self._reconnect_idx = 0
        self._cancel_reconnect()
        self.set_status(connected=True)
        self._run_async(self._load_apps)
        self._run_async(self.refresh_status)
        self._ui(self._maybe_prompt_name)

    def _maybe_prompt_name(self) -> None:
        ip = self.tv.ip
        if not ip or ip in self._prompted_name_for:
            return
        if config.load_tv_name(ip):
            return
        self._prompted_name_for.add(ip)

        def _save(name: str) -> None:
            if name:
                config.save_tv_name(ip, name)
                self._refresh_device_pill()

        dialogs.rename_tv_drawer(self.root, ip, "", _save)

    def _load_apps(self) -> None:
        raw = self.tv.list_launch_points()
        payload = {"launchPoints": raw} if raw else {}
        installed = apps.parse_launch_points(payload, tv_ip=self.tv.ip)
        merged = apps.merge_with_curated(installed)
        self.apps = merged
        self._ui(self._render_favorites)

    def _schedule_reconnect(self) -> None:
        if self._closed:
            return
        self._cancel_reconnect()
        delay = self.RECONNECT_STEPS[
            min(self._reconnect_idx, len(self.RECONNECT_STEPS) - 1)
        ]
        self._reconnect_idx += 1
        self._show_banner(f"Disconnected · Retrying in {delay}s")
        self._reconnect_job = self.root.after(
            delay * 1000, lambda: self._run_async(self._try_reconnect))

    def _cancel_reconnect(self) -> None:
        if self._reconnect_job is not None:
            try:
                self.root.after_cancel(self._reconnect_job)
            except tk.TclError:
                pass
            self._reconnect_job = None

    def _try_reconnect(self) -> None:
        if self._closed:
            return
        if self.tv.connect():
            self._on_connected()
        else:
            self._schedule_reconnect()

    def _switch_tv(self, ip: str) -> None:
        self.tv.disconnect()
        self.tv.ip = ip
        self.tv.client_key = config.load_client_key(ip)
        config.save_config({"tv_ip": ip})
        self.set_status(connected=False)
        self._run_async(self._try_reconnect)

    # ---------------------------------------------------------------- commands

    def refresh_status(self) -> None:
        if not self.tv.connected and not self.tv.connect():
            self.set_status(connected=False)
            self._schedule_reconnect()
            return
        vol, muted = self.tv.get_volume()
        self._ui(lambda: self._vol_slider.set_val(vol))
        self._ui(lambda: self._vol_lbl.configure(text=str(vol)))
        self._ui(lambda: self._set_mute_state(muted))

    def _tv_cmd(self, uri: str, payload: dict | None = None) -> None:
        def _do() -> None:
            r = self.tv.send(uri, payload)
            if isinstance(r, dict) and r.get("error"):
                self.toast("Command failed — reconnecting…", kind="error")
                self._schedule_reconnect()
            else:
                self.refresh_status()
        self._run_async(_do)

    def launch_app(self, meta: apps.AppMeta) -> None:
        def _do() -> None:
            if not self.tv.connected:
                mac = config.load_mac(self.tv.ip)
                if mac and wol.wake(mac, self.tv.ip, timeout=15):
                    self.tv.connect()
            r = self.tv.launch_app(meta.app_id)
            if isinstance(r, dict) and r.get("error"):
                self.toast(f"Couldn't launch {meta.name}", kind="error")
            else:
                self.toast(f"Launching {meta.name}…", kind="success")
                time.sleep(1.0)
                self.refresh_status()
        self._run_async(_do)

    def vol_adjust(self, delta: int) -> None:
        new_vol = max(0, min(100, self._vol_slider.get_val() + delta))
        self._vol_slider.set_val(new_vol)
        self._vol_lbl.configure(text=str(new_vol))
        self._run_async(lambda: self.tv.set_volume(new_vol))

    def _on_vol_change(self, v: int) -> None:
        self._vol_lbl.configure(text=str(v))
        if self._vol_debounce is not None:
            try:
                self.root.after_cancel(self._vol_debounce)
            except tk.TclError:
                pass
        self._vol_debounce = self.root.after(
            250, lambda: self._run_async(lambda: self.tv.set_volume(v))
        )

    def toggle_mute(self) -> None:
        new = not self._muted
        self._set_mute_state(new)
        self._run_async(lambda: self.tv.set_mute(new))

    def _set_mute_state(self, muted: bool) -> None:
        self._muted = bool(muted)
        self._vol_slider.set_muted(self._muted)
        self._mute_btn.set_text("Unmute" if self._muted else "Mute")

    def toggle_play_pause(self) -> None:
        # We don't track playback state (mediacontroller is unreliable on
        # LG webOS) — flip a local boolean each time Space is hit.
        self._last_play_state = not self._last_play_state
        uri = ("ssap://media.controls/pause"
               if self._last_play_state
               else "ssap://media.controls/play")
        self._tv_cmd(uri)

    def key(self, name: str) -> None:
        if name == "REWIND":
            self._tv_cmd("ssap://media.controls/rewind")
            return
        if name == "FASTFORWARD":
            self._tv_cmd("ssap://media.controls/fastForward")
            return
        self._run_async(lambda: self.tv.send_button(name))

    def scan_for_tv(self) -> None:
        self._show_banner("Scanning…")
        tvs = discovery.discover_tvs(timeout=4)
        if not tvs:
            self._show_banner("No TV found")
            self.toast("No TV found on your network.", kind="error")
            return
        for ip in tvs:
            if ip not in self.known_tvs:
                self.known_tvs.append(ip)
        config.save_config({"known_tvs": self.known_tvs})
        self._switch_tv(tvs[0])
        self.toast(f"Found {len(tvs)} TV{'s' if len(tvs) != 1 else ''}.",
                   kind="success")

    # ---------------------------------------------------------------- power

    def power_on(self) -> None:
        ip = self.tv.ip
        mac = config.load_mac(ip) if ip else ""
        if not mac:
            self.toast("No MAC on file yet — pair once while the TV is on.",
                       kind="error")
            return
        self.toast("Sending Wake-on-LAN…", kind="info")
        self._show_banner("Waking TV…")

        def _do() -> None:
            if wol.wake(mac, ip, timeout=18) and self.tv.connect():
                self._on_connected()
                self.toast("TV is awake.", kind="success")
            else:
                self._show_banner("TV didn't wake · Check Mobile TV On setting")
                self.toast("TV didn't respond.", kind="error")

        self._run_async(_do)

    def power_off(self) -> None:
        def _go() -> None:
            self._run_async(self.tv.power_off)
            self.set_status(connected=False)
            self.toast("Powering off.", kind="info")

        dialogs.confirm_drawer(self.root,
                               title="Turn off the TV?",
                               message="The TV will enter standby. Power On wakes it back up.",
                               confirm_label="Turn off",
                               confirm_variant="danger",
                               on_confirm=_go)

    # ---------------------------------------------------------------- shortcuts

    def _bind_shortcuts(self) -> None:
        r = self.root
        r.bind("<Up>",     lambda _e: self.key("UP"))
        r.bind("<Down>",   lambda _e: self.key("DOWN"))
        r.bind("<Left>",   lambda _e: self.key("LEFT"))
        r.bind("<Right>",  lambda _e: self.key("RIGHT"))
        r.bind("<Return>", lambda _e: self.key("ENTER"))
        r.bind("<BackSpace>", lambda _e: self.key("BACK"))
        r.bind("<Escape>", self._escape)
        r.bind("<space>",  lambda _e: self.toggle_play_pause())
        r.bind("<plus>",      lambda _e: self.vol_adjust(+1))
        r.bind("<KP_Add>",    lambda _e: self.vol_adjust(+1))
        r.bind("<equal>",     lambda _e: self.vol_adjust(+1))
        r.bind("<minus>",     lambda _e: self.vol_adjust(-1))
        r.bind("<KP_Subtract>", lambda _e: self.vol_adjust(-1))
        r.bind("<m>", lambda _e: self.toggle_mute())
        r.bind("<M>", lambda _e: self.toggle_mute())
        r.bind("<h>", lambda _e: self.key("HOME"))
        r.bind("<H>", lambda _e: self.key("HOME"))
        r.bind("<slash>", lambda _e: self.open_all_apps())

    def _escape(self, _e=None) -> None:
        if close_open_drawer():
            return
        self.key("BACK")

    # ---------------------------------------------------------------- close

    def _on_close(self) -> None:
        self._closed = True
        self._cancel_reconnect()
        try:
            self.tv.disconnect()
        except Exception:
            pass
        self.root.destroy()


# ---------------------------------------------------------------------------
# Device pill
# ---------------------------------------------------------------------------

class _DevicePill(tk.Canvas):
    """Green-dot + device name + chevron. Click to open TV switcher."""

    H = 28

    def __init__(self, master, *, on_click: Callable[[], None]) -> None:
        super().__init__(master, height=self.H, bg=T["bg_app"],
                         highlightthickness=0, cursor="hand2")
        self._name = "No TV"
        self._connected = False
        self._on_click = on_click
        self._width = 140
        self.configure(width=self._width)
        self.bind("<Button-1>", lambda _e: on_click())
        self._draw()

    def set_name(self, name: str, *, connected: bool) -> None:
        self._name = name or "No TV"
        self._connected = connected
        font = (FONT_FAMILY, FS["md"], "normal")
        # Measure via a throwaway label
        probe = tk.Label(self, text=self._name, font=font)
        probe.update_idletasks()
        w = probe.winfo_reqwidth()
        probe.destroy()
        self._width = max(110, w + 48)  # dot + paddings + chevron
        self.configure(width=self._width)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        w, h = self._width, self.H
        rrect(self, 0, 0, w, h, T["r_md"],
              fill=T["bg_surface"], outline="")
        rrect(self, 0.5, 0.5, w - 0.5, h - 0.5, T["r_md"],
              fill="", outline=T["border_default"], width=1)
        dot_color = T["success"] if self._connected else T["danger"]
        self.create_oval(10, h / 2 - 3, 16, h / 2 + 3,
                         fill=dot_color, outline="")
        self.create_text(22, h / 2, anchor="w", text=self._name,
                         fill=T["text_primary"],
                         font=(FONT_FAMILY, FS["md"], "normal"))
        self.create_text(w - 10, h / 2, anchor="e", text="▾",
                         fill=T["text_tertiary"],
                         font=(FONT_FAMILY, FS["xs"]))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe(fn: Callable[[], None]) -> Callable[[], None]:
    def _wrapped() -> None:
        try:
            fn()
        except Exception:
            log.exception("background task failed")
    return _wrapped
