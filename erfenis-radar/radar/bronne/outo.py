"""Slim byvoeg: plak enige adres en die radar vind self uit hoe om dit te lees."""

from __future__ import annotations

from . import domain_of, needs_query, rss, shopify, webblad, woocommerce


def _is_feed(content: bytes) -> bool:
    head = content[:600].lstrip().lower()
    return head.startswith(b"<?xml") and (b"<rss" in head or b"<feed" in head) or head.startswith((b"<rss", b"<feed"))


def detect(fetcher, url: str) -> dict:
    """Gee {'tipe', 'url', 'nota', ...} terug. Gooi FetchError as die bladsy nie oopmaak nie."""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if needs_query(url):
        lowered = url.lower()
        tipe = "rss" if ("rss" in lowered or "feed" in lowered or "format=rss" in lowered) else "webblad"
        return {"tipe": tipe, "url": url, "nota": "Soekadres: die radar vul self jou soekterme in."}

    page = fetcher.get(url)
    if _is_feed(page.content):
        n = len(rss.parse(page.content, page.url))
        return {"tipe": "rss", "url": url, "nota": f"RSS-voer met {n} items."}

    hints = webblad.platform_hints(page.content)
    if "shopify" in hints and shopify.looks_like(fetcher, url):
        return {"tipe": "shopify", "url": url, "nota": "Shopify-winkel: die radar lees die hele voorraad direk."}
    if hints & {"woocommerce", "wordpress"}:
        endpoint = woocommerce.looks_like(fetcher, url)
        if endpoint:
            return {"tipe": "woocommerce", "url": url, "_woo_endpoint": endpoint,
                    "nota": "WooCommerce-winkel: die radar lees die produkte direk."}

    items = webblad.parse(page.content, page.url)
    feeds = webblad.feed_links(page.content, page.url)
    nota = f"Gewone webblad: {len(items)} skakels/items gevind."
    if feeds:
        nota += f" Die werf het ook 'n RSS-voer: {feeds[0]}"
    return {"tipe": "webblad", "url": url, "nota": nota, "voere": feeds, "domein": domain_of(url)}
