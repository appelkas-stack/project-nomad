"""Toetse vir Erfenis-Radar. Hardloop met:  python -m unittest discover -s toetse -v"""

import json
import os
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request

# Een gedeelde toets-gids, ook as hierdie module twee keer gelaai word (as test_radar én toetse.test_radar).
TMP = os.environ.get("RADAR_TOETS_GIDS") or tempfile.mkdtemp(prefix="radar-toets-")
os.environ["RADAR_TOETS_GIDS"] = TMP
os.environ["RADAR_DATA"] = TMP

from radar import config  # noqa: E402
from radar.bronne import find_price, rss, shopify, webblad, woocommerce  # noqa: E402
from radar.db import Database, canonical_url  # noqa: E402
from radar.fetch import Fetcher, FetchError  # noqa: E402
from radar.matcher import Matcher, normalise  # noqa: E402

from toetse.fixtures import ALERTS_ATOM, CATALOGUE_HTML, NEWS_RSS, SHOPIFY_JSON, WOO_JSON, FakeWeb  # noqa: E402


def _reset_data():
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP, exist_ok=True)


class MatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _reset_data()
        cls.m = Matcher(config.load("soeklys"))

    def score(self, text):
        r = self.m.score(text)
        return r.telling if r else 0

    def test_normalise_afrikaans_and_dutch(self):
        self.assertEqual(normalise("Statenbijbel — Seël, Z.A.R."), "statenbybel seel z a r")

    def test_high_value_items_are_warm(self):
        for text in ["1898 ZAR Single 9 Pond NGC MS63", "Paul Kruger signed letter 1899",
                     "Winston Churchill typed letter signed 1950", "1874 Burgerspond fine beard",
                     "Sammy Marks tickey 1898 gold", "Mafeking siege blueprint stamp"]:
            self.assertGreaterEqual(self.score(text), 11, text)

    def test_interesting_items_trigger_alert(self):
        for text in ["Boer POW carving Ceylon Diyatalawa 1901", "Rare 1892 ZAR proof penny coming up for auction",
                     "London to Ladysmith via Pretoria first edition", "Antique Statenbijbel 1702 met koperbeslag"]:
            self.assertGreaterEqual(self.score(text), 7, text)

    def test_false_friends_are_ignored(self):
        for text in ["Churchill China teacup and saucer", "Kruger National Park safari print",
                     "1 oz Krugerrand 2020 gold bullion", "Nelson Mandela signed photo",
                     "Kitchener, Ontario city hall", "ZAR 1,500 for this lovely chair",
                     "Lovely Victorian side table", "Wanted to buy: Kruger ponde",
                     "Kitchener Waterloo region map"]:
            self.assertEqual(self.score(text), 0, text)

    def test_fakes_and_cheap_books_penalised(self):
        self.assertEqual(self.score("Replica Kruger pond 1898 fantasy coin"), 0)
        self.assertEqual(self.score("The Anglo-Boer War in 100 Objects paperback"), 0)
        self.assertEqual(self.score("after Pierneef print"), 0)

    def test_gap_matching_and_wildcards(self):
        self.assertGreaterEqual(self.score("ZAR 1896 2 shillings"), 4)          # zar shilling* met gaping
        self.assertGreaterEqual(self.score("Kruger 1898 halfpond"), 6)

    def test_points_syntax_and_explanation(self):
        r = self.m.score("1902 Veldpond with provenance")
        self.assertIn("veldpond*", r.terme)
        self.assertIn("provenance", r.terme)
        self.assertIn("ZAR-munte & Kruger ponde", r.onderwerpe)


