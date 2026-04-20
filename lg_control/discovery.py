"""SSDP discovery with subnet-scan fallback."""

from __future__ import annotations

import logging
import socket
import threading
from .config import is_valid_private_ip

log = logging.getLogger(__name__)

SSDP_ADDR = ("239.255.255.250", 1900)
SSDP_ST = "urn:lge-com:service:webos-second-screen:1"
WEBOS_WS_PORT = 3001


def _parse_ssdp_headers(data: bytes) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in data.decode("utf-8", errors="replace").splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            headers[k.strip().upper()] = v.strip()
    return headers


def _local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 53))
        return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return ""
    finally:
        s.close()


def _scan_subnet_for_tvs(port: int = WEBOS_WS_PORT, timeout: float = 0.5) -> list[str]:
    found: list[str] = []
    lock = threading.Lock()

    local_ip = _local_ip()
    if not is_valid_private_ip(local_ip):
        return found
    prefix = ".".join(local_ip.split(".")[:3])

    def _probe(ip: str) -> None:
        try:
            s = socket.create_connection((ip, port), timeout=timeout)
            s.close()
            with lock:
                if ip not in found:
                    found.append(ip)
        except OSError:
            pass

    threads: list[threading.Thread] = []
    for i in range(1, 255):
        ip = f"{prefix}.{i}"
        t = threading.Thread(target=_probe, args=(ip,), daemon=True)
        threads.append(t)
        t.start()
    for t in threads:
        t.join(timeout=3)
    return found


def discover_tvs(timeout: float = 3) -> list[str]:
    found: list[str] = []
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {SSDP_ADDR[0]}:{SSDP_ADDR[1]}\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 3\r\n"
        f"ST: {SSDP_ST}\r\n"
        "\r\n"
    )
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(timeout)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.sendto(msg.encode(), SSDP_ADDR)
        while True:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                break
            ip = addr[0]
            headers = _parse_ssdp_headers(data)
            if headers.get("ST") != SSDP_ST:
                continue
            if not is_valid_private_ip(ip):
                continue
            try:
                test = socket.create_connection((ip, WEBOS_WS_PORT), timeout=1)
                test.close()
                if ip not in found:
                    found.append(ip)
            except OSError:
                pass
    except OSError as exc:
        log.warning("SSDP discovery error: %s", exc)
    finally:
        sock.close()

    if not found:
        found = _scan_subnet_for_tvs()
    return found


