"""Wake-on-LAN for LG webOS TVs.

LG TVs respond to WoL only in standby, and only when:
  Settings → General → Mobile TV On → Turn on via Wi-Fi / Ethernet = ON.

Fully powered-off TVs cannot be woken from software. The diagnostic
``wait_for_tv`` poll is how we distinguish the two cases.
"""

from __future__ import annotations

import logging
import re
import socket
import subprocess
import time
from typing import Iterable

log = logging.getLogger(__name__)

WOL_PORTS = (9, 7)
WEBOS_WS_PORT = 3001

_MAC_RE = re.compile(r"^([0-9A-Fa-f]{2})[-:]?([0-9A-Fa-f]{2})[-:]?"
                     r"([0-9A-Fa-f]{2})[-:]?([0-9A-Fa-f]{2})[-:]?"
                     r"([0-9A-Fa-f]{2})[-:]?([0-9A-Fa-f]{2})$")

_ARP_MAC_RE = re.compile(
    r"([0-9A-Fa-f]{2}[-:][0-9A-Fa-f]{2}[-:][0-9A-Fa-f]{2}[-:]"
    r"[0-9A-Fa-f]{2}[-:][0-9A-Fa-f]{2}[-:][0-9A-Fa-f]{2})"
)


def normalize_mac(mac: str) -> str:
    """Return ``aa:bb:cc:dd:ee:ff`` or ``""`` if invalid."""
    m = _MAC_RE.match((mac or "").strip())
    if not m:
        return ""
    return ":".join(g.lower() for g in m.groups())


def build_magic_packet(mac: str) -> bytes:
    clean = normalize_mac(mac)
    if not clean:
        raise ValueError(f"Invalid MAC: {mac!r}")
    mac_bytes = bytes.fromhex(clean.replace(":", ""))
    return b"\xff" * 6 + mac_bytes * 16


def _subnet_broadcast(ip: str) -> str | None:
    """Best-effort /24 broadcast (works for the typical home /24).

    A full netmask lookup is overkill; home TVs live on /24 networks.
    """
    try:
        a, b, c, _ = ip.split(".")
        return f"{a}.{b}.{c}.255"
    except ValueError:
        return None


def send_magic_packet(
    mac: str,
    *,
    target_ip: str | None = None,
    broadcast: str = "255.255.255.255",
    ports: Iterable[int] = WOL_PORTS,
    repeat: int = 3,
    interval: float = 0.2,
) -> None:
    """Send magic packet(s). Broadcasts to limited + directed + unicast."""
    packet = build_magic_packet(mac)

    destinations: list[str] = [broadcast]
    if target_ip:
        sub = _subnet_broadcast(target_ip)
        if sub and sub not in destinations:
            destinations.append(sub)
        if target_ip not in destinations:
            destinations.append(target_ip)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(repeat):
            for dest in destinations:
                for port in ports:
                    try:
                        sock.sendto(packet, (dest, port))
                    except OSError as exc:
                        log.debug("WoL sendto %s:%s failed: %s", dest, port, exc)
            time.sleep(interval)
    finally:
        sock.close()


def lookup_mac_from_arp(ip: str) -> str:
    """Read the MAC for *ip* from the Windows ARP table."""
    if not ip:
        return ""
    try:
        # Prime the ARP cache with a tiny UDP probe (no response required).
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.2)
            try:
                s.sendto(b"\x00", (ip, 9))
            finally:
                s.close()
        except OSError:
            pass

        out = subprocess.run(
            ["arp", "-a", ip],
            capture_output=True,
            text=True,
            timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        for line in (out.stdout or "").splitlines():
            if ip in line:
                m = _ARP_MAC_RE.search(line)
                if m:
                    return normalize_mac(m.group(1))
    except (subprocess.SubprocessError, OSError) as exc:
        log.debug("ARP lookup failed for %s: %s", ip, exc)
    return ""


def wait_for_tv(ip: str, port: int = WEBOS_WS_PORT, *,
                timeout: float = 15.0, interval: float = 0.5) -> bool:
    """Poll *ip:port* until it accepts a TCP connection or *timeout* elapses."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            s = socket.create_connection((ip, port), timeout=interval)
            s.close()
            return True
        except OSError:
            time.sleep(interval)
    return False


def wake(mac: str, ip: str | None = None, *, wait: bool = True,
         timeout: float = 15.0) -> bool:
    """Send magic packet and optionally wait for the TV to come online."""
    try:
        send_magic_packet(mac, target_ip=ip)
    except ValueError as exc:
        log.warning("Could not build magic packet: %s", exc)
        return False
    if not (wait and ip):
        return True
    return wait_for_tv(ip, timeout=timeout)
