"""Instellings, soeklys en bronne: gelees uit JSON-lêers in die data-gids.

Die program dra verstek-lêers saam (radar/verstek). By die eerste begin word hulle
na die data-gids gekopieer sodat die gebruiker dit kan verander. Wanneer 'n nuwer
weergawe van die program nuwe onderwerpe of bronne bevat, word dit outomaties by die
gebruiker se lêers gevoeg (behalwe dié wat die gebruiker doelbewus verwyder het).
"""

from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
ROOT_DIR = PKG_DIR.parent
DEFAULTS_DIR = PKG_DIR / "verstek"

FILES = {
    "soeklys": "soeklys.json",
    "bronne": "bronne.json",
    "instellings": "instellings.json",
}

# Lyste waarvan elke element 'n stabiele "id" het en wat met nuwe verstekke saamgevoeg word.
MERGE_LISTS = {"soeklys": "onderwerpe", "bronne": "bronne"}

_lock = threading.RLock()


def data_dir() -> Path:
    path = Path(os.environ.get("RADAR_DATA") or (ROOT_DIR / "data"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def defaults(name: str) -> dict:
    return _read_json(DEFAULTS_DIR / FILES[name])


def _merge_defaults(name: str, user: dict, dflt: dict) -> bool:
    """Voeg nuwe verstek-sleutels/-elemente by. Gee True terug as iets verander het."""
    changed = False
    for key, value in dflt.items():
        if key not in user:
            user[key] = copy.deepcopy(value)
            changed = True
        elif isinstance(value, dict) and isinstance(user[key], dict):
            for sub_key, sub_val in value.items():
                if sub_key not in user[key]:
                    user[key][sub_key] = copy.deepcopy(sub_val)
                    changed = True
    list_key = MERGE_LISTS.get(name)
    if list_key:
        removed = set(user.get("verwyder", []))
        have = {item.get("id") for item in user.get(list_key, [])}
        for item in dflt.get(list_key, []):
            if item.get("id") not in have and item.get("id") not in removed:
                user.setdefault(list_key, []).append(copy.deepcopy(item))
                changed = True
    return changed


def load(name: str) -> dict:
    with _lock:
        path = data_dir() / FILES[name]
        dflt = defaults(name)
        if not path.exists():
            data = copy.deepcopy(dflt)
            _write_json(path, data)
        else:
            data = _read_json(path)
            if _merge_defaults(name, data, dflt):
                _write_json(path, data)
        if name == "instellings":
            _apply_env_overrides(data)
        return data


def save(name: str, data: dict) -> None:
    with _lock:
        path = data_dir() / FILES[name]
        if name == "instellings":
            data = {k: v for k, v in data.items() if not k.startswith("_")}
        _write_json(path, data)


def remove_item(name: str, item_id: str) -> None:
    """Verwyder 'n onderwerp/bron en onthou dit sodat 'n opdatering dit nie terugsit nie."""
    with _lock:
        data = load(name)
        list_key = MERGE_LISTS[name]
        data[list_key] = [i for i in data.get(list_key, []) if i.get("id") != item_id]
        removed = set(data.get("verwyder", []))
        removed.add(item_id)
        data["verwyder"] = sorted(removed)
        save(name, data)


def _apply_env_overrides(data: dict) -> None:
    """Vir wolk-modus (GitHub Actions): geheime kom uit omgewingsveranderlikes."""
    tg = data.setdefault("telegram", {})
    if os.environ.get("RADAR_TELEGRAM_TOKEN"):
        tg["token"] = os.environ["RADAR_TELEGRAM_TOKEN"]
        tg["aktief"] = True
    if os.environ.get("RADAR_TELEGRAM_CHAT"):
        tg["chat_id"] = os.environ["RADAR_TELEGRAM_CHAT"]
    mail = data.setdefault("epos", {})
    for env, key in (
        ("RADAR_EPOS_BEDIENER", "bediener"),
        ("RADAR_EPOS_POORT", "poort"),
        ("RADAR_EPOS_GEBRUIKER", "gebruiker"),
        ("RADAR_EPOS_WAGWOORD", "wagwoord"),
        ("RADAR_EPOS_AAN", "aan"),
    ):
        if os.environ.get(env):
            mail[key] = os.environ[env]
            mail["aktief"] = True
    if os.environ.get("RADAR_NTFY_ONDERWERP"):
        data.setdefault("ntfy", {}).update({"onderwerp": os.environ["RADAR_NTFY_ONDERWERP"], "aktief": True})
