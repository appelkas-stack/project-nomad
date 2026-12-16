"""Kennisgewings: Telegram (direk na jou foon) en e-pos."""

from __future__ import annotations

import html
import os
import smtplib
import ssl
import time
from datetime import datetime
from email.message import EmailMessage

import requests

TELEGRAM_API = os.environ.get("RADAR_TELEGRAM_API", "https://api.telegram.org")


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

    @property
    def any_channel(self) -> bool:
        return self.telegram_ready or self.email_ready

    @property
    def telegram_ready(self) -> bool:
        return bool(self.tg.get("aktief") and self.tg.get("token") and self.tg.get("chat_id"))

    @property
    def email_ready(self) -> bool:
        m = self.mail
        return bool(m.get("aktief") and m.get("bediener") and m.get("aan"))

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

    # ---------- E-pos ----------
    def email(self, subject: str, body_html: str) -> None:
        m = self.mail
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = m.get("van") or m.get("gebruiker") or "erfenis-radar@localhost"
        msg["To"] = m["aan"]
        msg.set_content("Maak hierdie e-pos in HTML oop om die vondste te sien.")
        msg.add_alternative(f"<html><body style='font-family:sans-serif'>{body_html}</body></html>", subtype="html")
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
        if self.email_ready:
            try:
                body = "".join(
                    f"<p><b>{_e(badge(it['telling'], warm))} ({it['telling']})</b><br>"
                    f"<a href='{html.escape(it['url'], quote=True)}'>{_e(it.get('titel'))}</a><br>"
                    f"{_e(it.get('prys'))} — {_e(it.get('bron_naam'))}</p>"
                    for it in items[:50]
                )
                warm_n = sum(1 for it in items if it["telling"] >= warm)
                subject = f"Erfenis-Radar: {len(items)} nuwe vondste" + (f" ({warm_n} WARM!)" if warm_n else "")
                self.email(subject, body)
                sent = [it["sleutel"] for it in items]
            except Exception as exc:  # noqa: BLE001
                errors.append(f"E-pos: {exc}")
        if errors and not sent:
            raise RuntimeError("; ".join(errors))
        return sent

    def send_notice(self, text_html: str) -> None:
        if self.telegram_ready:
            self.telegram_text(text_html)
        elif self.email_ready:
            self.email("Erfenis-Radar kennisgewing", text_html.replace("\n", "<br>"))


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
