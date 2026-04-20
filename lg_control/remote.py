"""webOS TV WebSocket client."""

from __future__ import annotations

import hashlib
import json
import logging
import ssl
import threading
import time
from typing import Any

import websocket

from . import config
from . import wol

log = logging.getLogger(__name__)

WEBOS_WS_PORT = 3001

MANIFEST: dict[str, Any] = {
    "manifestVersion": 1,
    "appVersion": "1.1",
    "signed": {
        "created": "20140509",
        "appId": "com.lge.test",
        "vendorId": "com.lge",
        "localizedAppNames": {
            "": "LG Remote App",
            "ko-KR": "LG Remote App",
            "zxx-XX": "LG Remote App",
        },
        "localizedVendorNames": {"": "LG Electronics"},
        "permissions": [
            "TEST_SECURE", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD",
            "READ_INSTALLED_APPS", "READ_LGE_SDX", "READ_NOTIFICATIONS",
            "SEARCH", "WRITE_SETTINGS", "WRITE_NOTIFICATION_ALERT",
            "CONTROL_POWER", "READ_CURRENT_CHANNEL", "READ_RUNNING_APPS",
            "READ_UPDATE_INFO", "UPDATE_FROM_REMOTE_APP",
            "READ_LGE_TV_INPUT_EVENTS", "READ_TV_CURRENT_TIME",
            "LAUNCH", "LAUNCH_WEBAPP", "CONTROL_AUDIO", "CONTROL_DISPLAY",
            "CONTROL_INPUT_JOYSTICK", "CONTROL_INPUT_MEDIA_RECORDING",
            "CONTROL_INPUT_MEDIA_PLAYBACK", "CONTROL_INPUT_TV",
            "CONTROL_TV_SCREEN", "READ_INPUT_DEVICE_LIST",
            "CONTROL_INPUT_END_POINT", "CONTROL_TV_DISPLAY", "READ_SETTINGS",
        ],
        "serial": "2f930e2d2cfe083771f68e4fe7bb07",
    },
    "permissions": [
        "TEST_SECURE", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD",
        "READ_INSTALLED_APPS", "READ_LGE_SDX", "READ_NOTIFICATIONS",
        "SEARCH", "WRITE_SETTINGS", "WRITE_NOTIFICATION_ALERT",
        "CONTROL_POWER", "READ_CURRENT_CHANNEL", "READ_RUNNING_APPS",
        "READ_UPDATE_INFO", "UPDATE_FROM_REMOTE_APP",
        "READ_LGE_TV_INPUT_EVENTS", "READ_TV_CURRENT_TIME",
        "LAUNCH", "LAUNCH_WEBAPP", "CONTROL_AUDIO", "CONTROL_DISPLAY",
        "CONTROL_INPUT_JOYSTICK", "CONTROL_INPUT_MEDIA_RECORDING",
        "CONTROL_INPUT_MEDIA_PLAYBACK", "CONTROL_INPUT_TV",
        "CONTROL_TV_SCREEN", "READ_INPUT_DEVICE_LIST",
        "CONTROL_INPUT_END_POINT", "CONTROL_TV_DISPLAY", "READ_SETTINGS",
    ],
    "signatures": [{
        "signatureVersion": 1,
        "signature": (
            "eyJhbGdvcml0aG0iOiJSU0EtU0hBMjU2Iiwia2V5SWQiOiJ0ZXN0LXNpZ25pbmctY2VydCIs"
            "InNpZ25hdHVyZVZlcnNpb24iOjF9.hrVRgjCwXVvE2OOSpDZ58hR+59aFNwYDyjQgKk3auEc"
            "LIeCYOxLOk6sF2fq4vVVFkkRMPa/MB5FRqRXEqkdJBwIBNp1UNS+vELhMNCsS81YNpGFckSC"
            "j6fHnOdaLR/GjqjEhwkGcOh5Mbou7L2b/TkXjUd9r/dl0gSCBCBG7hRKkPE7SoAQ2mIhm2Yb+"
            "SEGI8YwsWLqs8OHRB5TesylS5l7QAo80M5jSOGbGGu4PkS0wMV4TTxOXYJnbk0V7tk5XAo3CY"
            "RwBNmzOPCM7mJH8vlCraTXXx0xSZ/XRnwElpSZ/AhN6Wi0byRHp+gZJBFKgMEMGrLQdG5ZMhA"
            "29MQ0Xw=="
        ),
    }],
}


def _cert_fingerprint(ws: websocket.WebSocket) -> str:
    der = ws.sock.getpeercert(binary_form=True)
    return hashlib.sha256(der).hexdigest()


