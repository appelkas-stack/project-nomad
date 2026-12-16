"""Kontrolepaneel: 'n klein webbediener op http://localhost:8765.

Verstek: net jou eie rekenaar het toegang. Met "Foon-toegang" aan luister dit ook op die
plaaslike netwerk, maar dan moet elke ander toestel eers met die QR-kode of PIN koppel."""

from __future__ import annotations

import hashlib
import html
import json
import re
import secrets
import smtplib
import threading
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .. import __version__, config, foon
from ..alerts import Alerter, telegram_find_chat_id
from ..bronne import domain_of, outo
from ..db import Database
from ..fetch import FetchError
from ..matcher import Matcher
from ..scanner import Scanner

STATIC = Path(__file__).resolve().parent
MAX_BODY = 2 * 1024 * 1024


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:40] or "bron"


PUBLIC_FILES = {
    "/ikoon-180.png": "image/png",
    "/ikoon-192.png": "image/png",
    "/ikoon-512.png": "image/png",
    "/fonte/fonte.css": "text/css; charset=utf-8",
    "/fonte/Cinzel.woff2": "font/woff2",
    "/fonte/EBGaramond.woff2": "font/woff2",
    "/fonte/EBGaramond-italic.woff2": "font/woff2",
    "/fonte/SpecialElite.woff2": "font/woff2",
}

LOGIN_HTML = """<!DOCTYPE html><html lang="af"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="theme-color" content="#2a190d">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="apple-touch-icon" href="/ikoon-180.png"><link rel="stylesheet" href="/fonte/fonte.css">
<title>Erfenis-Radar — koppel</title>
<style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;box-sizing:border-box;
background:radial-gradient(ellipse 80% 50% at 50% 0,rgba(255,190,100,.18),transparent 70%),
repeating-linear-gradient(90deg,rgba(255,235,200,.02) 0 1px,transparent 1px 7px,rgba(0,0,0,.05) 7px 9px,transparent 9px 23px),
linear-gradient(180deg,#2c1b10,#140c07);font:19px/1.5 'EB Garamond',Georgia,serif;color:#2b1d12}
form{width:min(92vw,390px);padding:30px 26px 26px;text-align:center;border-radius:2px;
background:radial-gradient(circle at 15% 8%,rgba(255,255,255,.55),transparent 42%),radial-gradient(circle at 85% 95%,rgba(150,105,40,.2),transparent 55%),#f3e6c8;
box-shadow:0 0 0 1px #6b4a24,0 0 0 7px #c9a24a,0 0 0 8px #5e4212,0 20px 50px rgba(0,0,0,.6),inset 0 0 50px rgba(140,100,40,.25)}
h1{margin:12px 0 2px;font:700 25px 'Cinzel',Georgia,serif;letter-spacing:4px;text-transform:uppercase;color:#4a2c16}
.sub{margin:0 0 4px;font-style:italic;color:#5a4630;font-size:16px}
p{color:#5a4630;font-size:17px}hr{border:0;border-top:3px double #c3a774;margin:14px 0}
input{font:700 30px 'Cinzel',Georgia,serif;letter-spacing:10px;text-align:center;width:100%;padding:12px;border:1px solid #a88a58;
border-radius:3px;box-sizing:border-box;background:#fffaf0;color:#2b1d12;box-shadow:inset 0 1px 3px rgba(90,60,20,.2)}
button{margin-top:16px;width:100%;font:700 17px 'Cinzel',Georgia,serif;letter-spacing:1.5px;padding:14px;border:1px solid #5e4212;
border-radius:4px;color:#2b1d12;background:linear-gradient(180deg,#f6df98,#d0a648 45%,#a77d2c);
box-shadow:inset 0 1px 0 rgba(255,255,255,.65),0 2px 5px rgba(0,0,0,.4)}
.err{color:#8e2a1c;font-weight:600}</style></head><body>
<form method="post" action="/koppel"><img src="/ikoon-180.png" width="76" height="76" alt="" style="border-radius:17px;box-shadow:0 3px 8px rgba(0,0,0,.4)">
<h1>Erfenis-Radar</h1><p class="sub">Die Argief</p><hr>
<p>Tik die 6-syfer PIN wat op jou rekenaar wys (Instellings → iPhone).</p>
{fout}<input name="pin" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="one-time-code" autofocus required>
<button type="submit">Koppel my iPhone</button></form></body></html>"""


