"""Foto's vir elke vonds: as 'n bron nie self 'n foto gee nie, besoek die radar die item se eie
bladsy en neem die hooffoto (dieselfde een wat Facebook/WhatsApp wys as jy die skakel deel)."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

from .bronne import absolute

# Prente wat nie die voorwerp self is nie.
BAD_IMG = re.compile(
    r"logo|favicon|sprite|placeholder|no[-_]?image|noimage|blank\.|spacer|pixel\.|1x1|avatar|/icons?/|"
    r"loading|lazy[-_]?load|badge|banner[-_]?ad|share[-_]?image[-_]?default|default[-_]?og|gravatar|"
    r"\.svg(\?|$)|data:image",
    re.IGNORECASE,
)
GOOD_CLASS = re.compile(r"product|gallery|lot|main|primary|featured|zoom|hero|item|wp-post-image|photo|image",
                        re.IGNORECASE)
# Bladsye waar ons nie die regte artikel kan bereik nie (skakels wat net deur JavaScript aanstuur).
SKIP_HOSTS = ("news.google.com",)


def real_target(url: str) -> str:
    """Pak aanstuur-skakels uit (Google Alerts, Bing Nuus) sodat ons die regte bladsy besoek."""
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if ("google." in host and parts.path == "/url") or ("bing.com" in host and "apiclick" in parts.path):
        q = parse_qs(parts.query)
        target = (q.get("url") or q.get("q") or [""])[0]
        if target.startswith("http"):
            return target
    return url


def _ok(url: str | None) -> bool:
    return bool(url) and url.startswith(("http://", "https://", "//", "/")) and not BAD_IMG.search(url)


def _ld_image(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and value:
        return _ld_image(value[0])
    if isinstance(value, dict):
        return value.get("url") or value.get("contentUrl") or ""
    return ""


def _size(img) -> int:
    best = 0
    for attr in ("width", "height", "data-width", "data-height"):
        m = re.match(r"\d+", str(img.get(attr) or ""))
        if m:
            best = max(best, int(m.group()))
    return best


def find_image(html: str | bytes, page_url: str) -> str:
    """Die beste foto op 'n item se bladsy, of '' as daar niks bruikbaars is nie."""
    soup = BeautifulSoup(html, "html.parser")

    # 1. Deel-prentjies (og:image / twitter:image): die werf se eie keuse.
    for key in ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src"):
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and _ok(tag.get("content")):
            return absolute(page_url, tag["content"].strip())
    link = soup.find("link", rel="image_src")
    if link and _ok(link.get("href")):
        return absolute(page_url, link["href"])

    # 2. Gestruktureerde data (Product / VisualArtwork / ...).
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (ValueError, TypeError):
            continue
        nodes = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for node in nodes:
            if isinstance(node, dict):
                img = _ld_image(node.get("image"))
                if _ok(img):
                    return absolute(page_url, img)
    prop = soup.find(attrs={"itemprop": "image"})
    if prop is not None:
        img = prop.get("content") or prop.get("src") or prop.get("href")
        if _ok(img):
            return absolute(page_url, img)

    # 3. Die grootste/mees belowende <img> in die hoofinhoud.
    for tag in soup(["header", "footer", "nav", "aside", "script", "style", "noscript"]):
        tag.decompose()
    root = soup.find("main") or soup.find("article") or soup.body or soup
    best, best_score = "", 0
    for img in root.find_all("img"):
        src = ""
        for attr in ("data-zoom-image", "data-large_image", "data-src", "data-lazy-src", "data-original", "src"):
            if img.get(attr) and not str(img.get(attr)).startswith("data:"):
                src = img.get(attr)
                break
        if not src and (img.get("srcset") or img.get("data-srcset")):
            src = (img.get("srcset") or img.get("data-srcset")).split(",")[-1].strip().split(" ")[0]
        if not _ok(src):
            continue
        size = _size(img)
        if size and size < 120:
            continue  # ikone en duimnaels
        classes = " ".join(img.get("class") or []) + " " + " ".join((img.parent.get("class") or []) if img.parent else [])
        score = 1 + (3 if GOOD_CLASS.search(classes) else 0) + (2 if size >= 300 else 0) + (1 if img.get("alt") else 0)
        if score > best_score:
            best, best_score = src, score
    return absolute(page_url, best) if best else ""