class TVRemote:
    """Thread-safe LG webOS remote client.

    ``connect`` is idempotent. All ``send*`` methods auto-reconnect on demand.
    On a successful pair, the client key is persisted (DPAPI-encrypted) and
    the TV's MAC is captured for WoL.
    """

    def __init__(self, ip: str = "", key: str = ""):
        self.ws: websocket.WebSocket | None = None
        self.ip = ip
        self.client_key = key
        self._lock = threading.RLock()

    # ----- connection -----

    def connect(self) -> bool:
        with self._lock:
            if not self.ip:
                return False
            if not config.is_valid_private_ip(self.ip):
                log.warning("Refusing to connect to non-private IP %s", self.ip)
                return False
            try:
                ws = websocket.create_connection(
                    f"wss://{self.ip}:{WEBOS_WS_PORT}",
                    sslopt={"cert_reqs": ssl.CERT_NONE},
                    timeout=5,
                    origin="null",
                )
            except (websocket.WebSocketException, OSError) as exc:
                log.warning("Connection failed: %s", exc)
                self.ws = None
                return False

            try:
                fp = _cert_fingerprint(ws)
                saved = config.load_cert_pin(self.ip)
                if saved and fp != saved:
                    log.warning("Cert fingerprint mismatch for %s", self.ip)
                    ws.close()
                    self.ws = None
                    return False
                if not saved:
                    config.save_cert_pin(self.ip, fp)
            except Exception as exc:
                log.debug("Could not verify cert pin: %s", exc)

            payload: dict[str, Any] = {"pairingType": "PROMPT", "manifest": MANIFEST}
            if self.client_key:
                payload["client-key"] = self.client_key

            try:
                ws.send(json.dumps({"type": "register", "id": "reg", "payload": payload}))
                for _ in range(10):
                    raw = ws.recv()
                    if not raw:
                        continue
                    d = json.loads(raw)
                    if d.get("type") == "registered":
                        new_key = d.get("payload", {}).get("client-key", "")
                        if new_key:
                            self.client_key = new_key
                            config.save_config({"tv_ip": self.ip})
                            config.save_client_key(self.ip, new_key)
                        self.ws = ws
                        self._capture_mac_async()
                        return True
            except (websocket.WebSocketException, OSError, ValueError) as exc:
                log.warning("Registration failed: %s", exc)
            try:
                ws.close()
            except Exception:
                pass
            self.ws = None
            return False

    def disconnect(self) -> None:
        with self._lock:
            ws, self.ws = self.ws, None
            if ws is not None:
                try:
                    ws.close()
                except Exception:
                    pass

    @property
    def connected(self) -> bool:
        return self.ws is not None and getattr(self.ws, "connected", False)

    def _capture_mac_async(self) -> None:
        ip = self.ip
        if not ip or config.load_mac(ip):
            return

        def _run() -> None:
            time.sleep(0.3)
            mac = wol.lookup_mac_from_arp(ip)
            if mac:
                config.save_mac(ip, mac)
                log.info("Captured MAC for %s: %s", ip, mac)

        threading.Thread(target=_run, daemon=True).start()

    # ----- request/response -----

    def send(self, uri: str, payload: dict | None = None,
             *, timeout: float = 5.0) -> dict:
        with self._lock:
            if not self.connected and not self.connect():
                return {"payload": {"returnValue": False}, "error": "Not connected"}
            assert self.ws is not None
            msg: dict[str, Any] = {"type": "request", "id": "cmd", "uri": uri}
            if payload is not None:
                msg["payload"] = payload
            try:
                self.ws.settimeout(timeout)
                self.ws.send(json.dumps(msg))
                raw = self.ws.recv()
                return json.loads(raw) if raw else {"payload": {"returnValue": False}}
            except (websocket.WebSocketException, OSError, ValueError) as exc:
                log.warning("send(%s) failed: %s", uri, exc)
                self.disconnect()
                return {"payload": {"returnValue": False}, "error": str(exc)}

    def send_button(self, name: str) -> None:
        with self._lock:
            try:
                d = self.send("ssap://com.webos.service.networkinput/getPointerInputSocket")
                sock_path = d.get("payload", {}).get("socketPath", "")
                if not sock_path:
                    return
                ptr = websocket.create_connection(
                    sock_path,
                    sslopt={"cert_reqs": ssl.CERT_NONE},
                    timeout=3,
                    origin="null",
                )
                ptr.send(f"type:button\nname:{name}\n\n")
                time.sleep(0.15)
                ptr.close()
            except (websocket.WebSocketException, OSError) as exc:
                log.warning("send_button(%s) failed: %s", name, exc)

    # ----- convenience -----

    def launch_app(self, app_id: str) -> dict:
        return self.send("ssap://system.launcher/launch", {"id": app_id})

    def list_launch_points(self) -> list[dict]:
        r = self.send("ssap://com.webos.applicationManager/listLaunchPoints")
        pts = r.get("payload", {}).get("launchPoints") if isinstance(r, dict) else None
        return pts if isinstance(pts, list) else []

    def get_foreground_app(self) -> str:
        r = self.send("ssap://com.webos.applicationManager/getForegroundAppInfo")
        return r.get("payload", {}).get("appId", "")

    def get_volume(self) -> tuple[int, bool]:
        r = self.send("ssap://audio/getVolume")
        pl = r.get("payload", {}) if isinstance(r, dict) else {}
        vs = pl.get("volumeStatus", pl)
        return int(vs.get("volume", 0) or 0), bool(vs.get("muteStatus", False))

    def set_volume(self, v: int) -> None:
        self.send("ssap://audio/setVolume", {"volume": int(max(0, min(100, v)))})

    def set_mute(self, muted: bool) -> None:
        self.send("ssap://audio/setMute", {"mute": bool(muted)})

    def power_off(self) -> None:
        self.send("ssap://system/turnOff")

    def send_text(self, text: str) -> None:
        self.send("ssap://com.webos.service.ime/insertText",
                  {"text": text, "replace": 0})

    def send_enter(self) -> None:
        self.send("ssap://com.webos.service.ime/sendEnterKey")

    def send_delete(self, count: int = 1) -> None:
        self.send("ssap://com.webos.service.ime/deleteCharacters",
                  {"count": int(count)})

    def switch_input(self, input_id: str) -> None:
        self.send("ssap://tv/switchInput", {"inputId": input_id})

    def list_inputs(self) -> list[dict]:
        r = self.send("ssap://tv/getExternalInputList")
        arr = r.get("payload", {}).get("devices") if isinstance(r, dict) else None
        return arr if isinstance(arr, list) else []
