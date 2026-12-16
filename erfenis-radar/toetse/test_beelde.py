"""Foto's vir vondste, push-kennisgewings (ntfy) en die museum-e-pos."""

import json
import os
import unittest
import urllib.request
from unittest import mock

from toetse.test_radar import TMP, _reset_data

from radar import alerts, beelde, config
from radar.bronne import rss
from radar.db import Database
from radar.fetch import Fetcher
from toetse.fixtures import FakeWeb


class FindImageTests(unittest.TestCase):
    def test_og_image_wins(self):
        html = '<html><head><meta property="og:image" content="/foto/groot.jpg"></head><body><img src="/a.jpg"></body></html>'
        self.assertEqual(beelde.find_image(html, "https://w.example/lot/1"), "https://w.example/foto/groot.jpg")

    def test_logo_og_image_is_skipped_for_ld_json(self):
        html = """<html><head><meta property="og:image" content="/static/logo.png">
        <script type="application/ld+json">{"@graph":[{"@type":"Product","image":["https://cdn.example/p1.jpg"]}]}</script>
        </head><body></body></html>"""
        self.assertEqual(beelde.find_image(html, "https://w.example/p"), "https://cdn.example/p1.jpg")

    def test_largest_content_image(self):
        html = """<html><body><header><img src="/logo.jpg"></header><main>
        <img src="/klein.jpg" width="40"><img src="data:image/gif;base64,xx" data-src="/lazy/groot.jpg" width="800" class="product-image">
        <img src="/ander.jpg"></main><footer><img src="/f.jpg"></footer></body></html>"""
        self.assertEqual(beelde.find_image(html, "https://w.example/x"), "https://w.example/lazy/groot.jpg")

    def test_nothing_useful(self):
        html = '<html><body><img src="/icons/cart.svg"><img src="/spacer.gif" width="1"></body></html>'
        self.assertEqual(beelde.find_image(html, "https://w.example/x"), "")

    def test_unwrap_redirect_links(self):
        self.assertEqual(beelde.real_target("https://www.google.com/url?rct=j&url=https://a.example/b&ct=ga"),
                         "https://a.example/b")
        self.assertEqual(beelde.real_target("https://www.bing.com/news/apiclick.aspx?ref=FexRss&url=https%3a%2f%2fn.example%2fz"),
                         "https://n.example/z")
        self.assertEqual(beelde.real_target("https://shop.example/p/1"), "https://shop.example/p/1")

    def test_bing_news_image_in_rss(self):
        feed = b"""<?xml version="1.0"?><rss xmlns:News="https://www.bing.com/news/search?q=x&amp;format=rss"><channel>
        <item><title>Kruger pond verkoop</title><link>https://n.example/a</link><description>x</description>
        <News:Image>https://www.bing.com/th?id=OVFT.abc&amp;pid=News</News:Image></item></channel></rss>"""
        self.assertEqual(rss.parse(feed)[0]["beeld"], "https://www.bing.com/th?id=OVFT.abc&pid=News")


