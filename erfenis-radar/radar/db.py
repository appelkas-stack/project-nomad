"""SQLite-databasis: alle items wat die radar al gesien het, die bronne se gesondheid,
en ontdekte nuwe webwerwe."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    sleutel TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    titel TEXT,
    teks TEXT,
    prys TEXT,
    beeld TEXT,
    bron_id TEXT,
    bron_naam TEXT,
    eerste_gesien TEXT,
    laaste_gesien TEXT,
    telling INTEGER DEFAULT 0,
    onderwerpe TEXT DEFAULT '[]',
    terme TEXT DEFAULT '[]',
    status TEXT DEFAULT 'nuut',
    gestuur INTEGER DEFAULT 0,
    basislyn INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS items_telling ON items(telling);
CREATE INDEX IF NOT EXISTS items_eerste ON items(eerste_gesien);

CREATE TABLE IF NOT EXISTS bron_status (
    bron_id TEXT PRIMARY KEY,
    laaste_poging TEXT,
    laaste_sukses TEXT,
    laaste_fout TEXT,
    foute_agtereen INTEGER DEFAULT 0,
    leeg_agtereen INTEGER DEFAULT 0,
    laaste_aantal INTEGER DEFAULT 0,
    soek_indeks INTEGER DEFAULT 0,
    gewaarsku INTEGER DEFAULT 0,
    ontdekte_tipe TEXT
);

CREATE TABLE IF NOT EXISTS basislyn (kode TEXT PRIMARY KEY, tyd TEXT);

CREATE TABLE IF NOT EXISTS ontdek (
    domein TEXT PRIMARY KEY,
    voorbeeld_url TEXT,
    voorbeeld_titel TEXT,
    aantal INTEGER DEFAULT 1,
    eerste_gesien TEXT,
    status TEXT DEFAULT 'nuut'
);

CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tyd TEXT,
    vlak TEXT,
    boodskap TEXT
);

CREATE TABLE IF NOT EXISTS meta (sleutel TEXT PRIMARY KEY, waarde TEXT);
"""

TRACKING_PARAMS = {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "srsltid"}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def item_key(url: str) -> str:
    return hashlib.sha1(canonical_url(url).encode("utf-8")).hexdigest()


