"""Kennisgewings: Telegram (direk na jou foon) en e-pos."""

from __future__ import annotations

import html
import os
import re
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage

import requests

TELEGRAM_API = os.environ.get("RADAR_TELEGRAM_API", "https://api.telegram.org")
NTFY_DEFAULT = "https://ntfy.sh"

# E-pos-verskaffers: kies een en die bediener en poort word reg ingevul.
EPOS_VERSKAFFERS = {
    "yahoo": {"naam": "Yahoo Mail", "bediener": "smtp.mail.yahoo.com", "poort": 465},
    "gmail": {"naam": "Gmail", "bediener": "smtp.gmail.com", "poort": 587},
    "icloud": {"naam": "iCloud Mail", "bediener": "smtp.mail.me.com", "poort": 587},
}


def _e(text) -> str:
    return html.escape(str(text or ""), quote=False)


def badge(telling: int, warm: int) -> str:
    return "🔥 WARM VONDS" if telling >= warm else "⭐ Nuwe vonds"


def format_item(item: dict, warm: int) -> str:
    lines = [f"<b>{badge(item['telling'], warm)}</b>  (telling {item['telling']})",
             f"<b>{_e(item.get('titel'))[:300]}</b>"]
    if item.get("prys"):
        lines.append(f"💰 {_e(item['prys'])}")
    lines.append(f"🏛 {_e(item.get('bron_naam'))}")
    onderwerpe = item.get("onderwerpe") or []
    terme = [t for t in (item.get("terme") or []) if not str(t).startswith("−")][:5]
    if onderwerpe:
        lines.append(f"🔎 {_e(', '.join(onderwerpe[:3]))}" + (f" · {_e(', '.join(terme))}" if terme else ""))
    lines.append(f'<a href="{html.escape(item["url"], quote=True)}">👉 Maak oop</a>')
    return "\n".join(lines)


def item_buttons(key: str, status: str = "nuut") -> dict:
    """Telegram-knoppies onder 'n vonds (merk / verberg / herstel)."""
    if status == "verberg":
        row = [{"text": "↩️ Herstel", "callback_data": f"h:{key}"}]
    elif status == "gemerk":
        row = [{"text": "✅ Gemerk (tik om te ontmerk)", "callback_data": f"u:{key}"},
               {"text": "✕ Verberg", "callback_data": f"v:{key}"}]
    else:
        row = [{"text": "⭐ Merk", "callback_data": f"m:{key}"},
               {"text": "✕ Verberg", "callback_data": f"v:{key}"}]
    return {"inline_keyboard": [row]}


def in_quiet_hours(settings: dict, now: datetime | None = None) -> bool:
    quiet = settings.get("stil_ure") or {}
    if not quiet.get("aktief"):
        return False
    now = now or datetime.now()
    try:
        start = int(str(quiet.get("van", "22:00")).split(":")[0])
        end = int(str(quiet.get("tot", "06:00")).split(":")[0])
    except ValueError:
        return False
    h = now.hour
    return (start <= h or h < end) if start > end else (start <= h < end)


