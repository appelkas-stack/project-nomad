"""Bron-tipes. Elke bron gee 'n lys items terug:
{"url", "titel", "teks", "prys", "beeld", "domein"(opsioneel)}.

Tipes:
  rss          RSS/Atom-voere (Google Nuus, Google Alerts, Bing Nuus, blogs)
  shopify      Enige Shopify-winkel (gebruik /products.json)
  woocommerce  Enige WooCommerce/WordPress-winkel (gebruik die publieke Store API)
  webblad      Enige webbladsy: lees skakels, JSON-LD en pryse self uit
  outo         Probeer self uitvind watter van die bogenoemde werk
"""

from __future__ import annotations

import re
from urllib.parse import quote_plus, urljoin, urlsplit

PRICE_RE = re.compile(
    r"(?:(?<![A-Za-z])(?:R|ZAR|US\$|USD|\$|£|GBP|€|EUR)\s?\d[\d\s,.]*\d"
    r"|\d[\d\s,.]*\d\s?(?:ZAR|USD|GBP|EUR)(?![A-Za-z]))"
)


def clean(text: str | None, limit: int = 600) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text[:limit]


def find_price(text: str) -> str:
    if not text:
        return ""
    for m in PRICE_RE.finditer(text):
        val = m.group(0).strip()
        digits = re.sub(r"\D", "", val)
        if len(digits) < 2:
            continue
        # "ZAR 1892" is 'n jaartal (Zuid-Afrikaansche Republiek), nie 'n prys nie.
        if re.fullmatch(r"(?i)(zar\s?(1[6-9]\d\d|20\d\d))|((1[6-9]\d\d|20\d\d)\s?(zar|usd|gbp|eur))", val):
            continue
        return val
    return ""


def domain_of(url: str) -> str:
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def fill_query(url_template: str, query: str | None) -> str:
    if "{q}" not in url_template:
        return url_template
    return url_template.replace("{q}", quote_plus(query or ""))


def fill_query_path(url_template: str, query: str | None) -> str:
    """Vir adresse waar die soekwoord in die pad staan (bv. Gumtree): {pad} -> woorde+met+plus."""
    if "{pad}" not in url_template:
        return url_template
    slug = re.sub(r"[^a-z0-9]+", "+", (query or "").lower()).strip("+")
    return url_template.replace("{pad}", slug)


def build_url(url_template: str, query: str | None) -> str:
    return fill_query_path(fill_query(url_template, query), query)


def needs_query(url_template: str) -> bool:
    return "{q}" in url_template or "{pad}" in url_template


def absolute(base: str, href: str | None) -> str:
    if not href:
        return ""
    return urljoin(base, href.strip())


def get_source(tipe: str):
    from . import rss, shopify, webblad, woocommerce

    return {
        "rss": rss.fetch_items,
        "shopify": shopify.fetch_items,
        "woocommerce": woocommerce.fetch_items,
        "webblad": webblad.fetch_items,
    }.get(tipe)
