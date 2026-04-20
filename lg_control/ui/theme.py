"""Design tokens. All colors, spacings, and radii live here — reference
the ``T`` dict (for tokens) from every component. ``C`` is a compatibility
shim that exposes the legacy names used by older code.
"""

from __future__ import annotations

import ctypes
import platform

# ---------------------------------------------------------------------------
# Design tokens — dark theme only, sentence-case, restraint over decoration.
# Borders are pre-blended against bg_app because tkinter can't do alpha.
# ---------------------------------------------------------------------------

T = {
    # Surfaces
    "bg_app":       "#0F1114",
    "bg_chrome":    "#151719",
    "bg_surface":   "#1A1D21",
    "bg_elevated":  "#22262B",
    "bg_hover":     "#2A2E34",

    # Borders (pre-blended against bg_app for opaque rendering)
    "border_subtle":  "#16181C",   # ~5% white over #0F1114
    "border_default": "#1B1E22",   # ~8% white
    "border_strong":  "#20232A",   # ~12% white

    # Text
    "text_primary":   "#E8EAED",
    "text_secondary": "#9AA0A6",
    "text_tertiary":  "#5F6368",
    "text_disabled":  "#3C4043",
    "text_on_accent": "#FFFFFF",
    "text_on_success":"#0A2A14",

    # Accent + semantic
    "accent":    "#3E8EFF",
    "accent_h":  "#5EA4FF",
    "success":   "#34C759",
    "success_h": "#4DDB74",
    "danger":    "#FF6B6B",
    "danger_h":  "#FF8787",

    # Danger button border (pre-blended ~35% of #FF6B6B on #0F1114 → ~#6F2D32)
    "danger_border": "#6F2D32",

    # Divider between footer dots
    "footer_dot": "#2C2D30",

    # Radii (canvas-drawn, expressed as integers)
    "r_sm": 6,
    "r_md": 8,
    "r_lg": 10,
}

# Spacing scale (for reference by callers — stick to these)
S = (4, 6, 8, 10, 12, 14, 16, 18, 20, 24)

# Fonts
FONT_FAMILY = "Segoe UI"
FONT_MONO = "Cascadia Code"

# Typographic sizes (px-ish — tkinter uses point units but this is close enough)
FS = {
    "xs": 11,   # metadata, footer links, small labels
    "sm": 12,   # secondary UI, button labels
    "md": 13,   # primary UI, device name, media title
    "lg": 14,   # rare headings (we mostly use xs uppercase labels instead)
}

# Brand tile colors + glyphs. Single source of truth; apps.py consumes this.
# Keep abbreviations short — the mockup favors one letter or 2-4 chars max.
BRAND: dict[str, tuple[str, str]] = {
    # app_id → (bg_color, glyph_or_abbrev)
    "netflix":                         ("#E50914", "N"),
    "youtube.leanback.v4":             ("#FF0000", "▶"),
    "com.apple.appletv":               ("#1A1D21", "tv"),
    "com.webos.app.appletv":           ("#1A1D21", "tv"),
    "com.wbd.stream":                  ("#002BE7", "m"),
    "com.hbo.hbomax":                  ("#5822B4", "hbo"),
    "com.disney.disneyplus-prod":      ("#113CCF", "D+"),
    "amazon":                          ("#00A8E1", "prime"),
    "hulu":                            ("#1CE783", "hulu"),
    "com.peacock.tv":                  ("#F9D94E", "P"),
    "com.fubo.mobile":                 ("#E93A47", "fubo"),
    "spotify-beehive":                 ("#1DB954", "♫"),
    "com.apple.applemusic":            ("#FC3C44", "♪"),
    "com.cbs-all-access.webapp.prod":  ("#0064FF", "P+"),
    "com.pluto.tv":                    ("#FFE000", "Pl"),
    "com.tubitv.tubi":                 ("#FA382F", "Tubi"),
    "com.philo.tv":                    ("#4D007A", "Philo"),
    "com.plexapp.plex":                ("#EBAF00", "Plex"),
    "com.twitch.tv":                   ("#9146FF", "Tw"),
    "com.crunchyroll":                 ("#F47521", "Cr"),
    "com.sling":                       ("#0077C8", "Sling"),
    "com.discovery.plus":              ("#0072EC", "D"),
    "com.amcplus.amc":                 ("#CE1E2E", "AMC"),
    "com.espn":                        ("#D82128", "E"),
    "com.mlb.mlbatbat":                ("#041E42", "MLB"),
    "com.nba.live":                    ("#1D428A", "NBA"),
    "com.nfl.gamepass":                ("#013369", "NFL"),
    "com.dazn":                        ("#F8F007", "DAZN"),
    "com.britbox":                     ("#152849", "Bx"),
    "com.shudder":                     ("#000000", "Sh"),
    "com.starz.play":                  ("#000000", "St"),
    "com.showtime":                    ("#FF0000", "Sw"),
    "com.funimation":                  ("#5B0BBA", "Fn"),
    "com.roku.thechannel":             ("#6F1AB1", "Roku"),
    "com.vudu":                        ("#3366FF", "V"),
    "com.crackle":                     ("#F47D00", "Ck"),
    "com.xumo.play":                   ("#1A1D21", "Xumo"),
    "com.pandora.tv":                  ("#00A0EE", "Pa"),
    "com.iheartradio":                 ("#C6002B", "iH"),
    "com.apple.applefitness":          ("#30D158", "Fit"),
    "com.kocowa.tv":                   ("#6E2A8A", "Ko"),
    "com.viki.tv":                     ("#52C2BA", "Vk"),
    "googleplaymovieswebos":           ("#5F6368", "GP"),
    # LG built-ins
    "com.webos.app.livetv":            ("#6D28D9", "LC"),
    "com.webos.app.lgchannels":        ("#6D28D9", "LC"),
    "com.webos.app.home":              ("#22262B", "⌂"),
}

def apply_win11_chrome(root) -> None:
    """Enable dark title bar + Mica backdrop on Win11 (best-effort)."""
    if platform.system() != "Windows":
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int)
        )
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, 38, ctypes.byref(ctypes.c_int(2)), ctypes.sizeof(ctypes.c_int)
        )
    except Exception:
        pass