class Alerter:
    def __init__(self, settings: dict):
        self.settings = settings
        self.tg = settings.get("telegram") or {}
        self.mail = settings.get("epos") or {}
        self.push = settings.get("ntfy") or {}

    @property
    def any_channel(self) -> bool:
        return self.telegram_ready or self.email_ready or self.ntfy_ready

    @property
    def ntfy_ready(self) -> bool:
        return bool(self.push.get("aktief") and self.push.get("onderwerp"))

    @property
    def telegram_ready(self) -> bool:
        return bool(self.tg.get("aktief") and self.tg.get("token") and self.tg.get("chat_id"))

    @property
    def email_ready(self) -> bool:
        m = self.mail
        return bool(m.get("aktief") and m.get("bediener") and (m.get("aan") or m.get("gebruiker")))

    # ---------- Telegram ----------
    def _tg(self, method: str, **payload) -> dict:
        url = f"{TELEGRAM_API}/bot{self.tg['token']}/{method}"
        resp = requests.post(url, json=payload, timeout=20)
        try:
            data = resp.json()
        except ValueError:
            data = {"ok": False, "description": f"HTTP {resp.status_code}"}
        if not data.get("ok"):
            raise RuntimeError(data.get("description") or "Telegram het die boodskap geweier.")
        return data

    def telegram_text(self, text: str) -> None:
        self._tg("sendMessage", chat_id=self.tg["chat_id"], text=text, parse_mode="HTML",
                 disable_web_page_preview=False)
        time.sleep(0.4)

    def telegram_item(self, item: dict, warm: int) -> None:
        text = format_item(item, warm)
        extra = {}
        if item.get("sleutel"):
            # Knoppies onder elke vonds: merk of verberg dit sommer van jou foon af.
            extra["reply_markup"] = item_buttons(item["sleutel"], item.get("status", "nuut"))
        if item.get("beeld"):
            try:
                self._tg("sendPhoto", chat_id=self.tg["chat_id"], photo=item["beeld"],
                         caption=text[:1020], parse_mode="HTML", **extra)
                time.sleep(0.4)
                return
            except Exception:  # noqa: BLE001 - foto het misluk, stuur gewone teks
                pass
        self._tg("sendMessage", chat_id=self.tg["chat_id"], text=text, parse_mode="HTML",
                 disable_web_page_preview=False, **extra)
        time.sleep(0.4)

    # ---------- Push na die iPhone (gratis ntfy-app) ----------
    def _ntfy(self, payload: dict) -> None:
        server = (self.push.get("bediener") or NTFY_DEFAULT).rstrip("/")
        payload = {"topic": self.push["onderwerp"], **{k: v for k, v in payload.items() if v}}
        resp = requests.post(server + "/", json=payload, timeout=20)
        if resp.status_code >= 400:
            raise RuntimeError(f"ntfy het geweier (HTTP {resp.status_code})")
        time.sleep(0.3)

    def ntfy_item(self, item: dict, warm: int) -> None:
        is_warm = item["telling"] >= warm
        lines = [str(item.get("titel") or "")[:300]]
        if item.get("prys"):
            lines.append(f"💰 {item['prys']}")
        lines.append(f"🏛 {item.get('bron_naam') or ''}")
        if item.get("onderwerpe"):
            lines.append("🔎 " + ", ".join(item["onderwerpe"][:3]))
        self._ntfy({
            "title": f"{'WARM VONDS' if is_warm else 'Nuwe vonds'} · telling {item['telling']}",
            "message": "\n".join(lines),
            "tags": ["fire"] if is_warm else ["star"],
            "priority": 5 if is_warm else 4,
            "click": item["url"],
            "attach": item.get("beeld") or "",
            "actions": [{"action": "view", "label": "Maak oop", "url": item["url"], "clear": True}],
        })

    def ntfy_text(self, title: str, message: str, click: str = "") -> None:
        self._ntfy({"title": title, "message": message[:3500], "tags": ["scroll"], "click": click})

    # ---------- E-pos ----------
    def email(self, subject: str, body_html: str, plain: str = "") -> None:
        m = self.mail
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = m.get("van") or m.get("gebruiker") or "erfenis-radar@localhost"
        msg["To"] = m.get("aan") or m["gebruiker"]
        msg.set_content(plain or "Maak hierdie e-pos in HTML oop om die vondste te sien.")
        msg.add_alternative(body_html if body_html.lstrip().startswith("<!DOCTYPE") else email_page(body_html),
                            subtype="html")
        port = int(m.get("poort") or 587)
        ctx = ssl.create_default_context()
        if port == 465:
            with smtplib.SMTP_SSL(m["bediener"], port, context=ctx, timeout=30) as s:
                if m.get("gebruiker"):
                    s.login(m["gebruiker"], m.get("wagwoord", ""))
                s.send_message(msg)
        else:
            with smtplib.SMTP(m["bediener"], port, timeout=30) as s:
                s.starttls(context=ctx)
                if m.get("gebruiker"):
                    s.login(m["gebruiker"], m.get("wagwoord", ""))
                s.send_message(msg)

    # ---------- Hoëvlak ----------
    def send_items(self, items: list[dict], warm: int, digest_after: int = 6) -> list[str]:
        """Stuur vondste. Gee die sleutels terug wat suksesvol gestuur is."""
        if not items or not self.any_channel:
            return []
        sent: list[str] = []
        errors: list[str] = []
        individual = items if len(items) <= digest_after else items[:3]
        if self.telegram_ready:
            try:
                for it in individual:
                    self.telegram_item(it, warm)
                if len(items) > len(individual):
                    rest = items[len(individual):]
                    lines = [f"<b>📋 Nog {len(rest)} vondste</b> (kyk op die paneel vir almal):"]
                    for it in rest[:15]:
                        lines.append(f'• ({it["telling"]}) <a href="{html.escape(it["url"], quote=True)}">'
                                     f'{_e(it.get("titel"))[:90]}</a>')
                    self.telegram_text("\n".join(lines))
                sent = [it["sleutel"] for it in items]
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Telegram: {exc}")
        if self.ntfy_ready:
            try:
                for it in individual:
                    self.ntfy_item(it, warm)
                if len(items) > len(individual):
                    rest = items[len(individual):]
                    lines = [f"({it['telling']}) {str(it.get('titel') or '')[:80]}" for it in rest[:15]]
                    self.ntfy_text(f"Nog {len(rest)} vondste", "\n".join(lines))
                sent = [it["sleutel"] for it in items]
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Push: {exc}")
        if self.email_ready:
            try:
                warm_n = sum(1 for it in items if it["telling"] >= warm)
                if len(items) == 1:
                    subject = f"{'🔥 WARM' if warm_n else '⭐'} {str(items[0].get('titel') or '')[:70]}"
                else:
                    subject = f"Erfenis-Radar: {len(items)} nuwe vondste" + (f" ({warm_n} WARM!)" if warm_n else "")
                plain = "\n\n".join(f"({it['telling']}) {it.get('titel')}\n{it.get('prys') or ''} {it.get('bron_naam')}\n"
                                     f"{it['url']}" for it in items[:50])
                self.email(subject, email_finds(items[:50], warm), plain)
                sent = [it["sleutel"] for it in items]
            except Exception as exc:  # noqa: BLE001
                errors.append(f"E-pos: {exc}")
        if errors and not sent:
            raise RuntimeError("; ".join(errors))
        return sent

    def send_notice(self, text_html: str) -> None:
        if self.telegram_ready:
            self.telegram_text(text_html)
        if self.ntfy_ready:
            plain = re.sub(r"<[^>]+>", "", text_html)
            self.ntfy_text("Erfenis-Radar", html.unescape(plain))
        if self.email_ready and not (self.telegram_ready or self.ntfy_ready):
            self.email("Erfenis-Radar kennisgewing", text_html.replace("\n", "<br>"))