class ParserTests(unittest.TestCase):
    def test_price_finder(self):
        self.assertEqual(find_price("Estimate: R80 000 - R120 000"), "R80 000")
        self.assertEqual(find_price("Sold for £1,200"), "£1,200")
        self.assertEqual(find_price("Made in 1899"), "")

    def test_catalogue_page(self):
        items = webblad.parse(CATALOGUE_HTML.replace("{{EXTRA}}", ""), "https://veiling.example/katalogus")
        by_url = {i["url"]: i for i in items}
        self.assertIn("https://veiling.example/lot/101", by_url)  # uit JSON-LD
        self.assertEqual(by_url["https://veiling.example/lot/101"]["prys"], "R 450000")
        lot102 = by_url["https://veiling.example/lot/102"]
        self.assertIn("Paul Kruger", lot102["titel"])
        self.assertEqual(lot102["prys"], "R80 000")
        self.assertEqual(lot102["beeld"], "https://veiling.example/img/102.jpg")
        self.assertEqual(by_url["https://veiling.example/lot/103"]["beeld"], "https://veiling.example/img/103.jpg")
        self.assertIn("Diyatalawa", by_url["https://veiling.example/lot/104"]["titel"])  # "View lot" nie die titel nie
        # Elke lot hou sy eie titel en prys — niks loop oor van die buurman nie.
        lot103 = by_url["https://veiling.example/lot/103"]
        self.assertIn("side table", lot103["titel"])
        self.assertEqual(lot103["prys"], "R 2 500")
        self.assertNotIn("Kruger", lot103["teks"])
        self.assertEqual(by_url["https://veiling.example/lot/104"]["prys"], "R 6 000")
        self.assertNotIn("Kruger", by_url["https://veiling.example/lot/104"]["teks"])
        for bad in ("/login", "/about", "/privacy", "facebook.com"):
            self.assertFalse(any(bad in u for u in by_url), bad)

    def test_shopify(self):
        items = shopify.parse(SHOPIFY_JSON, "https://winkel.co.za")
        self.assertEqual(items[0]["url"], "https://winkel.co.za/products/qsa-medal")
        self.assertEqual(items[0]["prys"], "R 8500.00")
        self.assertIn("Defence of Ladysmith", items[0]["teks"])

    def test_woocommerce(self):
        items = woocommerce.parse(json.loads(json.dumps(WOO_JSON).replace("http://SITE", "https://w.co.za")))
        self.assertEqual(items[0]["prys"], "R 12 500")
        self.assertEqual(items[0]["url"], "https://w.co.za/produk/statenbijbel")

    def test_rss_and_atom(self):
        news = rss.parse(NEWS_RSS.encode())
        self.assertEqual(news[0]["domein"], "newcoinauctions.co.za")
        self.assertIn("Bassani", news[0]["teks"])
        atom = rss.parse(ALERTS_ATOM.encode())
        self.assertIn("Churchill letter", atom[0]["titel"])
        self.assertEqual(atom[0]["domein"], "antiques-blog.example")

    def test_canonical_url(self):
        self.assertEqual(canonical_url("HTTPS://Site.co.za/lot/1/?utm_source=x&id=5#top"),
                         "https://site.co.za/lot/1?id=5")