class App:
    def __init__(self, db: Database, scanner: Scanner, port: int):
        self.db = db
        self.scanner = scanner
        self.port = port
        self.manager = None  # ServerManager, vir foon-toegang aan/af
        self.pin_guard = foon.PinGuard()

    # ---------- helpers ----------
    def thresholds(self):
        return self.scanner.thresholds()

    def _scan_async(self, only=None):
        if self.scanner.busy:
            return False
        threading.Thread(target=self.scanner.scan, kwargs={"force": True, "only": only}, daemon=True).start()
        return True

    # ---------- GET ----------
    def status(self, _q):
        minimum, threshold, warm = self.thresholds()
        settings = config.load("instellings")
        alerter = Alerter(settings)
        statuses = self.db.all_source_status()
        bronne = [b for b in config.load("bronne").get("bronne", []) if b.get("aktief", True)]
        probleme = [b["naam"] for b in bronne if (statuses.get(b["id"]) or {}).get("foute_agtereen", 0) >= 1]
        return {
            "weergawe": __version__,
            "besig": self.scanner.busy,
            "vordering": self.scanner.progress,
            "laaste_skandering": self.db.get_meta("laaste_skandering"),
            "volgende_oor_min": self.scanner.next_run_in_minutes(),
            "tellings": self.db.counts(minimum, warm),
            "drempels": {"minimum": minimum, "kennisgewing": threshold, "warm": warm},
            "telegram_gereed": alerter.telegram_ready,
            "epos_gereed": alerter.email_ready,
            "push_gereed": alerter.ntfy_ready,
            "aantal_bronne": len(bronne),
            "bronne_met_probleme": probleme,
            "foon_aktief": bool((settings.get("foon") or {}).get("aktief")),
            "log": self.db.recent_log(12),
        }

    def vondste(self, q):
        minimum, _, warm = self.thresholds()
        return {
            "vondste": self.db.finds(
                minimum,
                filter_=q.get("filter", "alles"),
                query=q.get("q", ""),
                onderwerp=q.get("onderwerp", ""),
                limit=min(int(q.get("limit", 120)), 500),
                offset=int(q.get("offset", 0)),
                warm=warm,
            ),
            "warm": warm,
        }

    def soeklys_get(self, _q):
        return config.load("soeklys")

    def bronne_get(self, _q):
        data = config.load("bronne")
        statuses = self.db.all_source_status()
        minimum, _, _ = self.thresholds()
        counts = self.db.source_find_counts(minimum)
        for b in data.get("bronne", []):
            b["_status"] = statuses.get(b["id"], {})
            b["_vondste"] = counts.get(b["id"], 0)
        return {"bronne": data.get("bronne", []), "ontdek": self.db.discovered()}

    def instellings_get(self, _q):
        return config.load("instellings")

    # ---------- POST ----------
    def vonds_status(self, body):
        status = body.get("status")
        if status not in ("nuut", "gesien", "gemerk", "verberg"):
            raise ValueError("Ongeldige status")
        self.db.set_status(body["sleutel"], status)
        return {"ok": True}

    def alles_gelees(self, _body):
        self.db.mark_all_read()
        return {"ok": True}

    def soeklys_post(self, body):
        if not isinstance(body.get("onderwerpe"), list):
            raise ValueError("Soeklys moet 'onderwerpe' bevat.")
        for t in body["onderwerpe"]:
            if not t.get("id"):
                t["id"] = _slug(t.get("naam", "onderwerp")) + "-" + str(abs(hash(t.get("naam", ""))) % 10000)
        Matcher(body)  # valideer: gooi 'n fout as iets nie kompileer nie
        old = config.load("soeklys")
        old_ids = {t["id"] for t in old.get("onderwerpe", [])}
        new_ids = {t["id"] for t in body["onderwerpe"]}
        body["verwyder"] = sorted(set(old.get("verwyder", [])) | (old_ids - new_ids))
        config.save("soeklys", body)
        self.scanner.reload()
        changed = self.db.rescore_all(self.scanner.matcher)
        return {"ok": True, "herbereken": changed}

    def bronne_post(self, body):
        bronne = body.get("bronne")
        if not isinstance(bronne, list):
            raise ValueError("Ongeldige bronne-lys")
        clean = [{k: v for k, v in b.items() if not k.startswith("_")} for b in bronne]
        data = config.load("bronne")
        old_ids = {b["id"] for b in data.get("bronne", [])}
        new_ids = {b["id"] for b in clean}
        data["bronne"] = clean
        data["verwyder"] = sorted(set(data.get("verwyder", [])) | (old_ids - new_ids))
        config.save("bronne", data)
        return {"ok": True}

    def bron_nuut(self, body):
        url = (body.get("url") or "").strip()
        if not url:
            raise ValueError("Plak eers 'n webadres.")
        try:
            found = outo.detect(self.scanner.fetcher, url)
        except FetchError as exc:
            raise ValueError(f"Kon nie die webwerf oopmaak nie: {exc}") from exc
        data = config.load("bronne")
        naam = (body.get("naam") or "").strip() or domain_of(found["url"])
        bron_id = _slug(naam)
        existing = {b["id"] for b in data.get("bronne", [])}
        n = 2
        base_id = bron_id
        while bron_id in existing:
            bron_id = f"{base_id}-{n}"
            n += 1
        bron = {
            "id": bron_id, "naam": naam, "tipe": found["tipe"], "url": found["url"], "aktief": True,
            "interval_minute": int(body.get("interval_minute") or 20), "kategorie": "Eie byvoeging",
            "nota": found.get("nota", ""),
        }
        if found.get("_woo_endpoint"):
            self.db.update_source_status(bron_id, ontdekte_tipe=f"woocommerce|{found['_woo_endpoint']}")
            bron["tipe"] = "outo"
        data.setdefault("bronne", []).append(bron)
        if bron_id in data.get("verwyder", []):
            data["verwyder"].remove(bron_id)
        config.save("bronne", data)
        self._scan_async(only=[bron_id])
        return {"ok": True, "bron": bron, "voere": found.get("voere", [])}

    def bron_toets(self, body):
        bron = next((b for b in config.load("bronne").get("bronne", []) if b["id"] == body.get("id")), None)
        if not bron:
            raise ValueError("Bron nie gevind nie")
        if self.scanner.busy:
            raise ValueError("Die radar is reeds besig om te skandeer — probeer oor 'n minuut weer.")
        self.db.update_source_status(bron["id"], gewaarsku=0)
        return self.scanner.scan_source(bron)

    def ontdek_post(self, body):
        dom = body.get("domein", "")
        if body.get("aksie") == "voeg":
            res = self.bron_nuut({"url": f"https://{dom}", "naam": dom})
            self.db.set_discovered_status(dom, "bygevoeg")
            return res
        self.db.set_discovered_status(dom, "geïgnoreer")
        return {"ok": True}

    def instellings_post(self, body):
        current = config.load("instellings")
        current.update({k: v for k, v in body.items() if not k.startswith("_") and k not in ("foon", "ntfy")})
        config.save("instellings", current)
        self.scanner.reload()
        return {"ok": True}

    # ---------- foon ----------
    def foon_get(self, _q):
        info = foon.ensure_secrets()
        url = foon.link_url(self.port)
        return {
            "aktief": bool(info.get("aktief")),
            "url": url,
            "adres": f"http://{foon.lan_ip()}:{self.port}",
            "pin": info.get("pin"),
            "qr": foon.qr_svg(url),
        }

    def foon_post(self, body):
        settings = config.load("instellings")
        settings.setdefault("foon", {})["aktief"] = bool(body.get("aktief"))
        config.save("instellings", settings)
        foon.ensure_secrets()
        if self.manager:
            self.manager.apply_later(bool(body.get("aktief")))
        return {"ok": True}

    def foon_nuut(self, _body):
        foon.new_secrets()
        return self.foon_get({})

    # ---------- push (ntfy) ----------
    def ntfy_get(self, _q):
        settings = config.load("instellings")
        push = settings.setdefault("ntfy", {})
        if not push.get("onderwerp"):
            # Die onderwerp-naam is die "sleutel": lank en onraaibaar.
            push["onderwerp"] = "erfenis-radar-" + secrets.token_hex(6)
            push.setdefault("bediener", "https://ntfy.sh")
            config.save("instellings", settings)
        return {"aktief": bool(push.get("aktief")), "onderwerp": push["onderwerp"],
                "bediener": push.get("bediener") or "https://ntfy.sh"}

    def ntfy_post(self, body):
        info = self.ntfy_get({})
        settings = config.load("instellings")
        settings["ntfy"]["aktief"] = bool(body.get("aktief"))
        config.save("instellings", settings)
        self.scanner.reload()
        return {**info, "aktief": settings["ntfy"]["aktief"]}

    def ntfy_toets(self, _body):
        alerter = Alerter(config.load("instellings"))
        if not alerter.ntfy_ready:
            raise ValueError("Skakel eers push-kennisgewings aan.")
        try:
            alerter.ntfy_text("Erfenis-Radar is gekoppel ✓", "Van nou af kry jy elke nuwe vonds hier, met 'n foto. "
                                                             "Tik op 'n kennisgewing om die stuk oop te maak.")
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"Kon nie stuur nie: {exc}") from exc
        return {"ok": True}

    def skandeer(self, _body):
        started = self._scan_async()
        return {"ok": True, "begin": started}

    def telegram_chat_id(self, body):
        token = (body.get("token") or "").strip()
        if not token:
            raise ValueError("Plak eers die bot-token.")
        try:
            found = telegram_find_chat_id(token)
        except Exception as exc:  # noqa: BLE001
            found = self._bot_seen_chat(token)
            if not found:
                raise ValueError(f"Telegram: {exc}") from exc
        found = found or self._bot_seen_chat(token)
        if not found:
            raise ValueError("Geen boodskap gevind nie. Stuur eers 'hallo' vir jou bot in Telegram en probeer weer.")
        chat_id, naam = found
        settings = config.load("instellings")
        settings.setdefault("telegram", {}).update({"token": token, "chat_id": chat_id, "aktief": True})
        config.save("instellings", settings)
        self.scanner.reload()
        return {"ok": True, "chat_id": chat_id, "naam": naam}

    def _bot_seen_chat(self, token: str):
        # As die radar se Telegram-bot reeds loop, het hy die boodskap self gelees en onthou.
        try:
            seen = json.loads(self.db.get_meta("telegram_laaste_chat") or "{}")
        except ValueError:
            return None
        if seen.get("id") and seen.get("token") == hashlib.sha1(token.encode()).hexdigest()[:12]:
            return str(seen["id"]), seen.get("naam", "")
        return None

    def telegram_toets(self, _body):
        alerter = Alerter(config.load("instellings"))
        if not alerter.telegram_ready:
            raise ValueError("Telegram is nog nie opgestel nie.")
        alerter.telegram_text("✅ <b>Erfenis-Radar</b> is gekoppel! Hier kom jou vondste.")
        return {"ok": True}

    def epos_toets(self, _body):
        alerter = Alerter(config.load("instellings"))
        if not alerter.email_ready:
            raise ValueError("E-pos is nog nie opgestel nie.")
        try:
            alerter.email("Erfenis-Radar: jou ekspedisie-verslae kom hierheen",
                          "<p style='font-size:18px'>✅ <b>Dit werk!</b></p><p>Elke nuwe vonds kom voortaan hierheen, "
                          "met 'n foto en 'n knoppie om die stuk dadelik oop te maak.</p>")
        except smtplib.SMTPAuthenticationError as exc:
            raise ValueError("Die e-posdiens het die wagwoord geweier. Gebruik 'n App-wagwoord (nie jou gewone "
                             "wagwoord nie) — sien die stappe hierbo.") from exc
        except (OSError, smtplib.SMTPException) as exc:
            raise ValueError(f"Kon nie die e-pos stuur nie: {exc}") from exc
        return {"ok": True}