class Database:
    def __init__(self, path):
        self.path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(items)")}
            if "beeld_gesoek" not in cols:  # nuwer weergawe: onthou of ons al 'n foto probeer kry het
                self._conn.execute("ALTER TABLE items ADD COLUMN beeld_gesoek INTEGER DEFAULT 0")
            self._conn.commit()

    # ---------- algemene hulp ----------
    def _exec(self, sql: str, params=()):
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _all(self, sql: str, params=()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._conn.execute(sql, params).fetchall()]

    def _one(self, sql: str, params=()) -> dict | None:
        with self._lock:
            row = self._conn.execute(sql, params).fetchone()
            return dict(row) if row else None

    def close(self):
        with self._lock:
            self._conn.close()

    # ---------- meta / log ----------
    def get_meta(self, key: str, default=None):
        row = self._one("SELECT waarde FROM meta WHERE sleutel=?", (key,))
        return row["waarde"] if row else default

    def set_meta(self, key: str, value) -> None:
        self._exec("INSERT INTO meta(sleutel, waarde) VALUES(?,?) ON CONFLICT(sleutel) DO UPDATE SET waarde=excluded.waarde",
                   (key, str(value)))

    def log(self, boodskap: str, vlak: str = "info") -> None:
        self._exec("INSERT INTO log(tyd, vlak, boodskap) VALUES(?,?,?)", (now_iso(), vlak, boodskap))
        self._exec("DELETE FROM log WHERE id < (SELECT MAX(id) - 500 FROM log)")

    def recent_log(self, limit: int = 50) -> list[dict]:
        return self._all("SELECT * FROM log ORDER BY id DESC LIMIT ?", (limit,))

    # ---------- items ----------
    def has_item(self, key: str) -> bool:
        return self._one("SELECT 1 AS x FROM items WHERE sleutel=?", (key,)) is not None

    def upsert_item(self, item: dict, bron: dict, result, baseline: bool) -> tuple[str, bool]:
        """Stoor 'n item. Gee (sleutel, is_nuut) terug."""
        key = item_key(item["url"])
        ts = now_iso()
        with self._lock:
            existing = self._conn.execute("SELECT sleutel FROM items WHERE sleutel=?", (key,)).fetchone()
            if existing:
                self._conn.execute(
                    "UPDATE items SET laaste_gesien=?, prys=COALESCE(NULLIF(?, ''), prys), "
                    "beeld=COALESCE(NULLIF(?, ''), beeld) WHERE sleutel=?",
                    (ts, item.get("prys") or "", item.get("beeld") or "", key),
                )
                self._conn.commit()
                return key, False
            self._conn.execute(
                "INSERT INTO items(sleutel, url, titel, teks, prys, beeld, bron_id, bron_naam, eerste_gesien, "
                "laaste_gesien, telling, onderwerpe, terme, basislyn) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    key,
                    item["url"],
                    (item.get("titel") or "")[:500],
                    (item.get("teks") or "")[:2000],
                    item.get("prys") or "",
                    item.get("beeld") or "",
                    bron.get("id"),
                    bron.get("naam"),
                    ts,
                    ts,
                    result.telling if result else 0,
                    json.dumps(result.onderwerpe if result else [], ensure_ascii=False),
                    json.dumps(result.terme if result else [], ensure_ascii=False),
                    1 if baseline else 0,
                ),
            )
            self._conn.commit()
            return key, True

    def rescore_all(self, matcher) -> int:
        """Herbereken tellings van alle gestoorde items (na 'n soeklys-verandering)."""
        rows = self._all("SELECT sleutel, titel, teks, telling FROM items")
        changed = 0
        with self._lock:
            for r in rows:
                res = matcher.score(r["titel"], r["teks"])
                tel = res.telling if res else 0
                if tel != r["telling"]:
                    changed += 1
                # 'n Ou item wat nou eers pas (nuwe sleutelwoord) wys op die paneel,
                # maar stuur nie 'n kennisgewing nie: dit is nie nuut op die webwerf nie.
                newly_matched = 1 if (not r["telling"] and tel) else 0
                self._conn.execute(
                    "UPDATE items SET telling=?, onderwerpe=?, terme=?, gestuur=MAX(gestuur, ?) WHERE sleutel=?",
                    (
                        tel,
                        json.dumps(res.onderwerpe if res else [], ensure_ascii=False),
                        json.dumps(res.terme if res else [], ensure_ascii=False),
                        newly_matched,
                        r["sleutel"],
                    ),
                )
            self._conn.commit()
        return changed

    def finds(self, minimum: int, filter_: str = "alles", query: str = "", onderwerp: str = "",
              limit: int = 200, offset: int = 0, warm: int = 11) -> list[dict]:
        where = ["telling >= ?"]
        params: list = [minimum]
        if filter_ == "gemerk":
            where.append("status = 'gemerk'")
        elif filter_ == "verberg":
            where = ["status = 'verberg'"]
            params = []
        else:
            where.append("status != 'verberg'")
        if filter_ == "warm":
            where.append("telling >= ?")
            params.append(warm)
        if filter_ == "nuut":
            where.append("status = 'nuut'")
        if query:
            where.append("(titel LIKE ? OR teks LIKE ? OR bron_naam LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like, like])
        if onderwerp:
            where.append("onderwerpe LIKE ?")
            params.append(f"%{onderwerp}%")
        sql = (
            "SELECT * FROM items WHERE " + " AND ".join(where)
            + " ORDER BY eerste_gesien DESC, telling DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        rows = self._all(sql, params)
        for r in rows:
            r["onderwerpe"] = json.loads(r.get("onderwerpe") or "[]")
            r["terme"] = json.loads(r.get("terme") or "[]")
        return rows

    def counts(self, minimum: int, warm: int) -> dict:
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).replace(microsecond=0).isoformat()
        row = self._one(
            "SELECT "
            "SUM(CASE WHEN telling>=? AND status!='verberg' THEN 1 ELSE 0 END) AS vondste, "
            "SUM(CASE WHEN telling>=? AND status!='verberg' THEN 1 ELSE 0 END) AS warm, "
            "SUM(CASE WHEN telling>=? AND status='nuut' THEN 1 ELSE 0 END) AS nuut, "
            "SUM(CASE WHEN status='gemerk' THEN 1 ELSE 0 END) AS gemerk, "
            "SUM(CASE WHEN telling>=? AND eerste_gesien>=? AND status!='verberg' THEN 1 ELSE 0 END) AS vandag, "
            "COUNT(*) AS gesien FROM items",
            (minimum, warm, minimum, minimum, since),
        ) or {}
        return {k: (v or 0) for k, v in row.items()}

    def needs_image(self, minimum: int, limit: int = 20) -> list[dict]:
        """Vondste sonder foto waarvoor ons nog nie gesoek het nie (eers dié wat nog gestuur moet word)."""
        return self._all(
            "SELECT sleutel, url, telling FROM items WHERE telling >= ? AND COALESCE(beeld, '') = '' "
            "AND COALESCE(beeld_gesoek, 0) = 0 AND status != 'verberg' "
            "ORDER BY gestuur ASC, telling DESC, eerste_gesien DESC LIMIT ?",
            (minimum, limit),
        )

    def set_image(self, key: str, url: str) -> None:
        self._exec("UPDATE items SET beeld = ?, beeld_gesoek = 1 WHERE sleutel = ?", (url or "", key))

    def set_status(self, key: str, status: str) -> None:
        self._exec("UPDATE items SET status=? WHERE sleutel=?", (status, key))

    def mark_all_read(self) -> None:
        self._exec("UPDATE items SET status='gesien' WHERE status='nuut'")

    def pending_alerts(self, threshold: int) -> list[dict]:
        rows = self._all(
            "SELECT * FROM items WHERE telling>=? AND gestuur=0 AND basislyn=0 AND status!='verberg' "
            "ORDER BY telling DESC, eerste_gesien DESC",
            (threshold,),
        )
        for r in rows:
            r["onderwerpe"] = json.loads(r.get("onderwerpe") or "[]")
            r["terme"] = json.loads(r.get("terme") or "[]")
        return rows

    def mark_sent(self, keys: list[str]) -> None:
        with self._lock:
            self._conn.executemany("UPDATE items SET gestuur=1 WHERE sleutel=?", [(k,) for k in keys])
            self._conn.commit()

    def prune(self, days_unmatched: int = 120) -> None:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days_unmatched)).replace(microsecond=0).isoformat()
        self._exec("DELETE FROM items WHERE telling=0 AND laaste_gesien < ?", (cutoff,))

    # ---------- basislyn ----------
    def baseline_done(self, code: str) -> bool:
        return self._one("SELECT 1 AS x FROM basislyn WHERE kode=?", (code,)) is not None

    def set_baseline(self, code: str) -> None:
        self._exec("INSERT OR IGNORE INTO basislyn(kode, tyd) VALUES(?,?)", (code, now_iso()))

    # ---------- bron-gesondheid ----------
    def source_status(self, bron_id: str) -> dict:
        row = self._one("SELECT * FROM bron_status WHERE bron_id=?", (bron_id,))
        if row:
            return row
        self._exec("INSERT OR IGNORE INTO bron_status(bron_id) VALUES(?)", (bron_id,))
        return self._one("SELECT * FROM bron_status WHERE bron_id=?", (bron_id,))

    def all_source_status(self) -> dict[str, dict]:
        return {r["bron_id"]: r for r in self._all("SELECT * FROM bron_status")}

    def update_source_status(self, bron_id: str, **fields) -> None:
        self.source_status(bron_id)
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE bron_status SET {cols} WHERE bron_id=?", (*fields.values(), bron_id))

    def source_find_counts(self, minimum: int) -> dict[str, int]:
        rows = self._all("SELECT bron_id, COUNT(*) AS n FROM items WHERE telling>=? GROUP BY bron_id", (minimum,))
        return {r["bron_id"]: r["n"] for r in rows}

    # ---------- ontdekking ----------
    def discover(self, domein: str, url: str, titel: str) -> None:
        self._exec(
            "INSERT INTO ontdek(domein, voorbeeld_url, voorbeeld_titel, aantal, eerste_gesien) VALUES(?,?,?,1,?) "
            "ON CONFLICT(domein) DO UPDATE SET aantal=aantal+1, voorbeeld_url=excluded.voorbeeld_url, "
            "voorbeeld_titel=excluded.voorbeeld_titel",
            (domein, url, titel[:300], now_iso()),
        )

    def discovered(self) -> list[dict]:
        return self._all("SELECT * FROM ontdek WHERE status='nuut' ORDER BY aantal DESC, eerste_gesien DESC LIMIT 30")

    def set_discovered_status(self, domein: str, status: str) -> None:
        self._exec("UPDATE ontdek SET status=? WHERE domein=?", (status, domein))