class EnrichAndPushTests(unittest.TestCase):
    def setUp(self):
        _reset_data()
        self.web = FakeWeb()
        base = self.web.base
        config.save("bronne", {"bronne": [
            {"id": "katalogus", "naam": "Toets-veilinghuis", "tipe": "outo", "url": f"{base}/katalogus", "aktief": True},
            {"id": "nuus", "naam": "Toets-nuus", "tipe": "rss", "url": f"{base}/nuus.xml?q={{q}}", "aktief": True,
             "soekterme": ["Kruger pond"]},
            {"id": "alerts", "naam": "Toets-Alerts", "tipe": "rss", "url": f"{base}/alerts.xml", "aktief": True},
        ], "verwyder": [d["id"] for d in config.defaults("bronne")["bronne"]]})
        settings = config.load("instellings")
        settings["ntfy"] = {"aktief": True, "bediener": base, "onderwerp": "erfenis-radar-toets"}
        config.save("instellings", settings)
        self.db = Database(os.path.join(TMP, "beelde.db"))
        from radar.scanner import Scanner
        self.scanner = Scanner(self.db, fetcher=Fetcher(delay=0))

    def tearDown(self):
        self.db.close()
        self.web.close()

    def by_title(self, part):
        return next(f for f in self.db.finds(0) if part in f["titel"])

    def test_finds_get_photos_from_their_own_pages(self):
        self.scanner.scan(force=True)
        base = self.web.base
        self.assertEqual(self.by_title("Diyatalawa")["beeld"], f"{base}/img/104-groot.jpg")
        self.assertEqual(self.by_title("Churchill")["beeld"], f"{base}/img/churchill-brief.jpg")
        self.assertEqual(self.by_title("proof penny")["beeld"], f"{base}/img/penny.jpg")
        self.assertEqual(self.by_title("Single 9")["beeld"], f"{base}/img/101.jpg")  # bron het self een gegee
        # Elke bladsy word net een keer vir 'n foto besoek.
        visits = self.web.hits.count("/lot/104")
        self.scanner.scan(force=True)
        self.assertEqual(self.web.hits.count("/lot/104"), visits)

    def test_push_alert_has_photo_and_opens_item(self):
        self.scanner.scan(force=True)  # basislyn: niks gestuur nie
        self.assertEqual(self.web.ntfy_calls, [])
        self.web.extra_lot = True
        self.scanner.scan(force=True)
        msgs = [m for m in self.web.ntfy_calls if "Veldpond" in m.get("message", "")]
        self.assertEqual(len(msgs), 1, self.web.ntfy_calls)
        m = msgs[0]
        self.assertEqual(m["topic"], "erfenis-radar-toets")
        self.assertTrue(m["click"].endswith("/lot/105"))
        self.assertTrue(m["attach"].endswith("/img/105.jpg"))
        self.assertIn("WARM", m["title"])
        self.assertEqual(m["actions"][0]["action"], "view")

    def test_museum_email_has_photo_and_button(self):
        settings = config.load("instellings")
        settings["ntfy"]["aktief"] = False
        settings["epos"] = {"aktief": True, "bediener": "smtp.mail.yahoo.com", "poort": 465,
                            "gebruiker": "ek@voorbeeld.example", "wagwoord": "x", "aan": ""}
        config.save("instellings", settings)
        sent = []

        class FakeSMTP:
            def __init__(self, host, port, **kw):
                self.host, self.port = host, port

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def login(self, user, pw):
                sent.append(("login", user))

            def send_message(self, msg):
                sent.append(("msg", msg))

        with mock.patch("smtplib.SMTP_SSL", FakeSMTP):
            a = alerts.Alerter(config.load("instellings"))
            item = {"sleutel": "k", "url": "https://w.example/lot/9", "titel": "Paul Kruger signed letter 1899",
                    "telling": 16, "prys": "R 80 000", "bron_naam": "Strauss & Co", "beeld": "https://w.example/9.jpg",
                    "onderwerpe": ["Paul Kruger"]}
            self.assertEqual(a.send_items([item], warm=11), ["k"])
        self.assertEqual(sent[0], ("login", "ek@voorbeeld.example"))
        msg = sent[1][1]
        self.assertEqual(msg["To"], "ek@voorbeeld.example")  # leeg "aan" = stuur na jouself
        self.assertIn("WARM", msg["Subject"])
        html = msg.get_body(("html",)).get_content()
        self.assertIn('src="https://w.example/9.jpg"', html)
        self.assertIn("Bekyk die stuk", html)
        self.assertIn("ERFENIS-RADAR", html)


class PushSettingsTests(unittest.TestCase):
    def test_topic_is_generated_and_test_push_sent(self):
        _reset_data()
        web = FakeWeb()
        from radar.scanner import Scanner
        from radar.web.server import App, make_handler, serve
        db = Database(os.path.join(TMP, "push.db"))
        scanner = Scanner(db, fetcher=Fetcher(delay=0))
        httpd = serve(db, scanner, port=0)
        port = httpd.server_address[1]
        httpd.RequestHandlerClass = make_handler(App(db, scanner, port))
        import threading
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def call(path, body=None):
            req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": "application/json", "X-Radar": "1"},
                                         method="POST" if body is not None else "GET")
            with opener.open(req, timeout=20) as r:
                return json.loads(r.read())
        try:
            info = call("/api/ntfy")
            self.assertTrue(info["onderwerp"].startswith("erfenis-radar-"))
            self.assertGreater(len(info["onderwerp"]), 20)
            self.assertEqual(call("/api/ntfy")["onderwerp"], info["onderwerp"])  # bly dieselfde
            settings = config.load("instellings")
            settings["ntfy"]["bediener"] = web.base
            config.save("instellings", settings)
            self.assertTrue(call("/api/ntfy", {"aktief": True})["aktief"])
            call("/api/ntfy/toets", {})
            self.assertEqual(web.ntfy_calls[-1]["topic"], info["onderwerp"])
            self.assertTrue(call("/api/status")["push_gereed"])
        finally:
            httpd.shutdown()
            db.close()
            web.close()


if __name__ == "__main__":
    unittest.main()
