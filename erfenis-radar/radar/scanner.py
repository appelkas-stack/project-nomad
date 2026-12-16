"""Die hart van die radar: besoek bronne op skedule, vind nuwe items, gee tellings,
stuur kennisgewings en hou die gesondheid van elke bron dop."""

from __future__ import annotations

import html
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from . import beelde, config
from .alerts import Alerter, in_quiet_hours
from .bronne import domain_of, get_source, needs_query
from .bronne import outo
from .db import Database, now_iso
from .fetch import Fetcher, FetchError
from .matcher import Matcher

log = logging.getLogger("radar")

# Net domeine wat self na 'n veilinghuis/antiekwinkel klink (nie nuusblaaie nie).
DISCOVERY_HINT = re.compile(
    r"auction|veiling|afslaer|antique|antiek|collectab|collector|numismat|coin|munt|militaria|medal|africana|"
    r"rarebook|bookshop|antiquarian|stamp|philatel|gallery|galler|bid",
    re.IGNORECASE,
)
NEWS_DOMAINS = ("news.google.", "bing.com", "msn.com", "yahoo.", "google.com")


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


class Scanner:
    def __init__(self, db: Database, fetcher: Fetcher | None = None):
        self.db = db
        self.settings = config.load("instellings")
        self._own_fetcher = fetcher is None
        self.fetcher = fetcher or Fetcher(delay=float(self.settings.get("wag_sekondes_per_werf", 3)))
        self.matcher = Matcher(config.load("soeklys"))
        self._scan_lock = threading.Lock()
        self.busy = False
        self.progress = ""
        self._known_domains: set[str] = set()
        self.stop_event = threading.Event()
        self.wake_event = threading.Event()

    # ---------- konfigurasie ----------
    def reload(self) -> None:
        self.settings = config.load("instellings")
        self.matcher = Matcher(config.load("soeklys"))
        if not self._own_fetcher:
            return  # toetse gee hul eie Fetcher sonder wagtye
        self.fetcher.delay = float(self.settings.get("wag_sekondes_per_werf", self.fetcher.delay))
        for b in config.load("bronne").get("bronne", []):
            if b.get("wag_sekondes") is not None:
                host = urlsplit(b["url"].replace("{q}", "x").replace("{pad}", "x")).netloc.lower()
                self.fetcher.host_delay[host] = float(b["wag_sekondes"])

    def thresholds(self) -> tuple[int, int, int]:
        sl = config.load("soeklys")
        return (int(sl.get("minimum_telling", 4)),
                int(self.settings.get("kennisgewing_drempel", 7)),
                int(self.settings.get("warm_drempel", 11)))

    def all_queries(self) -> list[str]:
        sl = config.load("soeklys")
        seen, out = set(), []
        for t in sl.get("onderwerpe", []):
            if not t.get("aktief", True):
                continue
            for q in t.get("soekterme", []):
                key = q.strip().lower()
                if key and key not in seen:
                    seen.add(key)
                    out.append(q.strip())
        return out

    # ---------- een bron ----------
    def _resolve_type(self, bron: dict) -> dict:
        """'outo'-bronne: vind die tipe een keer uit en onthou dit."""
        if bron.get("tipe") != "outo":
            return bron
        status = self.db.source_status(bron["id"])
        if status.get("ontdekte_tipe"):
            tipe, _, extra = status["ontdekte_tipe"].partition("|")
            resolved = dict(bron, tipe=tipe)
            if extra:
                resolved["_woo_endpoint"] = extra
            return resolved
        found = outo.detect(self.fetcher, bron["url"])
        code = found["tipe"] + ("|" + found["_woo_endpoint"] if found.get("_woo_endpoint") else "")
        self.db.update_source_status(bron["id"], ontdekte_tipe=code)
        self.db.log(f"{bron['naam']}: outomaties herken as '{found['tipe']}'. {found.get('nota', '')}")
        resolved = dict(bron, tipe=found["tipe"])
        if found.get("_woo_endpoint"):
            resolved["_woo_endpoint"] = found["_woo_endpoint"]
        return resolved

    def _queries_for(self, bron: dict) -> list[str | None]:
        if not needs_query(bron["url"]):
            return [None]
        queries = bron.get("soekterme") or self.all_queries()
        if not queries:
            return []
        per_round = max(1, int(bron.get("soektogte_per_rondte", 6)))
        if per_round >= len(queries):
            return list(queries)
        status = self.db.source_status(bron["id"])
        start = int(status.get("soek_indeks") or 0) % len(queries)
        chosen = [queries[(start + i) % len(queries)] for i in range(per_round)]
        self.db.update_source_status(bron["id"], soek_indeks=(start + per_round) % len(queries))
        return chosen

    def scan_source(self, bron: dict) -> dict:
        summary = {"bron": bron["naam"], "items": 0, "nuut": 0, "vondste": 0, "fout": ""}
        self.db.update_source_status(bron["id"], laaste_poging=now_iso())
        try:
            resolved = self._resolve_type(bron)
            fetch = get_source(resolved["tipe"])
            if fetch is None:
                raise FetchError(f"Onbekende brontipe: {resolved['tipe']}")
            errors = []
            for query in self._queries_for(resolved):
                try:
                    items = fetch(self.fetcher, resolved, query)
                except (FetchError, ValueError) as exc:
                    errors.append(str(exc))
                    continue
                code = f"{bron['id']}|{(query or '').lower()}"
                baseline = not self.db.baseline_done(code)
                for item in items:
                    if not item.get("url"):
                        continue
                    summary["items"] += 1
                    result = self.matcher.score(item.get("titel", ""), item.get("teks", ""))
                    _, is_new = self.db.upsert_item(item, bron, result, baseline=baseline)
                    if is_new:
                        summary["nuut"] += 1
                        if result:
                            summary["vondste"] += 1
                    if result and resolved["tipe"] == "rss":
                        self._maybe_discover(item)
                self.db.set_baseline(code)
            if errors and summary["items"] == 0:
                raise FetchError(errors[0])
            st = self.db.source_status(bron["id"])
            empty = (st.get("leeg_agtereen") or 0) + 1 if summary["items"] == 0 else 0
            self.db.update_source_status(
                bron["id"], laaste_sukses=now_iso(), laaste_fout="" if not errors else errors[0],
                foute_agtereen=0, leeg_agtereen=empty, laaste_aantal=summary["items"],
                gewaarsku=0 if summary["items"] else st.get("gewaarsku", 0),
            )
            if empty == 3 and not needs_query(bron["url"]):
                self._source_warning(bron, "Die bladsy het 3 keer agtereen geen items gegee nie — "
                                           "die webwerf het dalk verander.")
        except Exception as exc:  # noqa: BLE001 - een bron mag nooit die hele radar laat val nie
            msg = str(exc) or exc.__class__.__name__
            summary["fout"] = msg
            st = self.db.source_status(bron["id"])
            fails = (st.get("foute_agtereen") or 0) + 1
            self.db.update_source_status(bron["id"], laaste_fout=msg, foute_agtereen=fails)
            if fails == 3:
                self._source_warning(bron, msg)
            log.warning("%s: %s", bron["naam"], msg)
        return summary

    def _source_warning(self, bron: dict, msg: str) -> None:
        st = self.db.source_status(bron["id"])
        if st.get("gewaarsku"):
            return
        self.db.update_source_status(bron["id"], gewaarsku=1)
        self.db.log(f"Bron werk nie: {bron['naam']} — {msg}", "waarskuwing")
        if not st.get("laaste_sukses"):
            return  # het nog nooit gewerk nie: wys net rooi op die paneel, moenie die foon pla nie
        alerter = Alerter(self.settings)
        if alerter.any_channel and self.settings.get("waarsku_oor_bronne", True):
            try:
                alerter.send_notice(f"⚠️ <b>Bron werk nie meer nie:</b> {html.escape(bron['naam'])}\n"
                                    f"{html.escape(msg)}\nKyk op die paneel onder 'Bronne'.")
            except Exception:  # noqa: BLE001
                pass

    def _maybe_discover(self, item: dict) -> None:
        dom = item.get("domein") or domain_of(item["url"])
        if not dom or not re.fullmatch(r"[a-z0-9.-]+", dom) or any(n in dom for n in NEWS_DOMAINS):
            return
        if dom in self._known_domains:
            return
        if DISCOVERY_HINT.search(dom):
            self.db.discover(dom, item["url"], item.get("titel", ""))

    # ---------- alle bronne ----------
    def due_sources(self, force: bool = False) -> list[dict]:
        sources = [b for b in config.load("bronne").get("bronne", []) if b.get("aktief", True)]
        if force:
            return sources
        default_iv = int(self.settings.get("skandeer_interval_minute", 15))
        statuses = self.db.all_source_status()
        now = datetime.now(timezone.utc)
        due = []
        for b in sources:
            last = _parse_iso((statuses.get(b["id"]) or {}).get("laaste_poging"))
            interval = int(b.get("interval_minute") or default_iv)
            if last is None or now - last >= timedelta(minutes=interval):
                due.append(b)
        return due

    def scan(self, force: bool = False, only: list[str] | None = None) -> list[dict]:
        if not self._scan_lock.acquire(blocking=False):
            return []
        self.busy = True
        try:
            self.reload()
            self._known_domains = {domain_of(b["url"]) for b in config.load("bronne").get("bronne", [])}
            sources = self.due_sources(force=force or bool(only))
            if only:
                sources = [b for b in sources if b["id"] in only]
            if not sources:
                return []
            self.progress = f"Skandeer {len(sources)} bronne…"
            # Verskillende webwerwe gelyktydig; dieselfde webwerf altyd een-vir-een (die Fetcher wag).
            workers = max(1, min(int(self.settings.get("gelyktydige_werwe", 6)), len(sources)))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                summaries = list(pool.map(self.scan_source, sources))
            total_new = sum(s["vondste"] for s in summaries)
            self.db.set_meta("laaste_skandering", now_iso())
            self.db.log(f"Skandering klaar: {len(sources)} bronne, {sum(s['nuut'] for s in summaries)} nuwe items, "
                        f"{total_new} nuwe vondste.")
            self.enrich_images()
            self.send_pending()
            self.db.prune()
            return summaries
        finally:
            self.busy = False
            self.progress = ""
            self._scan_lock.release()

    def enrich_images(self, limit: int | None = None) -> int:
        """Gee vondste sonder foto 'n foto van hul eie bladsy (voor die kennisgewings uitgaan)."""
        minimum, _, _ = self.thresholds()
        limit = int(self.settings.get("fotos_per_rondte", 20)) if limit is None else limit
        todo = self.db.needs_image(minimum, limit) if limit > 0 else []
        if not todo:
            return 0
        self.progress = f"Soek foto's vir {len(todo)} vondste…"

        def one(row: dict) -> bool:
            target = beelde.real_target(row["url"])
            if any(h in domain_of(target) for h in beelde.SKIP_HOSTS):
                self.db.set_image(row["sleutel"], "")
                return False
            try:
                page = self.fetcher.get(target, accept="text/html,application/xhtml+xml")
                img = beelde.find_image(page.content, page.url)
            except Exception as exc:  # noqa: BLE001 - geen foto is nie 'n ramp nie
                log.info("Geen foto vir %s: %s", target, exc)
                img = ""
            self.db.set_image(row["sleutel"], img)
            return bool(img)

        workers = max(1, min(int(self.settings.get("gelyktydige_werwe", 6)), len(todo)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            found = sum(pool.map(one, todo))
        if found:
            self.db.log(f"📷 {found} foto's gevind vir vondste sonder prentjie.")
        return found

    def send_pending(self) -> int:
        minimum, threshold, warm = self.thresholds()
        alerter = Alerter(self.settings)
        if not alerter.any_channel:
            return 0
        pending = self.db.pending_alerts(threshold)
        if not pending:
            return 0
        if in_quiet_hours(self.settings):
            pending = [p for p in pending if p["telling"] >= warm]
            if not pending:
                return 0
        try:
            sent = alerter.send_items(pending, warm)
            self.db.mark_sent(sent)
            return len(sent)
        except Exception as exc:  # noqa: BLE001
            self.db.log(f"Kon nie kennisgewing stuur nie: {exc}", "fout")
            return 0

    def baseline_summary(self) -> None:
        """Na die heel eerste skandering: een opsommingsboodskap in plaas van honderde."""
        if self.db.get_meta("eerste_opsomming_gestuur"):
            return
        minimum, threshold, warm = self.thresholds()
        counts = self.db.counts(minimum, warm)
        alerter = Alerter(self.settings)
        if counts.get("vondste") and alerter.any_channel:
            try:
                alerter.send_notice(
                    f"🪰 <b>Erfenis-Radar is aan diens!</b>\nEerste skandering het "
                    f"<b>{counts['vondste']}</b> bestaande items gevind wat by jou soeklys pas "
                    f"({counts['warm']} warm). Kyk op die paneel. Van nou af kry jy 'n boodskap "
                    f"sodra iets NUUTS verskyn.")
                self.db.set_meta("eerste_opsomming_gestuur", now_iso())
            except Exception as exc:  # noqa: BLE001
                self.db.log(f"Kon nie opsomming stuur nie: {exc}", "fout")

    # ---------- agtergrond-lus ----------
    def run_forever(self) -> None:
        self.db.log("Radar het begin.")
        while not self.stop_event.is_set():
            try:
                results = self.scan()
                if results:
                    self.baseline_summary()
            except Exception as exc:  # noqa: BLE001
                log.exception("Skandeerfout")
                self.db.log(f"Onverwagte fout: {exc}", "fout")
            self.wake_event.wait(timeout=60)
            self.wake_event.clear()

    def next_run_in_minutes(self) -> int | None:
        sources = [b for b in config.load("bronne").get("bronne", []) if b.get("aktief", True)]
        if not sources:
            return None
        statuses = self.db.all_source_status()
        default_iv = int(self.settings.get("skandeer_interval_minute", 15))
        now = datetime.now(timezone.utc)
        best = None
        for b in sources:
            last = _parse_iso((statuses.get(b["id"]) or {}).get("laaste_poging"))
            if last is None:
                return 0
            remaining = (last + timedelta(minutes=int(b.get("interval_minute") or default_iv)) - now).total_seconds()
            best = remaining if best is None else min(best, remaining)
        return max(0, int((best or 0) // 60))


def start_background(scanner: Scanner) -> threading.Thread:
    t = threading.Thread(target=scanner.run_forever, name="radar-skandeerder", daemon=True)
    t.start()
    return t


def wait_for_idle(scanner: Scanner, timeout: float = 600) -> None:
    end = time.time() + timeout
    while scanner.busy and time.time() < end:
        time.sleep(0.5)
