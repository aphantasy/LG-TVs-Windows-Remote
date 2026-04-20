"""App catalog: curated brand colors + short abbreviations.

Tiles are solid brand-color squares with a letter/glyph — intentionally
simple per the design brief. No image downloads.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from .ui.theme import BRAND

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class AppMeta:
    name: str
    app_id: str
    color: str
    monogram: str               # single-letter, 2-4 chars, or unicode glyph
    aliases: tuple[str, ...] = field(default_factory=tuple)
    icon_url: str = ""          # TV-supplied URL (unused in render; retained for tests)


_CURATED: tuple[AppMeta, ...] = (
    AppMeta("Netflix",       "netflix",                         *BRAND["netflix"],                     ("com.webos.app.netflix",)),
    AppMeta("YouTube",       "youtube.leanback.v4",             *BRAND["youtube.leanback.v4"],         ("com.google.app.youtube", "youtube")),
    AppMeta("YouTube TV",    "youtube.tv",                      "#FF0000", "YTV",                    ()),
    AppMeta("YouTube Kids",  "youtube.kids",                    "#FF0000", "YK",                      ()),
    AppMeta("Prime Video",   "amazon",                          *BRAND["amazon"],                      ("com.amazon.amazonvideo",)),
    AppMeta("Apple TV",      "com.apple.appletv",               *BRAND["com.apple.appletv"],           ()),
    AppMeta("Apple Music",   "com.apple.applemusic",            *BRAND["com.apple.applemusic"],        ()),
    AppMeta("Disney+",       "com.disney.disneyplus-prod",      *BRAND["com.disney.disneyplus-prod"],  ("com.disney.disneyplus",)),
    AppMeta("Hulu",          "hulu",                            *BRAND["hulu"],                        ("com.hulu.plus",)),
    AppMeta("Max",           "com.wbd.stream",                  *BRAND["com.wbd.stream"],              ("com.hbo.hbomax",)),
    AppMeta("HBO Max",       "com.hbo.hbomax",                  *BRAND["com.hbo.hbomax"],              ()),
    AppMeta("Peacock",       "com.peacock.tv",                  *BRAND["com.peacock.tv"],              ()),
    AppMeta("Paramount+",    "com.cbs-all-access.webapp.prod",  *BRAND["com.cbs-all-access.webapp.prod"], ("com.paramountplus.paramountplus",)),
    AppMeta("FuboTV",        "com.fubo.mobile",                 *BRAND["com.fubo.mobile"],             ("fubo.tv", "com.fubotv")),
    AppMeta("Sling TV",      "com.sling",                       *BRAND["com.sling"],                   ()),
    AppMeta("Pluto TV",      "com.pluto.tv",                    *BRAND["com.pluto.tv"],                ()),
    AppMeta("Tubi",          "com.tubitv.tubi",                 *BRAND["com.tubitv.tubi"],             ()),
    AppMeta("Philo",         "com.philo.tv",                    *BRAND["com.philo.tv"],                ()),
    AppMeta("Discovery+",    "com.discovery.plus",              *BRAND["com.discovery.plus"],          ()),
    AppMeta("AMC+",          "com.amcplus.amc",                 *BRAND["com.amcplus.amc"],             ()),
    AppMeta("BritBox",       "com.britbox",                     *BRAND["com.britbox"],                 ()),
    AppMeta("Shudder",       "com.shudder",                     *BRAND["com.shudder"],                 ()),
    AppMeta("Starz",         "com.starz.play",                  *BRAND["com.starz.play"],              ()),
    AppMeta("Showtime",      "com.showtime",                    *BRAND["com.showtime"],                ()),
    AppMeta("DAZN",          "com.dazn",                        *BRAND["com.dazn"],                    ()),
    AppMeta("ESPN",          "com.espn",                        *BRAND["com.espn"],                    ()),
    AppMeta("MLB",           "com.mlb.mlbatbat",                *BRAND["com.mlb.mlbatbat"],            ()),
    AppMeta("NBA",           "com.nba.live",                    *BRAND["com.nba.live"],                ()),
    AppMeta("NFL",           "com.nfl.gamepass",                *BRAND["com.nfl.gamepass"],            ()),
    AppMeta("Plex",          "com.plexapp.plex",                *BRAND["com.plexapp.plex"],            ()),
    AppMeta("Spotify",       "spotify-beehive",                 *BRAND["spotify-beehive"],             ("com.spotify.tv",)),
    AppMeta("Twitch",        "com.twitch.tv",                   *BRAND["com.twitch.tv"],               ()),
    AppMeta("Crunchyroll",   "com.crunchyroll",                 *BRAND["com.crunchyroll"],             ()),
    AppMeta("Funimation",    "com.funimation",                  *BRAND["com.funimation"],              ()),
    AppMeta("Roku Channel",  "com.roku.thechannel",             *BRAND["com.roku.thechannel"],         ()),
    AppMeta("Vudu",          "com.vudu",                        *BRAND["com.vudu"],                    ()),
    AppMeta("Crackle",       "com.crackle",                     *BRAND["com.crackle"],                 ()),
    AppMeta("Xumo",          "com.xumo.play",                   *BRAND["com.xumo.play"],               ()),
    AppMeta("Pandora",       "com.pandora.tv",                  *BRAND["com.pandora.tv"],              ()),
    AppMeta("iHeartRadio",   "com.iheartradio",                 *BRAND["com.iheartradio"],             ()),
    AppMeta("Apple Fitness", "com.apple.applefitness",          *BRAND["com.apple.applefitness"],      ()),
    AppMeta("Kocowa",        "com.kocowa.tv",                   *BRAND["com.kocowa.tv"],               ()),
    AppMeta("Viki",          "com.viki.tv",                     *BRAND["com.viki.tv"],                 ()),
    AppMeta("Google Play",   "googleplaymovieswebos",           *BRAND["googleplaymovieswebos"],       ()),
    AppMeta("LG Channels",   "com.webos.app.livetv",            *BRAND["com.webos.app.livetv"],        ("com.webos.app.lgchannels",)),
)


def _lookup_table() -> dict[str, AppMeta]:
    t: dict[str, AppMeta] = {}
    for meta in _CURATED:
        t[meta.app_id] = meta
        for alias in meta.aliases:
            t.setdefault(alias, meta)
    return t


_LOOKUP = _lookup_table()

_DEFAULT_COLORS = (
    "#0A84FF", "#BF5AF2", "#FF9F0A", "#30D158",
    "#FF375F", "#64D2FF", "#FFD60A", "#FF453A",
)


def meta_for(app_id: str, title: str | None = None) -> AppMeta:
    if app_id in _LOOKUP:
        return _LOOKUP[app_id]
    name = title or app_id
    return AppMeta(
        name=name, app_id=app_id,
        color=_DEFAULT_COLORS[hash(app_id) % len(_DEFAULT_COLORS)],
        monogram=_monogram(name),
    )


def _monogram(name: str) -> str:
    parts = [p for p in name.replace("-", " ").split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2]
    return (parts[0][0] + parts[1][0]).upper()


def parse_launch_points(payload: dict, tv_ip: str = "") -> list[AppMeta]:
    """Parse ``ssap://com.webos.applicationManager/listLaunchPoints`` payload."""
    items = payload.get("launchPoints") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return []
    out: list[AppMeta] = []
    seen: set[str] = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        app_id = it.get("id") or it.get("appId") or ""
        if not app_id or app_id in seen:
            continue
        seen.add(app_id)
        raw_title = it.get("title") or it.get("name") or ""
        title = (raw_title.strip() if isinstance(raw_title, str) else "") or app_id
        base = meta_for(app_id, title)
        if app_id not in _LOOKUP and title:
            out.append(AppMeta(
                name=title, app_id=app_id, color=base.color,
                monogram=_monogram(title),
            ))
        else:
            out.append(base)
    return out


def merge_with_curated(installed: list[AppMeta]) -> list[AppMeta]:
    seen = {m.app_id for m in installed}
    extras = [m for m in _CURATED if m.app_id not in seen]
    return installed + extras
