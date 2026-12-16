"""Beleefde webblaaier: wag tussen versoeke na dieselfde webwerf, respekteer robots.txt
en gee duidelike Afrikaanse foutboodskappe."""

from __future__ import annotations

import json
import threading
import time
import urllib.robotparser
from dataclasses import dataclass
from urllib.parse import urlsplit

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 ErfenisRadar/1.0"
)
MAX_BYTES = 6 * 1024 * 1024


class FetchError(Exception):
    """'n Fout met 'n verstaanbare boodskap vir die gebruiker."""


@dataclass
class Page:
    url: str
    status: int
    content: bytes
    headers: dict

    @property
    def text(self) -> str:
        ctype = self.headers.get("content-type", "")
        enc = None
        if "charset=" in ctype:
            enc = ctype.split("charset=")[-1].split(";")[0].strip()
        try:
            return self.content.decode(enc or "utf-8")
        except (LookupError, UnicodeDecodeError):
            return self.content.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)


class Fetcher:
    def __init__(self, delay: float = 3.0, timeout: float = 25.0, respect_robots: bool = True):
        self.delay = delay
        self.timeout = timeout
        self.respect_robots = respect_robots
        self._session = requests.Session()
        self._session.headers.update(
            {
                "User-Agent": USER_AGENT,
                "Accept-Language": "en-ZA,en;q=0.9,af;q=0.8",
            }
        )
        self._host_locks: dict[str, threading.Lock] = {}
        self._host_last: dict[str, float] = {}
        self.host_delay: dict[str, float] = {}  # per-webwerf uitsonderings, bv. nuusvoere
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self._meta = threading.Lock()

    def _host_lock(self, host: str) -> threading.Lock:
        with self._meta:
            return self._host_locks.setdefault(host, threading.Lock())

    def _robots_allows(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        with self._meta:
            known = base in self._robots
            parser = self._robots.get(base)
        if not known:
            parser = None
            try:
                resp = self._session.get(base + "/robots.txt", timeout=10)
                if resp.status_code == 200 and len(resp.content) < 500_000:
                    parser = urllib.robotparser.RobotFileParser()
                    parser.parse(resp.text.splitlines())
            except requests.RequestException:
                parser = None
            with self._meta:
                self._robots[base] = parser
        if parser is None:
            return True
        # Reëls vir "ErfenisRadar" geld eerste; anders die algemene "*"-reëls.
        return parser.can_fetch("ErfenisRadar", url)

    def get(self, url: str, accept: str | None = None) -> Page:
        host = urlsplit(url).netloc.lower()
        if not host:
            raise FetchError(f"Ongeldige adres: {url}")
        if not self._robots_allows(url):
            raise FetchError("Die webwerf se robots.txt vra dat hierdie bladsy nie outomaties gelees word nie.")
        headers = {"Accept": accept} if accept else {}
        with self._host_lock(host):
            delay = self.host_delay.get(host, self.delay)
            wait = self._host_last.get(host, 0) + delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                resp = self._session.get(url, headers=headers, timeout=self.timeout, stream=True)
                chunks, size = [], 0
                for chunk in resp.iter_content(65536):
                    size += len(chunk)
                    if size > MAX_BYTES:
                        break
                    chunks.append(chunk)
                content = b"".join(chunks)
            except requests.Timeout as exc:
                raise FetchError("Die webwerf het te lank gevat om te antwoord.") from exc
            except requests.ConnectionError as exc:
                raise FetchError("Kon nie aan die webwerf koppel nie (internet af, of die adres bestaan nie).") from exc
            except requests.RequestException as exc:
                raise FetchError(f"Netwerkfout: {exc.__class__.__name__}") from exc
            finally:
                self._host_last[host] = time.monotonic()

        if resp.status_code in (401, 403):
            raise FetchError(f"Die webwerf het toegang geweier ({resp.status_code}) — dit blokkeer moontlik outomatiese besoeke.")
        if resp.status_code == 404:
            raise FetchError("Bladsy nie gevind nie (404) — die adres het dalk verander.")
        if resp.status_code == 429:
            raise FetchError("Die webwerf sê ons besoek te gereeld (429). Verleng die interval.")
        if resp.status_code >= 400:
            raise FetchError(f"Die webwerf het 'n fout gegee ({resp.status_code}).")
        return Page(
            url=resp.url,
            status=resp.status_code,
            content=content,
            headers={k.lower(): v for k, v in resp.headers.items()},
        )
