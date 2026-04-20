"""Per-TV configuration, DPAPI-encrypted credentials, TOFU cert pinning."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

CONFIG_PATH = Path.home() / ".lg-control.json"


# ---------------------------------------------------------------------------
# DPAPI (Windows credential protection) — lazy-loaded so the module imports
# on non-Windows hosts (for tests/CI).
# ---------------------------------------------------------------------------


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _crypt32():
    return ctypes.windll.crypt32


def _kernel32():
    return ctypes.windll.kernel32


def dpapi_encrypt(plaintext: str) -> str:
    data = plaintext.encode("utf-8")
    blob_in = _DATA_BLOB(len(data), ctypes.create_string_buffer(data, len(data)))
    blob_out = _DATA_BLOB()
    if not _crypt32().CryptProtectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("CryptProtectData failed")
    raw = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    _kernel32().LocalFree(blob_out.pbData)
    return base64.b64encode(raw).decode("ascii")


def dpapi_decrypt(b64blob: str) -> str:
    raw = base64.b64decode(b64blob)
    blob_in = _DATA_BLOB(len(raw), ctypes.create_string_buffer(raw, len(raw)))
    blob_out = _DATA_BLOB()
    if not _crypt32().CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)
    ):
        raise OSError("CryptUnprotectData failed")
    plaintext = ctypes.string_at(blob_out.pbData, blob_out.cbData).decode("utf-8")
    _kernel32().LocalFree(blob_out.pbData)
    return plaintext


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_IP_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


def is_valid_private_ip(ip: str) -> bool:
    m = _IP_RE.match(ip or "")
    if not m:
        return False
    octets = tuple(int(g) for g in m.groups())
    if any(o < 0 or o > 255 for o in octets):
        return False
    a, b, _, _ = octets
    if a == 10:
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    if a == 192 and b == 168:
        return True
    if a == 169 and b == 254:
        return True
    return False


# ---------------------------------------------------------------------------
# Config I/O
# ---------------------------------------------------------------------------

def load_config() -> dict[str, Any]:
    try:
        with open(CONFIG_PATH) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        log.debug("Could not load config: %s", exc)
        return {}


def save_config(data: dict[str, Any]) -> None:
    try:
        existing = load_config()
        existing.update(data)
        with open(CONFIG_PATH, "w") as f:
            json.dump(existing, f, indent=2)
    except OSError as exc:
        log.warning("Could not save config: %s", exc)


def _tv_cfg(ip: str) -> dict[str, Any]:
    return load_config().get("tvs", {}).get(ip, {})


def _save_tv_cfg(ip: str, data: dict[str, Any]) -> None:
    cfg = load_config()
    cfg.setdefault("tvs", {}).setdefault(ip, {}).update(data)
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(cfg, f, indent=2)
    except OSError as exc:
        log.warning("Could not save TV config: %s", exc)


def migrate_legacy_config() -> None:
    cfg = load_config()
    tv_ip = cfg.get("tv_ip", "")
    if not tv_ip:
        return
    needs_save = False
    tvs = cfg.setdefault("tvs", {})
    tv = tvs.setdefault(tv_ip, {})
    if "client_key_encrypted" in cfg and "client_key_encrypted" not in tv:
        tv["client_key_encrypted"] = cfg.pop("client_key_encrypted")
        needs_save = True
    if "client_key" in cfg:
        plain = cfg.pop("client_key")
        if plain and "client_key_encrypted" not in tv:
            try:
                tv["client_key_encrypted"] = dpapi_encrypt(plain)
            except OSError:
                pass
        needs_save = True
    if "cert_pin" in cfg and "cert_pin" not in tv:
        tv["cert_pin"] = cfg.pop("cert_pin")
        needs_save = True
    if needs_save:
        try:
            with open(CONFIG_PATH, "w") as f:
                json.dump(cfg, f, indent=2)
        except OSError as exc:
            log.warning("Could not write migrated config: %s", exc)


# ---------------------------------------------------------------------------
# Client key
# ---------------------------------------------------------------------------

def load_client_key(ip: str) -> str:
    if not ip:
        return ""
    enc = _tv_cfg(ip).get("client_key_encrypted", "")
    if not enc:
        return ""
    try:
        return dpapi_decrypt(enc)
    except OSError:
        return ""


def save_client_key(ip: str, key: str) -> None:
    if not ip or not key:
        return
    try:
        _save_tv_cfg(ip, {"client_key_encrypted": dpapi_encrypt(key)})
    except OSError as exc:
        log.warning("Could not save client key: %s", exc)


# ---------------------------------------------------------------------------
# Cert pin
# ---------------------------------------------------------------------------

def load_cert_pin(ip: str) -> str:
    return _tv_cfg(ip).get("cert_pin", "")


def save_cert_pin(ip: str, fingerprint: str) -> None:
    _save_tv_cfg(ip, {"cert_pin": fingerprint})


# ---------------------------------------------------------------------------
# MAC address (for Wake-on-LAN)
# ---------------------------------------------------------------------------

def load_mac(ip: str) -> str:
    return _tv_cfg(ip).get("mac", "")


def save_mac(ip: str, mac: str) -> None:
    if mac:
        _save_tv_cfg(ip, {"mac": mac})


# ---------------------------------------------------------------------------
# TV nickname (user-assigned, shown in the selector)
# ---------------------------------------------------------------------------

def load_tv_name(ip: str) -> str:
    return _tv_cfg(ip).get("name", "")


def save_tv_name(ip: str, name: str) -> None:
    if not ip:
        return
    _save_tv_cfg(ip, {"name": (name or "").strip()})


def display_name(ip: str) -> str:
    name = load_tv_name(ip).strip()
    return name or ip


# ---------------------------------------------------------------------------
# UI preferences
# ---------------------------------------------------------------------------

def load_prefs() -> dict[str, Any]:
    return load_config().get("prefs", {}) or {}


def save_pref(key: str, value: Any) -> None:
    cfg = load_config()
    prefs = cfg.setdefault("prefs", {})
    prefs[key] = value
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(cfg, f, indent=2)
    except OSError as exc:
        log.warning("Could not save pref: %s", exc)


# ---------------------------------------------------------------------------
# Favorites (app IDs, user-pinned)
# ---------------------------------------------------------------------------

DEFAULT_FAVORITES = [
    "netflix",
    "youtube.leanback.v4",
    "com.apple.appletv",
    "com.wbd.stream",
    "com.disney.disneyplus-prod",
    "amazon",
    "hulu",
    "com.peacock.tv",
    "com.fubo.mobile",
]


def load_favorites() -> list[str]:
    cfg = load_config()
    favs = cfg.get("favorites")
    if isinstance(favs, list) and favs:
        return [str(x) for x in favs]
    return list(DEFAULT_FAVORITES)


def save_favorites(favs: list[str]) -> None:
    save_config({"favorites": list(favs)})
