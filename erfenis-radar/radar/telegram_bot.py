"""Beheer die radar van jou iPhone af, waar jy ook al is, via jou eie Telegram-bot.

Opdragte: /status /nuut /warm /gemerk /soek /skandeer /voeg /woord /stil /app /hulp.
Stuur sommer 'n webadres (bv. met "Deel" in Safari) en die radar hou daardie werf dop.
Die bot antwoord net vir JOU chat (die chat-ID in Instellings); ander mense word geïgnoreer.
"""

from __future__ import annotations

import hashlib
import html
import json
import logging
import re
import threading

import requests

from . import alerts, config, foon
from .alerts import Alerter, item_buttons
from .bronne import domain_of
from .matcher import compile_term

log = logging.getLogger("radar.telegram")

URL_RE = re.compile(r"https?://[^\s<>\"]+", re.IGNORECASE)
EIE_ONDERWERP = "eie-sleutelwoorde"

OPDRAGTE = [
    ("status", "Hoe gaan dit met die radar?"),
    ("nuut", "Nuutste vondste"),
    ("warm", "Net die warm vondste 🔥"),
    ("gemerk", "Vondste wat jy gemerk het ⭐"),
    ("soek", "Soek in vondste, bv. /soek kruger brief"),
    ("skandeer", "Skandeer nou al die bronne"),
    ("voeg", "Hou 'n nuwe werf dop: /voeg https://..."),
    ("woord", "Nuwe sleutelwoord: /woord voortrekker kis"),
    ("stil", "Stil ure (nag) aan/af"),
    ("app", "Skakel om die app op jou iPhone te koppel"),
    ("hulp", "Wat kan ek alles doen?"),
]

HULP = (
    "🪰 <b>Erfenis-Radar op jou foon</b>\n\n"
    "/status — hoe gaan dit, hoeveel vondste\n"
    "/nuut — nuutste vondste\n"
    "/warm — net die warm vondste 🔥\n"
    "/gemerk — jou ⭐ gemerkte vondste\n"
    "/soek <i>woord</i> — soek in die vondste\n"
    "/skandeer — skandeer nou dadelik\n"
    "/voeg <i>webadres</i> — hou 'n nuwe veiling/winkel dop\n"
    "/woord <i>sleutelwoord</i> — laat die radar ook daarna soek\n"
    "/stil — stil ure in die nag aan/af\n"
    "/app — skakel om die volle paneel op jou iPhone oop te maak\n\n"
    "💡 <b>Kortpad:</b> sien jy 'n interessante werf in Safari? Tik <b>Deel</b> → <b>Telegram</b> → "
    "kies jou bot. Die radar hou dit dan dop.\n"
    "💡 Tik <b>⭐ Merk</b> of <b>✕ Verberg</b> onder enige vonds."
)


def _e(text) -> str:
    return html.escape(str(text or ""), quote=False)


