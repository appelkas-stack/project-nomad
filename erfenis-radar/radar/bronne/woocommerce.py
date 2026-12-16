"""Enige WooCommerce-winkel (WordPress): die publieke Store API gee produkte sonder aanmelding."""

from __future__ import annotations

from urllib.parse import quote_plus, urlsplit

from bs4 import BeautifulSoup

from . import clean

ENDPOINTS = ("/wp-json/wc/store/v1/products", "/wp-json/wc/store/products")


def base_url(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def _price(prices: dict) -> str:
    if not prices or not prices.get("price"):
        return ""
    try:
        minor = int(prices.get("currency_minor_unit", 2))
        value = int(prices["price"]) / (10 ** minor)
        symbol = prices.get("currency_symbol") or prices.get("currency_code") or ""
        return f"{symbol} {value:,.0f}".replace(",", " ").strip()
    except (TypeError, ValueError):
        return str(prices.get("price"))


def parse(data: list) -> list[dict]:
    items = []
    for p in data if isinstance(data, list) else []:
        link = p.get("permalink")
        if not link:
            continue
        desc = BeautifulSoup((p.get("short_description") or "") + " " + (p.get("description") or ""),
                             "html.parser").get_text(" ")
        cats = " ".join(c.get("name", "") for c in p.get("categories") or [])
        images = p.get("images") or []
        price = _price(p.get("prices") or {})
        if p.get("is_in_stock") is False:
            price = (price + " (verkoop)").strip()
        items.append({
            "url": link,
            "titel": clean(BeautifulSoup(p.get("name") or "", "html.parser").get_text(" "), 300),
            "teks": clean(f"{desc} {cats}", 1500),
            "prys": price,
            "beeld": images[0].get("src", "") if images else "",
        })
    return items


def fetch_items(fetcher, bron: dict, query: str | None = None) -> list[dict]:
    base = base_url(bron["url"])
    endpoint = bron.get("_woo_endpoint") or ENDPOINTS[0]
    search = f"&search={quote_plus(query)}" if query else ""
    page = fetcher.get(f"{base}{endpoint}?per_page=100&orderby=date&order=desc{search}", accept="application/json")
    return parse(page.json())


def looks_like(fetcher, url: str) -> str | None:
    """Gee die werkende eindpunt terug, of None."""
    base = base_url(url)
    for endpoint in ENDPOINTS:
        try:
            page = fetcher.get(f"{base}{endpoint}?per_page=1", accept="application/json")
            data = page.json()
            if isinstance(data, list):
                return endpoint
        except Exception:  # noqa: BLE001
            continue
    return None
