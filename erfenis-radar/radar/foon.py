"""Foon-toegang: gebruik die kontrolepaneel op jou iPhone (dieselfde Wi-Fi of via Tailscale).

Die paneel bly beskerm: net jou eie rekenaar (localhost) kom sonder sleutel in. 'n Foon
moet een keer die QR-kode skandeer (of die 6-syfer PIN intik); daarna onthou Safari dit.
"""

from __future__ import annotations

import hmac
import secrets
import socket
import threading
import time

from . import config

COOKIE = "radar_sessie"
MAX_FAILS = 8
LOCK_SECONDS = 15 * 60


def lan_ip() -> str:
    """Die rekenaar se adres op die plaaslike netwerk (bv. 192.168.1.23). Stuur geen data nie."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def ensure_secrets() -> dict:
    """Maak 'n PIN en 'n lang sleutel as dit nog nie bestaan nie. Gee die foon-instellings terug."""
    settings = config.load("instellings")
    foon = settings.setdefault("foon", {})
    changed = False
    if not foon.get("sleutel"):
        foon["sleutel"] = secrets.token_urlsafe(24)
        changed = True
    if not foon.get("pin"):
        foon["pin"] = f"{secrets.randbelow(1_000_000):06d}"
        changed = True
    if changed:
        config.save("instellings", settings)
    return foon


def new_secrets() -> dict:
    """Nuwe PIN en sleutel: alle fone moet weer koppel (bv. as jou foon gesteel is)."""
    settings = config.load("instellings")
    foon = settings.setdefault("foon", {})
    foon["sleutel"] = secrets.token_urlsafe(24)
    foon["pin"] = f"{secrets.randbelow(1_000_000):06d}"
    config.save("instellings", settings)
    return foon


def link_url(port: int) -> str:
    foon = ensure_secrets()
    return f"http://{lan_ip()}:{port}/koppel?sleutel={foon['sleutel']}"


def qr_svg(text: str) -> str:
    try:
        import segno
    except ImportError:
        return ""
    return segno.make(text, error="m").svg_inline(scale=5, dark="#2a2418", light="#ffffff", border=2)


def valid_session(cookie_value: str | None) -> bool:
    foon = config.load("instellings").get("foon") or {}
    if not foon.get("aktief"):
        return False
    key = foon.get("sleutel") or ""
    return bool(cookie_value and key and hmac.compare_digest(cookie_value, key))


def valid_key(value: str | None) -> bool:
    return valid_session(value)


class PinGuard:
    """Teen raaiwerk: na 8 verkeerde PINs is daardie toestel 15 minute uitgesluit."""

    def __init__(self):
        self._fails: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def locked(self, client: str) -> bool:
        with self._lock:
            recent = [t for t in self._fails.get(client, []) if time.time() - t < LOCK_SECONDS]
            self._fails[client] = recent
            return len(recent) >= MAX_FAILS

    def check(self, client: str, pin: str) -> bool:
        if self.locked(client):
            return False
        foon = config.load("instellings").get("foon") or {}
        ok = bool(foon.get("pin")) and hmac.compare_digest(str(pin).strip(), str(foon["pin"]))
        if not ok:
            with self._lock:
                self._fails.setdefault(client, []).append(time.time())
        return ok
