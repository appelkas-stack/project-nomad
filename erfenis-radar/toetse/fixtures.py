"""Nagemaakte webwerwe vir die toetse: 'n veilingkatalogus, 'n Shopify-winkel,
'n WooCommerce-winkel, 'n Google Nuus-voer, 'n Google Alerts-voer en Telegram."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CATALOGUE_HTML = """<!DOCTYPE html><html><head><title>Kaplan Wunderkammer</title>
<link rel="alternate" type="application/rss+xml" href="/feed.xml">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"ItemList","itemListElement":[
 {"@type":"ListItem","position":1,"item":{"@type":"Product","name":"Lot 101: 1898 ZAR Single 9 Pond, NGC MS62",
  "url":"/lot/101","image":"/img/101.jpg","offers":{"@type":"Offer","price":"450000","priceCurrency":"ZAR"}}}]}</script>
</head><body>
<header><nav><a href="/">Tuis</a> <a href="/login">Teken in</a> <a href="/about">Oor ons</a></nav></header>
<main>
 <div class="lot"><a href="/lot/102"><img src="/img/102.jpg" alt="Kruger"></a>
   <h3><a href="/lot/102">Lot 102: Paul Kruger signed letter, Pretoria 1899</a></h3>
   <span class="estimate">Estimate: R80 000 - R120 000</span></div>
 <div class="lot"><a href="/lot/103"><img data-src="/img/103.jpg" src="data:image/gif;base64,R0lGOD"></a>
   <h3><a href="/lot/103">Lot 103: Victorian mahogany side table</a></h3><span>R 2 500</span></div>
 <div class="lot"><h3><a href="/lot/104">Lot 104: Boer POW carved walking stick, Diyatalawa camp, Ceylon 1901</a></h3>
   <span>R 6 000</span> <a href="/lot/104">View lot</a></div>
 {{EXTRA}}
</main>
<footer><a href="/privacy">Privaatheid</a> <a href="https://facebook.com/kaplan">Facebook</a></footer>
</body></html>"""

EXTRA_LOT = """<div class="lot"><h3><a href="/lot/105">Lot 105: 1902 Veldpond, extremely fine, with provenance</a></h3>
   <img src="/img/105.jpg"><span>R 300 000</span></div>"""

SHOPIFY_JSON = {"products": [
    {"title": "Anglo-Boer War QSA medal, 5 clasps, named to Burgher", "handle": "qsa-medal",
     "body_html": "<p>Original naming, Defence of Ladysmith clasp.</p>", "product_type": "Medals", "vendor": "Militaria SA",
     "tags": ["boer war", "medals"], "variants": [{"price": "8500.00", "available": True}],
     "images": [{"src": "https://cdn.shopify.com/qsa.jpg"}]},
    {"title": "Modern brass candle holder", "handle": "candle", "body_html": "", "variants": [{"price": "150.00"}],
     "images": []},
]}

WOO_JSON = [
    {"name": "Statenbijbel 1714 met koperbeslag en familie-register", "permalink": "http://SITE/produk/statenbijbel",
     "short_description": "<p>Ou Nederlandse Bybel uit 'n Voortrekkerfamilie.</p>", "description": "",
     "prices": {"price": "1250000", "currency_minor_unit": 2, "currency_symbol": "R"},
     "images": [{"src": "http://SITE/img/bybel.jpg"}], "categories": [{"name": "Boeke"}], "is_in_stock": True},
    {"name": "Crochet table cloth", "permalink": "http://SITE/produk/cloth", "short_description": "", "description": "",
     "prices": {"price": "20000", "currency_minor_unit": 2, "currency_symbol": "R"}, "images": [], "categories": []},
]

NEWS_RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Google News</title>
<item><title>Rare 1892 ZAR proof penny coming up for auction - IOL</title>
<link>https://news.example/articles/1892-penny</link>
<description>&lt;a href="x"&gt;Bassani Auction House will offer the coin&lt;/a&gt;</description>
<source url="https://www.newcoinauctions.co.za">New Coin Auctions</source></item>
<item><title>Rugby results - Sport24</title><link>https://news.example/rugby</link>
<description>Springboks win</description><source url="https://www.sport24.co.za">Sport24</source></item>
</channel></rss>"""

ALERTS_ATOM = """<?xml version="1.0" encoding="utf-8"?><feed xmlns="http://www.w3.org/2005/Atom">
<title>Google Alert - "Churchill"</title>
<entry><title type="html">&lt;b&gt;Churchill&lt;/b&gt; letter from Pretoria escape found</title>
<link href="https://www.google.com/url?rct=j&amp;sa=t&amp;url=https://www.antiques-blog.example/churchill-letter&amp;ct=ga"/>
<content type="html">A signed &lt;b&gt;Churchill&lt;/b&gt; letter written after the Boer War escape.</content></entry>
</feed>"""