# ---------- E-pos in museum-styl (werk in die iPhone se Mail-app) ----------
_P = "#f4ead2"    # perkament
_W = "#2a1a10"    # donker hout
_G = "#b8862b"    # goud
_INK = "#2b1d12"


def email_page(inner_html: str, title: str = "Ekspedisie-verslag") -> str:
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
</head><body style="margin:0;padding:0;background:{_W}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{_W}"><tr><td align="center" style="padding:18px 10px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px">
<tr><td style="padding:14px 18px;text-align:center;border:2px solid {_G};border-bottom:0;background:#3b2414">
<div style="font:700 22px/1.2 Georgia,'Times New Roman',serif;letter-spacing:4px;color:#e8c56d">ERFENIS-RADAR</div>
<div style="font:italic 14px/1.4 Georgia,serif;color:#d9c49a">{_e(title)}</div></td></tr>
<tr><td style="background:{_P};border:2px solid {_G};padding:16px 16px 6px;font:16px/1.5 Georgia,serif;color:{_INK}">
{inner_html}</td></tr>
<tr><td style="text-align:center;padding:12px;font:italic 12px Georgia,serif;color:#a38b62">
Gestuur deur jou Erfenis-Radar · koop altyd eers met herkoms en 'n kenner se oordeel</td></tr>
</table></td></tr></table></body></html>"""


def email_finds(items: list[dict], warm: int) -> str:
    rows = []
    for it in items:
        is_warm = it["telling"] >= warm
        url = html.escape(it["url"], quote=True)
        seal = "#8e2a1c" if is_warm else _G
        label = "🔥 WARM VONDS" if is_warm else "⭐ NUWE VONDS"
        img = ""
        if it.get("beeld"):
            img = (f'<a href="{url}"><img src="{html.escape(it["beeld"], quote=True)}" width="100%" alt="" '
                   f'style="display:block;width:100%;max-height:340px;object-fit:cover;border:6px solid #c9a24a;'
                   f'outline:1px solid #6b4a1c;margin:0 0 10px"></a>')
        topics = ", ".join((it.get("onderwerpe") or [])[:3])
        rows.append(f"""<div style="margin:0 0 18px;padding:0 0 16px;border-bottom:1px dashed #b9a27a">
<div style="font:700 12px/1 Georgia,serif;letter-spacing:2px;color:{seal};margin:0 0 8px">{label} · TELLING {it['telling']}</div>
{img}<a href="{url}" style="font:700 19px/1.3 Georgia,serif;color:{_INK};text-decoration:none">{_e(it.get('titel'))}</a>
<div style="margin:6px 0 0;font:15px/1.5 Georgia,serif;color:#5a4630">
{('<b style="color:#2f5d46">' + _e(it['prys']) + '</b> · ') if it.get('prys') else ''}{_e(it.get('bron_naam'))}
{('<br><i>' + _e(topics) + '</i>') if topics else ''}</div>
<a href="{url}" style="display:inline-block;margin-top:10px;padding:9px 16px;background:{_G};color:#fff;font:700 15px Georgia,serif;
text-decoration:none;border-radius:4px">Bekyk die stuk →</a></div>""")
    title = f"{len(items)} nuwe vonds" + ("te" if len(items) != 1 else "")
    return email_page("".join(rows), title)


def telegram_find_chat_id(token: str) -> tuple[str, str] | None:
    """Kyk na die bot se jongste boodskappe en gee (chat_id, naam) van die laaste sender terug."""
    resp = requests.get(f"{TELEGRAM_API}/bot{token}/getUpdates", timeout=20)
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("description") or "Ongeldige bot-token.")
    for upd in reversed(data.get("result", [])):
        msg = upd.get("message") or upd.get("channel_post") or {}
        chat = msg.get("chat") or {}
        if chat.get("id"):
            name = chat.get("first_name") or chat.get("title") or chat.get("username") or ""
            return str(chat["id"]), name
    return None