def make_handler(app: App):
    get_routes = {
        "/api/status": app.status,
        "/api/vondste": app.vondste,
        "/api/soeklys": app.soeklys_get,
        "/api/bronne": app.bronne_get,
        "/api/instellings": app.instellings_get,
        "/api/foon": app.foon_get,
        "/api/ntfy": app.ntfy_get,
    }
    post_routes = {
        "/api/vondste/status": app.vonds_status,
        "/api/vondste/alles-gelees": app.alles_gelees,
        "/api/soeklys": app.soeklys_post,
        "/api/bronne": app.bronne_post,
        "/api/bronne/nuut": app.bron_nuut,
        "/api/bronne/toets": app.bron_toets,
        "/api/ontdek": app.ontdek_post,
        "/api/instellings": app.instellings_post,
        "/api/skandeer": app.skandeer,
        "/api/telegram/chat-id": app.telegram_chat_id,
        "/api/telegram/toets": app.telegram_toets,
        "/api/epos/toets": app.epos_toets,
        "/api/foon": app.foon_post,
        "/api/foon/nuwe-sleutel": app.foon_nuut,
        "/api/ntfy": app.ntfy_post,
        "/api/ntfy/toets": app.ntfy_toets,
    }
    allowed_hosts = {f"localhost:{app.port}", f"127.0.0.1:{app.port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "ErfenisRadar"

        def log_message(self, *_args):  # stil
            return

        def _send(self, code: int, payload, ctype="application/json; charset=utf-8", cache="no-store"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _is_local(self) -> bool:
            # Jou eie rekenaar. Die Host-toets beskerm teen "DNS rebinding"-aanvalle.
            ip = self.client_address[0]
            return (ip.startswith("127.") or ip in ("::1", "::ffff:127.0.0.1")) and \
                (self.headers.get("Host") or "") in allowed_hosts

        def _cookie(self) -> str | None:
            jar = cookies.SimpleCookie()
            try:
                jar.load(self.headers.get("Cookie") or "")
            except cookies.CookieError:
                return None
            return jar[foon.COOKIE].value if foon.COOKIE in jar else None

        def _authorized(self) -> bool:
            return self._is_local() or foon.valid_session(self._cookie())

        def _redirect(self, location: str, cookie_value: str | None = None):
            self.send_response(302)
            self.send_header("Location", location)
            if cookie_value:
                self.send_header("Set-Cookie", f"{foon.COOKIE}={cookie_value}; Max-Age=31536000; Path=/; "
                                               "HttpOnly; SameSite=Lax")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _login_page(self, fout: str = ""):
            msg = f'<p class="err">{html.escape(fout)}</p>' if fout else ""
            return self._send(200, LOGIN_HTML.replace("{fout}", msg).encode("utf-8"), "text/html; charset=utf-8")

        def _manifest(self):
            start = "/"
            if self._authorized() and not self._is_local():
                # Die tuisskerm-app op 'n iPhone het sy eie "koekies"; met hierdie begin-adres
                # koppel dit outomaties die eerste keer dat jy dit oopmaak.
                key = (config.load("instellings").get("foon") or {}).get("sleutel", "")
                start = f"/koppel?sleutel={key}"
            manifest = {
                "name": "Erfenis-Radar", "short_name": "Radar", "start_url": start, "scope": "/",
                "display": "standalone", "background_color": "#1f140c", "theme_color": "#2a190d",
                "icons": [{"src": "/ikoon-192.png", "sizes": "192x192", "type": "image/png"},
                          {"src": "/ikoon-512.png", "sizes": "512x512", "type": "image/png"}],
            }
            return self._send(200, json.dumps(manifest).encode("utf-8"), "application/manifest+json")

        def do_GET(self):  # noqa: N802
            parts = urlsplit(self.path)
            if parts.path in PUBLIC_FILES:
                return self._send(200, (STATIC / parts.path.lstrip("/")).read_bytes(), PUBLIC_FILES[parts.path],
                                  cache="public, max-age=604800")
            if parts.path == "/manifest.webmanifest":
                return self._manifest()
            if parts.path == "/koppel":
                key = parse_qs(parts.query).get("sleutel", [""])[0]
                if key and foon.valid_key(key):
                    return self._redirect("/", cookie_value=key)
                if self._authorized():
                    return self._redirect("/")
                return self._login_page("Hierdie skakel is nie meer geldig nie." if key else "")
            if not self._authorized():
                if parts.path.startswith("/api/"):
                    return self._send(401, {"fout": "Koppel eers hierdie toestel (PIN)."})
                return self._redirect("/koppel")
            if parts.path in ("/", "/index.html"):
                return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            handler = get_routes.get(parts.path)
            if not handler:
                return self._send(404, {"fout": "Nie gevind nie"})
            q = {k: v[0] for k, v in parse_qs(parts.query).items()}
            try:
                return self._send(200, handler(q))
            except Exception as exc:  # noqa: BLE001
                return self._send(500, {"fout": str(exc)})

        def do_POST(self):  # noqa: N802
            if urlsplit(self.path).path == "/koppel":
                return self._login_post()
            if not self._authorized() or self.headers.get("X-Radar") != "1":
                return self._send(403, {"fout": "Verbode"})
            handler = post_routes.get(urlsplit(self.path).path)
            if not handler:
                return self._send(404, {"fout": "Nie gevind nie"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._send(413, {"fout": "Te groot"})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
                return self._send(200, handler(body))
            except ValueError as exc:
                return self._send(400, {"fout": str(exc)})
            except Exception as exc:  # noqa: BLE001
                return self._send(500, {"fout": str(exc)})

        def _login_post(self):
            length = min(int(self.headers.get("Content-Length") or 0), 4096)
            form = parse_qs(self.rfile.read(length).decode("utf-8", errors="ignore"))
            pin = (form.get("pin") or [""])[0]
            client = self.client_address[0]
            if app.pin_guard.locked(client):
                return self._login_page("Te veel verkeerde pogings. Probeer oor 15 minute weer.")
            settings = config.load("instellings")
            if not (settings.get("foon") or {}).get("aktief"):
                return self._login_page("Foon-toegang is afgeskakel op die rekenaar.")
            if app.pin_guard.check(client, pin):
                return self._redirect("/", cookie_value=settings["foon"]["sleutel"])
            return self._login_page("Verkeerde PIN — probeer weer.")

    return Handler


class ServerManager:
    """Hou die webbediener aan die gang; skakel tussen "net hierdie rekenaar" en "ook my foon"."""

    def __init__(self, db: Database, scanner: Scanner, port: int):
        self.port = port
        self.app = App(db, scanner, port)
        self.app.manager = self
        self.httpd: ThreadingHTTPServer | None = None
        self.host: str | None = None
        self._lock = threading.Lock()

    def start(self, lan: bool) -> str:
        host = "0.0.0.0" if lan else "127.0.0.1"
        with self._lock:
            if self.httpd is not None and self.host == host:
                return host
            if self.httpd is not None:
                self.httpd.shutdown()
                self.httpd.server_close()
                self.httpd = None
            try:
                httpd = ThreadingHTTPServer((host, self.port), make_handler(self.app))
            except OSError as exc:
                self.app.db.log(f"Kon nie foon-toegang begin nie ({exc}); net hierdie rekenaar het toegang.", "fout")
                host = "127.0.0.1"
                httpd = ThreadingHTTPServer((host, self.port), make_handler(self.app))
            httpd.daemon_threads = True
            threading.Thread(target=httpd.serve_forever, name="radar-web", daemon=True).start()
            self.httpd, self.host = httpd, host
            return host

    def apply_later(self, lan: bool) -> None:
        # 'n Oomblik wag sodat die huidige antwoord eers by die blaaier uitkom.
        threading.Timer(0.6, self.start, args=(lan,)).start()

    def stop(self) -> None:
        with self._lock:
            if self.httpd is not None:
                self.httpd.shutdown()
                self.httpd.server_close()
                self.httpd = None


def serve(db: Database, scanner: Scanner, port: int = 8765) -> ThreadingHTTPServer:
    app = App(db, scanner, port)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    httpd.daemon_threads = True
    return httpd
