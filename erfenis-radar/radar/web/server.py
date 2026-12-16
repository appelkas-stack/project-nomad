"""Plaaslike kontrolepaneel: 'n klein webbediener op http://localhost:8765 (net op jou rekenaar)."""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .. import __version__, config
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


class App:
    def __init__(self, db: Database, scanner: Scanner, port: int):
        self.db = db
        self.scanner = scanner
        self.port = port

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
            "aantal_bronne": len(bronne),
            "bronne_met_probleme": probleme,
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
        current.update({k: v for k, v in body.items() if not k.startswith("_")})
        config.save("instellings", current)
        self.scanner.reload()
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
            raise ValueError(f"Telegram: {exc}") from exc
        if not found:
            raise ValueError("Geen boodskap gevind nie. Stuur eers 'hallo' vir jou bot in Telegram en probeer weer.")
        chat_id, naam = found
        settings = config.load("instellings")
        settings.setdefault("telegram", {}).update({"token": token, "chat_id": chat_id, "aktief": True})
        config.save("instellings", settings)
        self.scanner.reload()
        return {"ok": True, "chat_id": chat_id, "naam": naam}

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
        alerter.email("Erfenis-Radar toets", "<p>✅ E-pos werk! Hier kom jou vondste.</p>")
        return {"ok": True}


def make_handler(app: App):
    get_routes = {
        "/api/status": app.status,
        "/api/vondste": app.vondste,
        "/api/soeklys": app.soeklys_get,
        "/api/bronne": app.bronne_get,
        "/api/instellings": app.instellings_get,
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
    }
    allowed_hosts = {f"localhost:{app.port}", f"127.0.0.1:{app.port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "ErfenisRadar"

        def log_message(self, *_args):  # stil
            return

        def _send(self, code: int, payload, ctype="application/json; charset=utf-8"):
            body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self) -> bool:
            # Beskerm teen "DNS rebinding": net die paneel op jou eie rekenaar mag dit gebruik.
            return (self.headers.get("Host") or "") in allowed_hosts

        def do_GET(self):  # noqa: N802
            if not self._host_ok():
                return self._send(403, {"fout": "Verbode"})
            parts = urlsplit(self.path)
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
            if not self._host_ok() or self.headers.get("X-Radar") != "1":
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

    return Handler


def serve(db: Database, scanner: Scanner, port: int = 8765) -> ThreadingHTTPServer:
    app = App(db, scanner, port)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    httpd.daemon_threads = True
    return httpd
