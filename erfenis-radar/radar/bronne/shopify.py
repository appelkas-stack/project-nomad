"""Enige Shopify-winkel: /products.json gee die nuutste produkte in netjiese data."""

from __future__ import annotations

from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from . import clean


def base_url(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def _currency_prefix(base: str) -> str:
    host = urlsplit(base).netloc
    if host.endswith(".za"):
        return "R "
    if host.endswith(".uk"):
        return "£"
    return ""


def parse(data: dict, base: str) -> list[dict]:
    items = []
    prefix = _currency_prefix(base)
    for p in data.get("products", []):
        handle = p.get("handle")
        if not handle:
            continue
        body = BeautifulSoup(p.get("body_html") or "", "html.parser").get_text(" ")
        tags = p.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",")]
        variants = p.get("variants") or []
        price = ""
        available = True
        if variants:
            price = variants[0].get("price") or ""
            available = any(v.get("available", True) for v in variants)
        images = p.get("images") or []
        items.append({
            "url": f"{base}/products/{handle}",
            "titel": clean(p.get("title"), 300),
            "teks": clean(" ".join([body, p.get("product_type") or "", p.get("vendor") or "", " ".join(tags)]), 1500),
            "prys": (f"{prefix}{price}" if price else "") + ("" if available else " (verkoop)"),
            "beeld": images[0].get("src", "") if images else "",
        })
    return items


def fetch_items(fetcher, bron: dict, query: str | None = None) -> list[dict]:
    base = base_url(bron["url"])
    items: list[dict] = []
    for page_no in (1, 2):
        page = fetcher.get(f"{base}/products.json?limit=250&page={page_no}", accept="application/json")
        data = page.json()
        batch = parse(data, base)
        items.extend(batch)
        if len(batch) < 250:
            break
    return items


def looks_like(fetcher, url: str) -> bool:
    try:
        page = fetcher.get(f"{base_url(url)}/products.json?limit=1", accept="application/json")
        data = page.json()
        return isinstance(data, dict) and "products" in data
    except Exception:  # noqa: BLE001 - enige fout beteken: nie Shopify nie
        return False
