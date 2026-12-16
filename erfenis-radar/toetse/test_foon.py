"""Toetse vir iPhone-toegang (PIN/QR-koppeling) en die Telegram-bot."""

import json
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

from toetse.test_radar import TMP, _reset_data  # deel dieselfde toets-datagids  # noqa: F401

from radar import config, foon  # noqa: E402
from radar.db import Database  # noqa: E402
from radar.fetch import Fetcher  # noqa: E402
from toetse.fixtures import FakeWeb  # noqa: E402


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def _start_panel(db, scanner):
    from radar.web.server import App, make_handler, serve
    httpd = serve(db, scanner, port=0)
    port = httpd.server_address[1]
    app = App(db, scanner, port)
    httpd.RequestHandlerClass = make_handler(app)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, app, port


class PhoneAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _reset_data()
        cls.web = FakeWeb()
        import radar.alerts as alerts
        alerts.TELEGRAM_API = cls.web.base
        config.save("bronne", {"bronne": [], "verwyder": [d["id"] for d in config.defaults("bronne")["bronne"]]})
        from radar.scanner import Scanner
        cls.db = Database(f"{TMP}/foon.db")
        cls.scanner = Scanner(cls.db, fetcher=Fetcher(delay=0))
        cls.httpd, cls.app, cls.port = _start_panel(cls.db, cls.scanner)
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.phone_host = f"192.168.1.50:{cls.port}"  # so lyk 'n versoek van die iPhone af

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.db.close()
        cls.web.close()

    def setUp(self):
        self.local("/api/foon", {"aktief": True})
        self.app.pin_guard = foon.PinGuard()

    def req(self, path, body=None, headers=None, form=None):
        hdrs = dict(headers or {})
        data = None
        if body is not None:
            hdrs.update({"Content-Type": "application/json", "X-Radar": "1"})
            data = json.dumps(body).encode()
        if form is not None:
            hdrs["Content-Type"] = "application/x-www-form-urlencoded"
            data = urllib.parse.urlencode(form).encode()
        r = urllib.request.Request(self.base + path, data=data, headers=hdrs, method="POST" if data else "GET")
        try:
            resp = OPENER.open(r, timeout=20)
        except urllib.error.HTTPError as err:
            resp = err
        return resp.status if hasattr(resp, "status") else resp.code, dict(resp.headers), resp.read()

    def local(self, path, body=None):
        code, _, raw = self.req(path, body)
        self.assertEqual(code, 200, raw)
        return json.loads(raw)

    def phone(self, path, body=None, cookie=None, form=None):
        headers = {"Host": self.phone_host}
        if cookie:
            headers["Cookie"] = f"{foon.COOKIE}={cookie}"
        return self.req(path, body, headers, form)

    def test_phone_must_pair_first(self):
        code, _, _ = self.phone("/api/status")
        self.assertEqual(code, 401)
        code, headers, _ = self.phone("/")
        self.assertEqual(code, 302)
        self.assertEqual(headers["Location"], "/koppel")
        code, _, _ = self.phone("/api/status", cookie="verkeerd")
        self.assertEqual(code, 401)
        code, _, _ = self.phone("/api/skandeer", {})
        self.assertEqual(code, 403)

    def test_qr_link_pairs_phone(self):
        info = self.local("/api/foon")
        self.assertIn("/koppel?sleutel=", info["url"])
        self.assertTrue(info["pin"].isdigit() and len(info["pin"]) == 6)
        self.assertIn("<svg", info["qr"])
        key = info["url"].split("sleutel=")[1]
        code, headers, _ = self.phone(f"/koppel?sleutel={key}")
        self.assertEqual(code, 302)
        self.assertIn(f"{foon.COOKIE}={key}", headers["Set-Cookie"])
        self.assertIn("HttpOnly", headers["Set-Cookie"])
        code, _, raw = self.phone("/api/status", cookie=key)
        self.assertEqual(code, 200)
        self.assertIn(b"tellings", raw)
        code, _, raw = self.phone("/", cookie=key)
        self.assertEqual(code, 200)
        self.assertIn(b"apple-touch-icon", raw)
        code, _, _ = self.phone("/api/vondste/alles-gelees", {}, cookie=key)
        self.assertEqual(code, 200)
        code, _, raw = self.phone("/koppel?sleutel=ou-sleutel")
        self.assertEqual(code, 200)
        self.assertIn("nie meer geldig".encode(), raw)

    def test_pin_login_and_lockout(self):
        pin = self.local("/api/foon")["pin"]
        code, _, raw = self.phone("/koppel")
        self.assertEqual(code, 200)
        self.assertIn(b'name="pin"', raw)
        code, _, raw = self.phone("/koppel", form={"pin": "000000" if pin != "000000" else "111111"})
        self.assertEqual(code, 200)
        self.assertIn(b"Verkeerde PIN", raw)
        code, headers, _ = self.phone("/koppel", form={"pin": pin})
        self.assertEqual(code, 302)
        self.assertIn(foon.COOKIE, headers["Set-Cookie"])
        for _ in range(foon.MAX_FAILS):
            self.phone("/koppel", form={"pin": "999999" if pin != "999999" else "888888"})
        code, _, raw = self.phone("/koppel", form={"pin": pin})
        self.assertEqual(code, 200)
        self.assertIn(b"Te veel", raw)

    def test_switching_off_and_new_key_lock_phone_out(self):
        key = self.local("/api/foon")["url"].split("sleutel=")[1]
        self.assertEqual(self.phone("/api/status", cookie=key)[0], 200)
        self.local("/api/foon", {"aktief": False})
        self.assertEqual(self.phone("/api/status", cookie=key)[0], 401)
        self.local("/api/foon", {"aktief": True})
        self.assertEqual(self.phone("/api/status", cookie=key)[0], 200)
        new = self.local("/api/foon/nuwe-sleutel", {})
        self.assertNotIn(key, new["url"])
        self.assertEqual(self.phone("/api/status", cookie=key)[0], 401)

    def test_settings_save_cannot_overwrite_phone_secrets(self):
        before = self.local("/api/foon")
        settings = self.local("/api/instellings")
        settings["foon"] = {"aktief": True, "pin": "123456", "sleutel": "gekaap"}
        self.local("/api/instellings", settings)
        after = self.local("/api/foon")
        self.assertEqual(before["pin"], after["pin"])
        self.assertEqual(before["url"], after["url"])

    def test_manifest_and_icons_are_public(self):
        code, headers, raw = self.phone("/ikoon-180.png")
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "image/png")
        self.assertTrue(raw.startswith(b"\x89PNG"))
        code, _, raw = self.phone("/manifest.webmanifest")
        self.assertEqual(json.loads(raw)["start_url"], "/")
        key = self.local("/api/foon")["url"].split("sleutel=")[1]
        code, _, raw = self.phone("/manifest.webmanifest", cookie=key)
        m = json.loads(raw)
        self.assertEqual(m["display"], "standalone")
        self.assertEqual(m["start_url"], f"/koppel?sleutel={key}")

    def test_fonts_are_public_but_nothing_else(self):
        code, headers, raw = self.phone("/fonte/fonte.css")
        self.assertEqual(code, 200)
        self.assertIn("text/css", headers["Content-Type"])
        self.assertIn(b"@font-face", raw)
        code, headers, raw = self.phone("/fonte/Cinzel.woff2")
        self.assertEqual(code, 200)
        self.assertEqual(headers["Content-Type"], "font/woff2")
        self.assertTrue(raw.startswith(b"wOF2"))
        self.assertIn("max-age", headers["Cache-Control"])
        code, _, _ = self.phone("/fonte/../server.py")
        self.assertNotEqual(code, 200)
        code, _, _ = self.phone("/fonte/LISENSIES.txt")
        self.assertNotEqual(code, 200)
        code, _, raw = self.phone("/koppel")
        self.assertIn(b"/fonte/fonte.css", raw)

    def test_settings_save_cannot_overwrite_push_topic(self):
        before = self.local("/api/ntfy")
        settings = self.local("/api/instellings")
        settings["ntfy"] = {"aktief": True, "onderwerp": "iemand-anders", "bediener": "https://kwaad.example"}
        self.local("/api/instellings", settings)
        after = self.local("/api/ntfy")
        self.assertEqual(before, after)