class TelegramBot:
    def __init__(self, app):
        """app: die kontrolepaneel se App (web.server), sodat die bot dieselfde logika gebruik."""
        self.app = app
        self.db = app.db
        self.scanner = app.scanner
        self.stop_event = threading.Event()

    # ---------- Telegram-verbinding ----------
    @staticmethod
    def _settings() -> dict:
        return config.load("instellings")

    def _token(self) -> str:
        return ((self._settings().get("telegram") or {}).get("token") or "").strip()

    def _chat(self) -> str:
        return str((self._settings().get("telegram") or {}).get("chat_id") or "").strip()

    def _call(self, method: str, http_timeout: float = 20, **payload) -> dict:
        url = f"{alerts.TELEGRAM_API}/bot{self._token()}/{method}"
        resp = requests.post(url, json=payload, timeout=http_timeout)
        try:
            data = resp.json()
        except ValueError:
            data = {"ok": False, "description": f"HTTP {resp.status_code}", "error_code": resp.status_code}
        if not data.get("ok"):
            err = RuntimeError(data.get("description") or "Telegram-fout")
            err.code = data.get("error_code")  # type: ignore[attr-defined]
            raise err
        return data

    def say(self, chat_id, text: str, **extra) -> None:
        self._call("sendMessage", chat_id=chat_id, text=text[:4000], parse_mode="HTML",
                   disable_web_page_preview=True, **extra)

    # ---------- lus ----------
    def run_forever(self) -> None:
        wait = 5
        while not self.stop_event.is_set():
            if not self._token():
                self.stop_event.wait(20)
                continue
            try:
                self._register_commands()
                self.poll_once(timeout=25)
                wait = 5
            except Exception as exc:  # noqa: BLE001 - netwerk weg, ongeldige token, ens.
                code = getattr(exc, "code", None)
                log.info("Telegram-bot: %s", exc)
                if code == 401:
                    wait = 120  # verkeerde token: wag dat iemand dit regmaak
                elif code == 409:
                    wait = 5    # iemand anders het pas getUpdates geroep (bv. die opstel-stappe)
                else:
                    wait = min(wait * 2, 120)
                self.stop_event.wait(wait)

    def _register_commands(self) -> None:
        token = self._token()
        marker = hashlib.sha1(token.encode()).hexdigest()[:12]
        if self.db.get_meta("telegram_opdragte") == marker:
            return
        self._call("setMyCommands", commands=[{"command": c, "description": d} for c, d in OPDRAGTE])
        self.db.set_meta("telegram_opdragte", marker)

    def poll_once(self, timeout: int = 25) -> int:
        offset = int(self.db.get_meta("telegram_offset") or 0)
        payload = {"timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        if offset:
            payload["offset"] = offset + 1
        data = self._call("getUpdates", http_timeout=timeout + 15, **payload)
        handled = 0
        for upd in data.get("result", []):
            self.db.set_meta("telegram_offset", upd.get("update_id", offset))
            try:
                self.handle(upd)
            except Exception as exc:  # noqa: BLE001 - een slegte boodskap mag nie die bot stop nie
                log.warning("Telegram-opdrag het misluk: %s", exc)
            handled += 1
        return handled

    # ---------- hantering ----------
    def handle(self, upd: dict) -> None:
        if upd.get("callback_query"):
            return self._callback(upd["callback_query"])
        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        if not chat.get("id"):
            return
        chat_id = str(chat["id"])
        # Onthou wie laaste geskryf het: die opstel-stappe op die rekenaar gebruik dit.
        naam = chat.get("first_name") or chat.get("title") or chat.get("username") or ""
        self.db.set_meta("telegram_laaste_chat", json.dumps({"id": chat_id, "naam": naam, "token":
                                                             hashlib.sha1(self._token().encode()).hexdigest()[:12]}))
        mine = self._chat()
        if not mine:
            self.say(chat_id, "👋 Hallo! Gaan nou terug na die rekenaar en druk <b>🔗 Koppel my foon</b> "
                              "in Erfenis-Radar se Instellings.")
            return
        if chat_id != mine:
            return  # nie die eienaar nie: ignoreer stil
        text = (msg.get("text") or msg.get("caption") or "").strip()
        if not text:
            return
        if text.startswith("/"):
            cmd, _, arg = text[1:].partition(" ")
            cmd = cmd.split("@")[0].lower()
            handler = getattr(self, f"cmd_{cmd}", None)
            if handler is None:
                return self.say(chat_id, "Ken nie daardie opdrag nie. Tik /hulp.")
            return handler(chat_id, arg.strip())
        url = URL_RE.search(text)
        if url:
            return self.cmd_voeg(chat_id, url.group(0))
        return self.cmd_soek(chat_id, text)

    def _callback(self, cq: dict) -> None:
        msg = cq.get("message") or {}
        chat_id = str((msg.get("chat") or {}).get("id") or "")
        if not chat_id or chat_id != self._chat():
            return
        action, _, key = (cq.get("data") or "").partition(":")
        status, note = {
            "m": ("gemerk", "⭐ Gemerk"),
            "u": ("gesien", "Ontmerk"),
            "v": ("verberg", "✕ Verberg"),
            "h": ("gesien", "↩️ Herstel"),
        }.get(action, (None, None))
        if not status or not re.fullmatch(r"[0-9a-f]{40}", key):
            return
        self.db.set_status(key, status)
        try:
            self._call("answerCallbackQuery", callback_query_id=cq.get("id"), text=note)
            self._call("editMessageReplyMarkup", chat_id=chat_id, message_id=msg.get("message_id"),
                       reply_markup=item_buttons(key, status))
        except Exception as exc:  # noqa: BLE001 - die status is reeds gestoor
            log.info("Telegram-knoppie: %s", exc)

    # ---------- opdragte ----------
    def cmd_start(self, chat_id, _arg):
        self.say(chat_id, HULP)

    cmd_hulp = cmd_start
    cmd_help = cmd_start

    def cmd_status(self, chat_id, _arg):
        st = self.app.status({})
        t = st["tellings"]
        lines = [
            "📡 <b>Erfenis-Radar</b>",
            f"Vondste: <b>{t.get('vondste', 0)}</b> · 🔥 warm: <b>{t.get('warm', 0)}</b> · "
            f"nuut: <b>{t.get('nuut', 0)}</b> · ⭐ {t.get('gemerk', 0)}",
            f"Laaste 24 uur: {t.get('vandag', 0)} nuwe vondste",
            f"Bronne: {st['aantal_bronne']}",
        ]
        if st["besig"]:
            lines.append(f"⏳ Skandeer nou… {_e(st.get('vordering'))}")
        elif st.get("volgende_oor_min") is not None:
            lines.append(f"Volgende skandering oor {st['volgende_oor_min']} min")
        if st["bronne_met_probleme"]:
            names = ", ".join(_e(n) for n in st["bronne_met_probleme"][:6])
            lines.append(f"⚠️ Probleme met: {names}")
        if (self._settings().get("stil_ure") or {}).get("aktief"):
            lines.append("🌙 Stil ure is aan")
        self.say(chat_id, "\n".join(lines))

    def _send_finds(self, chat_id, filter_: str, query: str = "", limit: int = 5, empty: str = "") -> None:
        minimum, _, warm = self.scanner.thresholds()
        finds = self.db.finds(minimum, filter_=filter_, query=query, limit=limit, warm=warm)
        if not finds:
            return self.say(chat_id, empty or "Niks gevind nie.")
        alerter = Alerter(self._settings())
        for item in finds:
            try:
                alerter.telegram_item(item, warm)
            except Exception as exc:  # noqa: BLE001
                log.info("Kon vonds nie stuur nie: %s", exc)
        total = self.db.counts(minimum, warm)
        if filter_ == "alles" and not query:
            self.say(chat_id, f"Dis die {len(finds)} nuutste van {total.get('vondste', 0)}. Sien almal op die paneel.")

    def cmd_nuut(self, chat_id, _arg):
        self._send_finds(chat_id, "nuut", empty="Geen ongelese vondste nie. Die radar soek steeds. 🪰")

    def cmd_warm(self, chat_id, _arg):
        self._send_finds(chat_id, "warm", empty="Nog geen warm vondste nie. 🔥 kom so gou iets verskyn.")

    def cmd_gemerk(self, chat_id, _arg):
        self._send_finds(chat_id, "gemerk", limit=10, empty="Jy het nog niks gemerk nie. Tik ⭐ Merk onder 'n vonds.")

    def cmd_soek(self, chat_id, arg):
        if not arg:
            return self.say(chat_id, "Wat moet ek soek? Bv. <code>/soek kruger brief</code>")
        self._send_finds(chat_id, "alles", query=arg, empty=f"Niks onder die vondste vir “{_e(arg)}” nie.")

    def cmd_skandeer(self, chat_id, _arg):
        if self.scanner.busy:
            return self.say(chat_id, f"⏳ Ek skandeer reeds… {_e(self.scanner.progress)}")

        def run():
            results = self.scanner.scan(force=True)
            new = sum(r.get("vondste", 0) for r in results)
            errors = sum(1 for r in results if r.get("fout"))
            msg = f"✅ Klaar: {len(results)} bronne besoek, <b>{new}</b> nuwe vondste."
            if errors:
                msg += f" ({errors} bronne kon nie oopmaak nie)"
            try:
                self.say(chat_id, msg)
            except Exception:  # noqa: BLE001
                pass

        threading.Thread(target=run, daemon=True).start()
        self.say(chat_id, "🔄 Skandeer nou al die bronne… ek laat weet as ek klaar is.")

    def cmd_voeg(self, chat_id, arg):
        url = URL_RE.search(arg or "")
        if not url:
            return self.say(chat_id, "Stuur die webadres saam, bv. <code>/voeg https://www.voorbeeld.co.za</code>")
        url = url.group(0).rstrip(").,")
        domein = domain_of(url)
        for b in config.load("bronne").get("bronne", []):
            if domain_of(b.get("url", "")) == domein and "{q}" not in b.get("url", ""):
                return self.say(chat_id, f"👍 <b>{_e(b.get('naam'))}</b> word reeds dopgehou.")
        self.say(chat_id, f"🔍 Kyk na {_e(domein)}…")
        try:
            res = self.app.bron_nuut({"url": url})
        except ValueError as exc:
            return self.say(chat_id, f"❌ {_e(exc)}")
        bron = res["bron"]
        self.say(chat_id, f"✅ <b>{_e(bron['naam'])}</b> bygevoeg (tipe: {_e(bron['tipe'])}). "
                          "Ek skandeer dit nou en laat weet as daar iets interessants is.")

    def cmd_woord(self, chat_id, arg):
        word = (arg or "").strip().strip('"“”').lower()
        if len(word) < 3:
            return self.say(chat_id, "Gee 'n sleutelwoord, bv. <code>/woord voortrekker kis</code>")
        try:
            ok = compile_term(word, True) is not None
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            return self.say(chat_id, "Daardie woord werk nie. Gebruik net letters, syfers en spasies.")
        data = config.load("soeklys")
        topics = data.setdefault("onderwerpe", [])
        topic = next((t for t in topics if t.get("id") == EIE_ONDERWERP), None)
        if topic is None:
            topic = {"id": EIE_ONDERWERP, "naam": "Eie sleutelwoorde", "ikoon": "📝", "aktief": True,
                     "punte": 5, "nota": "Woorde wat jy self (bv. via Telegram) bygevoeg het.",
                     "sleutelwoorde": [], "uitsluit": [], "soekterme": []}
            topics.append(topic)
        existing = {s.split("=")[0].strip() for s in topic.get("sleutelwoorde", [])}
        if word in existing:
            return self.say(chat_id, f"👍 “{_e(word)}” is reeds op jou soeklys.")
        topic.setdefault("sleutelwoorde", []).append(f"{word} = 6")
        topic.setdefault("soekterme", []).append(word)
        res = self.app.soeklys_post(data)
        self.say(chat_id, f"✅ “{_e(word)}” is bygevoeg. Die radar soek nou ook daarna "
                          f"({res.get('herbereken', 0)} ou items herbereken).")

    def cmd_stil(self, chat_id, _arg):
        settings = self._settings()
        stil = settings.setdefault("stil_ure", {"van": "22:00", "tot": "06:00"})
        stil["aktief"] = not stil.get("aktief")
        config.save("instellings", settings)
        self.scanner.reload()
        if stil["aktief"]:
            self.say(chat_id, f"🌙 Stil ure aan: {_e(stil.get('van'))}–{_e(stil.get('tot'))} kry jy net 🔥 warm vondste. "
                              "Die res wag tot die oggend.")
        else:
            self.say(chat_id, "🔔 Stil ure af: jy kry elke vonds dadelik.")

    def cmd_app(self, chat_id, _arg):
        info = foon.ensure_secrets()
        if not info.get("aktief"):
            return self.say(chat_id, "📱 Foon-toegang is nog af. Skakel dit aan op die rekenaar: "
                                     "Instellings → <b>Gebruik op jou iPhone</b>.")
        url = foon.link_url(self.app.port)
        self.say(chat_id, "📱 Tik hierdie skakel op jou iPhone terwyl jy op <b>dieselfde Wi-Fi</b> as die "
                          f"rekenaar is:\n{_e(url)}\n\nDan in Safari: <b>Deel</b> → <b>Voeg by tuisskerm</b>.\n"
                          f"PIN (as dit vra): <code>{_e(info.get('pin'))}</code>")


def start_bot(app) -> TelegramBot:
    bot = TelegramBot(app)
    threading.Thread(target=bot.run_forever, name="radar-telegram", daemon=True).start()
    return bot
