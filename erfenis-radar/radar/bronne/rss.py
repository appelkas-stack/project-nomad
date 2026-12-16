"""RSS- en Atom-voere: Google Nuus, Google Alerts, Bing Nuus, blogs en WordPress-werwe."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from . import build_url, clean, domain_of, find_price

ATOM = "{http://www.w3.org/2005/Atom}"
MEDIA = "{http://search.yahoo.com/mrss/}"


def _strip_html(html: str) -> tuple[str, str]:
    """Gee (teks, eerste-beeld-url) terug."""
    if not html:
        return "", ""
    soup = BeautifulSoup(html, "html.parser")
    img = soup.find("img")
    return clean(soup.get_text(" "), 800), (img.get("src", "") if img else "")


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def parse(content: bytes, base_url: str = "") -> list[dict]:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError("Die voer is nie geldige RSS/Atom nie.") from exc

    items: list[dict] = []
    if _local(root.tag) == "feed":  # Atom
        for entry in root.findall(f"{ATOM}entry"):
            link = ""
            for ln in entry.findall(f"{ATOM}link"):
                if ln.get("rel", "alternate") == "alternate":
                    link = ln.get("href", "")
                    break
            title_html = entry.findtext(f"{ATOM}title") or ""
            summary = entry.findtext(f"{ATOM}content") or entry.findtext(f"{ATOM}summary") or ""
            title, _ = _strip_html(title_html)
            text, img = _strip_html(summary)
            if link:
                items.append({"url": link, "titel": clean(title, 300), "teks": text, "prys": find_price(text),
                              "beeld": img, "domein": domain_of(_google_alert_target(link))})
        return items

    channel = root.find("channel")
    if channel is None:
        channel = root
    for it in channel.iter("item"):
        link = (it.findtext("link") or "").strip()
        if not link:
            guid = it.findtext("guid") or ""
            link = guid if guid.startswith("http") else ""
        if not link:
            continue
        title, _ = _strip_html(it.findtext("title") or "")
        text, img = _strip_html(it.findtext("description") or "")
        media = it.find(f"{MEDIA}content")
        if media is None:  # let wel: 'n leë Element is "vals", dus nie "or" gebruik nie
            media = it.find(f"{MEDIA}thumbnail")
        if media is not None and media.get("url"):
            img = media.get("url")
        enc = it.find("enclosure")
        if not img and enc is not None and (enc.get("type") or "").startswith("image"):
            img = enc.get("url", "")
        if not img:  # bv. Bing Nuus se <News:Image>
            for child in it:
                if _local(child.tag).lower() in ("image", "thumbnail") and (child.text or "").strip().startswith("http"):
                    img = child.text.strip()
                    break
        src = it.find("source")
        src_url = src.get("url") if src is not None and src.get("url") else link
        items.append({
            "url": link,
            "titel": clean(title, 300),
            "teks": text,
            "prys": find_price(f"{title} {text}"),
            "beeld": img,
            "domein": domain_of(src_url),
        })
    return items


def _google_alert_target(link: str) -> str:
    """Google Alerts-skakels lyk soos https://www.google.com/url?...&url=ECHTE-ADRES."""
    from urllib.parse import parse_qs, urlsplit

    parts = urlsplit(link)
    if "google." in parts.netloc and parts.path == "/url":
        target = parse_qs(parts.query).get("url", [""])[0]
        return target or link
    return link


def fetch_items(fetcher, bron: dict, query: str | None = None) -> list[dict]:
    url = build_url(bron["url"], query)
    page = fetcher.get(url, accept="application/rss+xml, application/atom+xml, application/xml, text/xml")
    items = parse(page.content, page.url)
    for item in items:
        target = _google_alert_target(item["url"])
        if target != item["url"]:
            item["url"] = target
    return items
