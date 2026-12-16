"""Enige webbladsy: soek self na items op die bladsy.

Werk vir veilingkatalogusse, soekresultate, kategoriebladsye en nuusbladsye.
1. Gestruktureerde data (JSON-LD / schema.org Product, Offer, ItemList) — die akkuraatste.
2. Skakels met hul "kaartjie" (die blokkie om die skakel): titel, prys en foto.
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from . import absolute, build_url, clean, domain_of, find_price

SOCIAL = ("facebook.", "twitter.", "x.com", "instagram.", "whatsapp.", "pinterest.", "linkedin.",
          "youtube.", "tiktok.", "google.", "apple.com", "play.google")
SKIP_PATH = re.compile(
    r"/(login|log-in|signin|sign-in|register|registreer|cart|basket|checkout|account|my-account|wishlist|"
    r"contact|kontak|about|oor-ons|privacy|terms|bepalings|faq|help|cdn-cgi|wp-login|feed|tag|author)(/|$|\?)",
    re.IGNORECASE,
)
ACTION_URL = re.compile(r"[?&](add[-_]to[-_](cart|wishlist|basket)|wishlist|compare)=", re.IGNORECASE)
CTA_TEXT = re.compile(
    r"^(add to (cart|basket|wishlist)|buy( it)? now|bid( now)?|place bid|bie|koop( nou)?|read more|lees meer|"
    r"view( lot| item| details)?|kyk|more( info)?|meer( inligting)?|details|besonderhede|watch|volg|select options|"
    r"quick view|enquire|navraag)\b",
    re.IGNORECASE,
)
MAX_ANCHORS = 2500
CARD_MAX_TEXT = 900
LD_TYPES = {"product", "individualproduct", "offer", "visualartwork", "creativework", "book", "painting",
            "sculpture", "article", "newsarticle", "event", "saleevent"}


def _same_site(a: str, b: str) -> bool:
    da, db = domain_of(a), domain_of(b)
    return da == db or da.endswith("." + db) or db.endswith("." + da)


def _ld_items(soup: BeautifulSoup, base: str) -> list[dict]:
    found: list[dict] = []

    def visit(node):
        if isinstance(node, list):
            for n in node:
                visit(n)
            return
        if not isinstance(node, dict):
            return
        types = node.get("@type", "")
        types = [types] if isinstance(types, str) else (types or [])
        types_l = {str(t).lower() for t in types}
        if "itemlist" in types_l:
            for el in node.get("itemListElement", []) or []:
                if isinstance(el, dict) and isinstance(el.get("item"), dict):
                    visit(el["item"])
                elif isinstance(el, dict) and el.get("url") and not el.get("@type", "").lower() == "product":
                    found.append({"url": absolute(base, el["url"]), "titel": clean(el.get("name"), 300),
                                  "teks": "", "prys": "", "beeld": ""})
                else:
                    visit(el)
        if types_l & LD_TYPES and (node.get("url") or node.get("@id")) and node.get("name"):
            url = node.get("url") or node.get("@id")
            if isinstance(url, str) and not url.startswith("#"):
                img = node.get("image")
                if isinstance(img, list):
                    img = img[0] if img else ""
                if isinstance(img, dict):
                    img = img.get("url", "")
                offers = node.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                price = ""
                if isinstance(offers, dict) and offers.get("price"):
                    cur = offers.get("priceCurrency", "")
                    price = f"{'R' if cur == 'ZAR' else cur} {offers['price']}".strip()
                found.append({
                    "url": absolute(base, url),
                    "titel": clean(node.get("name"), 300),
                    "teks": clean(BeautifulSoup(str(node.get("description") or ""), "html.parser").get_text(" "), 800),
                    "prys": price,
                    "beeld": absolute(base, img) if isinstance(img, str) else "",
                })
        for key in ("@graph", "mainEntity", "hasPart", "itemOffered"):
            if key in node:
                visit(node[key])

    for script in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        raw = script.string or script.get_text() or ""
        try:
            visit(json.loads(raw.strip()))
        except (ValueError, TypeError):
            continue
    return found


def _img_src(img, base: str) -> str:
    for attr in ("data-src", "data-lazy-src", "data-original", "src"):
        val = img.get(attr)
        if val and not val.startswith("data:"):
            return absolute(base, val)
    srcset = img.get("srcset") or img.get("data-srcset")
    if srcset:
        return absolute(base, srcset.split(",")[0].split(" ")[0])
    return ""


def parse(html: str | bytes, page_url: str, allow_other_domains: bool = False) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        if tag.name == "script" and "ld+json" in (tag.get("type") or ""):
            continue
        tag.decompose()

    items: dict[str, dict] = {}
    for it in _ld_items(soup, page_url):
        if it["url"] and it["titel"]:
            it["_ld"] = True
            items[it["url"]] = it

    for tag in soup(["script"]):
        tag.decompose()
    for tag in soup(["nav", "footer", "header"]):
        # Bladsy-kop en -voet bevat net navigasie; hou dit uit die resultate.
        # ('n <header> binne 'n <article> bevat dikwels die titel-skakel: los dit.)
        if tag.name == "nav" or tag.find_parent("article") is None:
            tag.decompose()

    text_cache: dict[int, str] = {}
    links_cache: dict[int, set] = {}

    def text_of(el) -> str:
        key = id(el)
        if key not in text_cache:
            text_cache[key] = clean(el.get_text(" "), 5000)
        return text_cache[key]

    def titled_links_in(el) -> set:
        """Skakels met 'n regte titel (nie "Bied", "Kyk", 'n prentjie) binne hierdie blok."""
        key = id(el)
        if key not in links_cache:
            links_cache[key] = {
                absolute(page_url, x["href"]).split("#")[0]
                for x in el.find_all("a", href=True)
                if len(clean(x.get_text(" "), 100)) >= 12
            }
        return links_cache[key]

    page_canon = page_url.split("#")[0].rstrip("/")
    for a in soup.find_all("a", href=True)[:MAX_ANCHORS]:
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        url = absolute(page_url, href).split("#")[0]
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or url.rstrip("/") == page_canon:
            continue
        if any(s in parts.netloc for s in SOCIAL) or SKIP_PATH.search(parts.path) or ACTION_URL.search(url):
            continue
        if parts.path in ("", "/") and not parts.query:
            continue
        if not allow_other_domains and not _same_site(url, page_url):
            continue

        img = a.find("img")
        own = clean(" ".join(filter(None, [a.get_text(" "), a.get("title"), img.get("alt") if img else ""])), 300)
        # As die skakel 'n opskrif/titel-element bevat (kaartjie-skakels), is dit die beste titel.
        inner_heading = a.find(["h1", "h2", "h3", "h4", "h5", "h6"]) or a.find(
            class_=re.compile(r"(^|[-_ ])(title|titel|name|naam)($|[-_ ])", re.IGNORECASE))
        if inner_heading is not None and len(clean(inner_heading.get_text(" "))) >= 8:
            own = clean(inner_heading.get_text(" "), 300)
        is_cta = bool(CTA_TEXT.match(own))

        # Soek die "kaartjie" rondom die skakel (hoogstens 4 vlakke op).
        card = a
        node = a
        for _ in range(4):
            parent = node.parent
            if parent is None or parent.name in ("body", "html", "[document]"):
                break
            # Stop sodra die blok 'n ander item se titel-skakel bevat: dan is dit 'n lys, nie 'n kaartjie nie.
            if len(text_of(parent)) > CARD_MAX_TEXT or (titled_links_in(parent) - {url}):
                break
            card = parent
            node = parent
        card_text = text_of(card) if card is not a else own

        if is_cta and card is not a and (titled_links_in(card) - {url}):
            continue  # "Bied nou"/"Lees meer" langs 'n beter titel-skakel: slaan oor
        title = "" if is_cta else own
        quality = 1  # 2 = gestruktureerde data, 1 = skakel/opskrif, 0 = rofweg uit die kaartjie se teks
        if len(title) < 10:
            heading = None
            if card is not a:
                heading = card.find(["h1", "h2", "h3", "h4", "h5", "h6"]) or card.find(
                    class_=re.compile(r"(^|[-_ ])(title|titel|name|naam)($|[-_ ])", re.IGNORECASE))
            if heading is not None and len(clean(heading.get_text(" "))) >= 8:
                title = clean(heading.get_text(" "), 300)
            else:
                title, quality = clean(card_text, 160), 0
        if len(title) < 8 or len(title.split()) < 2:
            continue
        if not img and card is not a:
            img = card.find("img")
        image = _img_src(img, page_url) if img else ""

        existing = items.get(url)
        if existing:
            old_q = existing.get("_q", 2 if existing.get("_ld") else 1)
            if quality > old_q or (quality == old_q < 2 and len(title) > len(existing["titel"])):
                existing["titel"], existing["_q"] = title, quality
            if card_text and card_text not in existing["teks"]:
                existing["teks"] = clean(f"{existing['teks']} {card_text}", 1500)
            existing["beeld"] = existing["beeld"] or image
            existing["prys"] = existing["prys"] or find_price(card_text)
            continue
        items[url] = {
            "url": url,
            "titel": title,
            "teks": card_text if card_text != title else "",
            "prys": find_price(card_text),
            "beeld": image,
            "_q": quality,
        }

    out = []
    for it in items.values():
        it.pop("_ld", None)
        it.pop("_q", None)
        it.setdefault("domein", domain_of(it["url"]))
        out.append(it)
    return out


def fetch_items(fetcher, bron: dict, query: str | None = None) -> list[dict]:
    url = build_url(bron["url"], query)
    page = fetcher.get(url, accept="text/html,application/xhtml+xml")
    return parse(page.content, page.url, allow_other_domains=bool(bron.get("ander_domeine")))


def feed_links(html: bytes | str, page_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for link in soup.find_all("link", attrs={"rel": re.compile("alternate", re.I)}):
        if re.search(r"(rss|atom)\+xml", link.get("type", ""), re.I) and link.get("href"):
            href = absolute(page_url, link["href"])
            if "comments" not in href:
                out.append(href)
    return out


def platform_hints(html: bytes | str) -> set[str]:
    text = html.decode("utf-8", errors="ignore") if isinstance(html, bytes) else html
    hints = set()
    if "cdn.shopify.com" in text or "Shopify.theme" in text:
        hints.add("shopify")
    if "woocommerce" in text.lower():
        hints.add("woocommerce")
    if "wp-content" in text:
        hints.add("wordpress")
    return hints