ITEM_PAGES = {
    # Lot 104 het geen foto in die katalogus nie: die radar moet dit op die lot se eie bladsy kry.
    "/lot/104": """<html><head><meta property="og:image" content="/img/104-groot.jpg">
<meta property="og:title" content="Lot 104"></head><body><img src="/logo.png" class="logo"></body></html>""",
    "/articles/1892-penny": """<html><head><script type="application/ld+json">
{"@context":"https://schema.org","@type":"NewsArticle","image":[{"@type":"ImageObject","url":"/img/penny.jpg"}]}
</script></head><body><p>Penny</p></body></html>""",
    "/churchill-letter": """<html><body><header><img src="/site-logo.png"></header><main>
<img src="/img/thumb.jpg" width="60"><figure class="wp-block-image"><img src="/img/churchill-brief.jpg" width="900"
alt="Churchill letter"></figure></main></body></html>""",
}


class FakeWeb:
    """Een plaaslike bediener vir al die nagemaakte werwe + 'n nagemaakte Telegram-API."""

    def __init__(self):
        self.extra_lot = False
        self.broken = False
        self.telegram_calls: list[tuple[str, dict]] = []
        self.telegram_updates: list[dict] = []  # wat die nagemaakte bot se getUpdates teruggee
        self.ntfy_calls: list[dict] = []  # push-boodskappe (nagemaakte ntfy.sh)
        self.hits: list[str] = []  # elke GET-pad, om te tel hoeveel keer 'n bladsy besoek is
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                return

            def _send(self, code, body, ctype="text/html; charset=utf-8"):
                data = body.encode("utf-8") if isinstance(body, str) else body
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):  # noqa: N802
                path = urlsplit(self.path).path
                fake.hits.append(path)
                site = f"http://{self.headers.get('Host')}"
                if path == "/robots.txt":
                    return self._send(200, "User-agent: *\nDisallow: /geheim\n", "text/plain")
                if path.startswith("/katalogus"):
                    if fake.broken:
                        return self._send(503, "down")
                    html = CATALOGUE_HTML.replace("{{EXTRA}}", EXTRA_LOT if fake.extra_lot else "")
                    return self._send(200, html)
                if path == "/geheim":
                    return self._send(200, "<a href='/x'>Paul Kruger signed letter secret</a>")
                if path.startswith("/bot") and path.endswith("/getUpdates"):
                    return self._send(200, json.dumps({"ok": True, "result": [
                        {"message": {"chat": {"id": 424242, "first_name": "Oom Koos"}}}]}), "application/json")
                if path == "/products.json":
                    return self._send(200, json.dumps(SHOPIFY_JSON), "application/json")
                if path == "/shopify-tuis":
                    return self._send(200, "<html><script src='https://cdn.shopify.com/s/x.js'></script>"
                                           "<body><a href='/products/qsa-medal'>QSA</a></body></html>")
                if path == "/wp-json/wc/store/v1/products":
                    return self._send(200, json.dumps(WOO_JSON).replace("http://SITE", site), "application/json")
                if path == "/woo-tuis":
                    return self._send(200, "<html><body class='woocommerce'><link href='/wp-content/x.css'></body></html>")
                if path == "/nuus.xml":
                    q = parse_qs(urlsplit(self.path).query).get("q", [""])[0]
                    body = NEWS_RSS.replace("ZAR proof penny", f"ZAR proof penny ({q})")
                    return self._send(200, body.replace("https://news.example", site), "application/rss+xml")
                if path == "/alerts.xml":
                    return self._send(200, ALERTS_ATOM.replace("https://www.antiques-blog.example", site),
                                      "application/atom+xml")
                if path in ITEM_PAGES:
                    return self._send(200, ITEM_PAGES[path])
                return self._send(404, "nie gevind nie")

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                path = urlsplit(self.path).path
                if path == "/":
                    fake.ntfy_calls.append(body)
                    return self._send(200, json.dumps({"id": "x", "event": "message"}), "application/json")
                if path.startswith("/bot"):
                    method = path.rsplit("/", 1)[-1]
                    fake.telegram_calls.append((method, body))
                    if method == "getUpdates":
                        result, fake.telegram_updates = fake.telegram_updates, []
                        return self._send(200, json.dumps({"ok": True, "result": result}), "application/json")
                    if method == "sendPhoto":
                        return self._send(200, json.dumps({"ok": False, "description": "foto kan nie gelaai word"}),
                                          "application/json")
                    return self._send(200, json.dumps({"ok": True, "result": {}}), "application/json")
                return self._send(404, "{}")

            def do_HEAD(self):  # noqa: N802
                self.send_response(200)
                self.end_headers()

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