class EndToEndTests(unittest.TestCase):
    def setUp(self):
        _reset_data()
        self.web = FakeWeb()
        os.environ["RADAR_TELEGRAM_API"] = self.web.base
        import radar.alerts as alerts
        alerts.TELEGRAM_API = self.web.base
        base = self.web.base
        config.save("bronne", {"bronne": [
            {"id": "katalogus", "naam": "Toets-veilinghuis", "tipe": "outo", "url": f"{base}/katalogus", "aktief": True},
            {"id": "shop", "naam": "Toets-Shopify", "tipe": "outo", "url": f"{base}/shopify-tuis", "aktief": True},
            {"id": "nuus", "naam": "Toets-nuus", "tipe": "rss", "url": f"{base}/nuus.xml?q={{q}}", "aktief": True,
             "soekterme": ["Kruger pond", "ZAR coin"]},
            {"id": "alerts", "naam": "Toets-Alerts", "tipe": "rss", "url": f"{base}/alerts.xml", "aktief": True},
        ], "verwyder": [d["id"] for d in config.defaults("bronne")["bronne"]]})
        settings = config.load("instellings")
        settings["telegram"] = {"aktief": True, "token": "123:abc", "chat_id": "999"}
        config.save("instellings", settings)
        self.db = Database(os.path.join(TMP, "radar.db"))
        from radar.scanner import Scanner
        self.scanner = Scanner(self.db, fetcher=Fetcher(delay=0))

    def tearDown(self):
        self.db.close()
        self.web.close()

    def test_full_cycle(self):
        # 1) Eerste skandering: basislyn — geen individuele boodskappe nie, wel een opsomming.
        results = self.scanner.scan(force=True)
        self.assertEqual({r["bron"]: r["fout"] for r in results},
                         {"Toets-veilinghuis": "", "Toets-Shopify": "", "Toets-nuus": "", "Toets-Alerts": ""})
        self.assertEqual(self.web.telegram_calls, [])
        self.scanner.baseline_summary()
        self.assertEqual(len(self.web.telegram_calls), 1)
        self.assertIn("aan diens", self.web.telegram_calls[0][1]["text"])
        status = self.db.all_source_status()
        self.assertTrue(status["shop"]["ontdekte_tipe"].startswith("shopify"))
        self.assertTrue(status["katalogus"]["ontdekte_tipe"].startswith("webblad"))

        minimum, threshold, warm = self.scanner.thresholds()
        finds = self.db.finds(minimum)
        titles = " | ".join(f["titel"] for f in finds)
        self.assertIn("Single 9", titles)
        self.assertIn("QSA", titles)
        self.assertIn("Churchill", titles)
        self.assertNotIn("side table", titles)
        self.assertNotIn("candle", titles)
        self.assertTrue(all(f["basislyn"] == 1 for f in finds))

        # 2) 'n Nuwe lot verskyn: dit moet as Telegram-boodskap uitgaan (foto misluk -> teks).
        self.web.telegram_calls.clear()
        self.web.extra_lot = True
        self.scanner.scan(force=True)
        methods = [m for m, _ in self.web.telegram_calls]
        self.assertIn("sendPhoto", methods)
        texts = [b.get("text", "") for m, b in self.web.telegram_calls if m == "sendMessage"]
        self.assertTrue(any("Veldpond" in t and "WARM" in t for t in texts), texts)

        # 3) Nie twee keer stuur nie.
        self.web.telegram_calls.clear()
        self.scanner.scan(force=True)
        self.assertEqual(self.web.telegram_calls, [])

        # 4) Nuwe sleutelwoord: ou items word herbereken maar NIE as nuus gestuur nie.
        sl = config.load("soeklys")
        sl["onderwerpe"].append({"id": "meubels", "naam": "Meubels", "punte": 8, "sleutelwoorde": ["side table"],
                                 "uitsluit": [], "soekterme": []})
        config.save("soeklys", sl)
        self.scanner.reload()
        changed = self.db.rescore_all(self.scanner.matcher)
        self.assertGreaterEqual(changed, 1)
        self.assertEqual(self.scanner.send_pending(), 0)

        # 5) Bron gaan stukkend: na 3 foute een waarskuwing.
        self.web.broken = True
        bron = next(b for b in config.load("bronne")["bronne"] if b["id"] == "katalogus")
        for _ in range(4):
            self.scanner.scan_source(bron)
        st = self.db.source_status("katalogus")
        self.assertEqual(st["foute_agtereen"], 4)
        warnings = [b["text"] for m, b in self.web.telegram_calls if m == "sendMessage" and "werk nie" in b.get("text", "")]
        self.assertEqual(len(warnings), 1)

        # 6) Ontdekking: die munt-veilinghuis uit die nuusvoer word voorgestel.
        self.assertIn("newcoinauctions.co.za", [d["domein"] for d in self.db.discovered()])

    def test_quiet_hours_hold_back_normal_finds(self):
        settings = config.load("instellings")
        settings["stil_ure"] = {"aktief": True, "van": "00:00", "tot": "23:59"}
        settings["kennisgewing_drempel"] = 4
        config.save("instellings", settings)
        self.scanner.reload()
        self.scanner.scan(force=True)
        self.web.extra_lot = True
        self.web.telegram_calls.clear()
        # Voeg 'n "gewone" vonds direk by om te kyk dat dit terug gehou word.
        self.db.upsert_item({"url": "http://x/qsa", "titel": "QSA medal"}, {"id": "t", "naam": "t"},
                            self.scanner.matcher.score("QSA medal Boer War"), baseline=False)
        self.scanner.scan(force=True)
        sent_text = " ".join(b.get("text", "") + b.get("caption", "") for _, b in self.web.telegram_calls)
        self.assertIn("Veldpond", sent_text)          # warm kom deur
        self.assertNotIn("QSA medal", sent_text)       # gewoon wag tot die oggend

    def test_robots_txt_respected(self):
        with self.assertRaises(FetchError):
            Fetcher(delay=0).get(f"{self.web.base}/geheim")


class WebPanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _reset_data()
        cls.web = FakeWeb()
        import radar.alerts as alerts
        alerts.TELEGRAM_API = cls.web.base
        config.save("bronne", {"bronne": [], "verwyder": [d["id"] for d in config.defaults("bronne")["bronne"]]})
        from radar.scanner import Scanner
        from radar.web.server import serve
        cls.db = Database(os.path.join(TMP, "radar.db"))
        cls.scanner = Scanner(cls.db, fetcher=Fetcher(delay=0))
        cls.httpd = serve(cls.db, cls.scanner, port=0)
        cls.port = cls.httpd.server_address[1]
        # Die poort is eers nou bekend: herbou die handler met die regte toegelate gashere.
        from radar.web.server import App, make_handler
        cls.httpd.RequestHandlerClass = make_handler(App(cls.db, cls.scanner, cls.port))
        import threading
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.db.close()
        cls.web.close()

    def call(self, path, body=None, headers=None):
        hdrs = {"Content-Type": "application/json", "X-Radar": "1"} if body is not None else {}
        hdrs.update(headers or {})
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=hdrs, method="POST" if body is not None else "GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=20) as resp:
            return json.loads(resp.read() or b"{}") if path.startswith("/api") else resp.read()

    def test_dashboard_and_status(self):
        html = self.call("/")
        self.assertIn(b"Erfenis-Radar", html)
        st = self.call("/api/status")
        self.assertIn("tellings", st)

    def test_post_requires_header_and_local_host(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("/api/skandeer", {}, headers={"X-Radar": ""})
        self.assertEqual(ctx.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("/api/status", headers={"Host": "evil.example"})
        self.assertEqual(ctx.exception.code, 401)  # vreemde gasheer = nie jou rekenaar nie: koppel eers
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.call("/api/skandeer", {}, headers={"Host": "evil.example"})
        self.assertEqual(ctx.exception.code, 403)

    def test_smart_add_source_and_telegram_link(self):
        r = self.call("/api/bronne/nuut", {"url": f"{self.web.base}/woo-tuis", "naam": "Toets Woo"})
        self.assertEqual(r["bron"]["id"], "toets-woo")
        bronne = self.call("/api/bronne")["bronne"]
        self.assertTrue(any(b["id"] == "toets-woo" for b in bronne))
        r = self.call("/api/telegram/chat-id", {"token": "123:abc"})
        self.assertEqual(r["chat_id"], "424242")
        self.call("/api/telegram/toets", {})
        self.assertTrue(any(m == "sendMessage" for m, _ in self.web.telegram_calls))

    def test_watchlist_save_rescores(self):
        sl = self.call("/api/soeklys")
        sl["onderwerpe"][0]["sleutelwoorde"].append("toetswoord = 9")
        r = self.call("/api/soeklys", sl)
        self.assertTrue(r["ok"])
        self.assertIn("toetswoord = 9", config.load("soeklys")["onderwerpe"][0]["sleutelwoorde"])


class ConfigTests(unittest.TestCase):
    def test_new_defaults_merge_but_deleted_stay_deleted(self):
        _reset_data()
        data = config.load("bronne")
        first_id = data["bronne"][0]["id"]
        config.remove_item("bronne", first_id)
        data = config.load("bronne")
        self.assertNotIn(first_id, [b["id"] for b in data["bronne"]])
        # Simuleer 'n gebruiker-lêer van 'n ouer weergawe wat 'n bron mis.
        second = data["bronne"].pop(0)
        config.save("bronne", data)
        self.assertIn(second["id"], [b["id"] for b in config.load("bronne")["bronne"]])


if __name__ == "__main__":
    unittest.main()