class ServerManagerTests(unittest.TestCase):
    def test_switches_between_local_and_lan(self):
        _reset_data()
        from radar.scanner import Scanner
        from radar.web.server import ServerManager
        db = Database(f"{TMP}/bestuur.db")
        mgr = ServerManager(db, Scanner(db, fetcher=Fetcher(delay=0)), 0)
        try:
            self.assertEqual(mgr.start(lan=False), "127.0.0.1")
            self.assertEqual(mgr.httpd.server_address[0], "127.0.0.1")
            mgr.port = 0
            self.assertEqual(mgr.start(lan=True), "0.0.0.0")
            self.assertEqual(mgr.httpd.server_address[0], "0.0.0.0")
        finally:
            mgr.stop()
            db.close()


class TelegramBotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _reset_data()
        cls.web = FakeWeb()
        import radar.alerts as alerts
        alerts.TELEGRAM_API = cls.web.base
        config.save("bronne", {"bronne": [], "verwyder": [d["id"] for d in config.defaults("bronne")["bronne"]]})
        settings = config.load("instellings")
        settings["telegram"] = {"aktief": True, "token": "123:abc", "chat_id": "424242"}
        config.save("instellings", settings)
        from radar.scanner import Scanner
        from radar.telegram_bot import TelegramBot
        from radar.web.server import App
        cls.db = Database(f"{TMP}/bot.db")
        cls.scanner = Scanner(cls.db, fetcher=Fetcher(delay=0))
        cls.app = App(cls.db, cls.scanner, 8765)
        cls.bot = TelegramBot(cls.app)
        res = cls.scanner.matcher.score("Paul Kruger signed letter 1898, ZAR Staatspresident, original")
        cls.key, _ = cls.db.upsert_item({"url": f"{cls.web.base}/lot/1", "titel": "Paul Kruger signed letter 1898",
                                         "prys": "R 45 000"}, {"id": "toets", "naam": "Toets-veiling"}, res, False)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        cls.web.close()

    def setUp(self):
        self.web.telegram_calls.clear()

    @staticmethod
    def msg(text, chat=424242):
        return {"update_id": 1, "message": {"chat": {"id": chat, "first_name": "Oom Koos"}, "text": text}}

    def sent(self, method="sendMessage"):
        return [b for m, b in self.web.telegram_calls if m == method]

    def test_status_and_help(self):
        self.bot.handle(self.msg("/status"))
        self.assertIn("Vondste", self.sent()[-1]["text"])
        self.bot.handle(self.msg("/hulp"))
        self.assertIn("/warm", self.sent()[-1]["text"])

    def test_warm_sends_find_with_buttons(self):
        self.bot.handle(self.msg("/warm"))
        texts = self.sent()
        self.assertTrue(texts, self.web.telegram_calls)
        self.assertIn("Kruger", texts[0]["text"])
        buttons = texts[0]["reply_markup"]["inline_keyboard"][0]
        self.assertEqual(buttons[0]["callback_data"], f"m:{self.key}")

    def test_star_button_marks_find(self):
        cb = {"update_id": 2, "callback_query": {"id": "cb1", "data": f"m:{self.key}",
              "message": {"message_id": 77, "chat": {"id": 424242}}}}
        self.bot.handle(cb)
        row = self.db.finds(0, filter_="gemerk")
        self.assertTrue(any(r["sleutel"] == self.key for r in row))
        edit = self.sent("editMessageReplyMarkup")[-1]
        self.assertEqual(edit["reply_markup"]["inline_keyboard"][0][0]["callback_data"], f"u:{self.key}")
        self.assertTrue(self.sent("answerCallbackQuery"))
        self.bot.handle({**cb, "callback_query": {**cb["callback_query"], "data": f"u:{self.key}"}})
        self.assertFalse(self.db.finds(0, filter_="gemerk"))

    def test_strangers_are_ignored(self):
        self.bot.handle(self.msg("/status", chat=999))
        cb = {"update_id": 3, "callback_query": {"id": "x", "data": f"v:{self.key}",
              "message": {"message_id": 1, "chat": {"id": 999}}}}
        self.bot.handle(cb)
        self.assertEqual(self.web.telegram_calls, [])
        self.assertTrue(self.db.finds(0, filter_="alles"))

    def test_shared_url_becomes_source(self):
        self.bot.handle(self.msg(f"Kyk hier {self.web.base}/woo-tuis"))
        bronne = config.load("bronne")["bronne"]
        self.assertTrue(any(b["url"].startswith(self.web.base) for b in bronne))
        self.assertIn("bygevoeg", self.sent()[-1]["text"])
        self.bot.handle(self.msg(f"/voeg {self.web.base}/woo-tuis"))
        self.assertIn("reeds", self.sent()[-1]["text"])
        from radar.scanner import wait_for_idle
        time.sleep(0.2)
        wait_for_idle(self.scanner, 60)

    def test_new_keyword_and_search(self):
        self.bot.handle(self.msg("/woord jameson raid medalje"))
        topic = next(t for t in config.load("soeklys")["onderwerpe"] if t["id"] == "eie-sleutelwoorde")
        self.assertIn("jameson raid medalje = 6", topic["sleutelwoorde"])
        self.bot.handle(self.msg("/woord jameson raid medalje"))
        self.assertIn("reeds", self.sent()[-1]["text"])
        self.bot.handle(self.msg("kruger"))  # gewone teks = soek
        self.assertTrue(any("Kruger" in b.get("text", "") for b in self.sent()))

    def test_quiet_hours_toggle(self):
        before = bool(config.load("instellings")["stil_ure"].get("aktief"))
        self.bot.handle(self.msg("/stil"))
        self.assertEqual(config.load("instellings")["stil_ure"]["aktief"], not before)
        self.bot.handle(self.msg("/stil"))
        self.assertEqual(config.load("instellings")["stil_ure"]["aktief"], before)

    def test_polling_keeps_offset(self):
        self.web.telegram_updates = [{**self.msg("/status"), "update_id": 500}]
        self.assertEqual(self.bot.poll_once(timeout=0), 1)
        self.assertEqual(self.db.get_meta("telegram_offset"), "500")
        self.bot.poll_once(timeout=0)
        polls = self.sent("getUpdates")
        self.assertEqual(polls[-1]["offset"], 501)

    def test_unconfigured_bot_helps_with_setup(self):
        settings = config.load("instellings")
        settings["telegram"]["chat_id"] = ""
        config.save("instellings", settings)
        try:
            self.bot.handle(self.msg("hallo", chat=555))
            self.assertIn("Koppel my foon", self.sent()[-1]["text"])
            self.assertEqual(self.app._bot_seen_chat("123:abc"), ("555", "Oom Koos"))
            self.assertIsNone(self.app._bot_seen_chat("ander:token"))
        finally:
            settings["telegram"]["chat_id"] = "424242"
            config.save("instellings", settings)


if __name__ == "__main__":
    unittest.main()
