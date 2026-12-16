"""Begin Erfenis-Radar.

  python -m radar                 Begin die radar + kontrolepaneel (maak blaaier oop)
  python -m radar skandeer        Een skandering en klaar (vir wolk/GitHub Actions)
  python -m radar toets URL       Kyk wat die radar op 'n bladsy sien en hoe dit punte gee
"""

from __future__ import annotations

import argparse
import logging
import socket
import sys
import threading
import time
import webbrowser

from . import __version__, config
from .bronne import get_source, outo
from .db import Database
from .fetch import Fetcher
from .matcher import Matcher
from .scanner import Scanner, start_background


def _db() -> Database:
    return Database(config.data_dir() / "radar.db")


def _port_busy(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def cmd_begin(args) -> int:
    from .telegram_bot import start_bot
    from .web.server import ServerManager

    settings = config.load("instellings")
    port = int(args.poort or settings.get("poort", 8765))
    url = f"http://localhost:{port}"
    if _port_busy(port):
        print(f"Erfenis-Radar loop reeds. Maak {url} oop.")
        if not args.geen_blaaier:
            webbrowser.open(url)
        return 0
    db = _db()
    scanner = Scanner(db)
    manager = ServerManager(db, scanner, port)
    foon_aan = bool((settings.get("foon") or {}).get("aktief"))
    host = manager.start(lan=foon_aan)
    start_background(scanner)
    bot = start_bot(manager.app)
    print("=" * 60)
    print(f"  🪰 Erfenis-Radar {__version__} is aan diens")
    print(f"  Kontrolepaneel: {url}")
    if host == "0.0.0.0":
        from . import foon
        print(f"  iPhone (selfde Wi-Fi): http://{foon.lan_ip()}:{port}  (PIN in Instellings)")
    print(f"  Data: {config.data_dir()}")
    print("  Los hierdie venster oop. Druk Ctrl+C om te stop.")
    print("=" * 60)
    if not args.geen_blaaier:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nRadar gestop. Totsiens!")
        scanner.stop_event.set()
        scanner.wake_event.set()
        bot.stop_event.set()
        manager.stop()
    return 0


def cmd_skandeer(args) -> int:
    db = _db()
    scanner = Scanner(db)
    results = scanner.scan(force=not args.net_wat_moet)
    scanner.baseline_summary()
    width = max([len(r["bron"]) for r in results] + [10])
    for r in results:
        status = f"FOUT: {r['fout']}" if r["fout"] else f"{r['items']} items, {r['nuut']} nuut, {r['vondste']} nuwe vondste"
        print(f"{r['bron']:<{width}}  {status}")
    minimum, _, warm = scanner.thresholds()
    counts = db.counts(minimum, warm)
    print(f"\nTotaal vondste: {counts['vondste']} ({counts['warm']} warm, {counts['vandag']} in 24 uur)")
    return 0


def cmd_toets(args) -> int:
    fetcher = Fetcher(delay=1)
    found = outo.detect(fetcher, args.url)
    print(f"Tipe: {found['tipe']} — {found.get('nota', '')}")
    bron = {"id": "toets", "naam": "toets", "url": found["url"], "tipe": found["tipe"]}
    if found.get("_woo_endpoint"):
        bron["_woo_endpoint"] = found["_woo_endpoint"]
    items = get_source(found["tipe"])(fetcher, bron, args.soek)
    matcher = Matcher(config.load("soeklys"))
    scored = []
    for it in items:
        res = matcher.score(it.get("titel", ""), it.get("teks", ""))
        scored.append((res.telling if res else 0, it, res))
    scored.sort(key=lambda x: x[0], reverse=True)
    print(f"{len(items)} items gevind. Top 25:")
    for tel, it, res in scored[:25]:
        terms = ", ".join(res.terme[:5]) if res else ""
        print(f"  [{tel:>2}] {it.get('titel', '')[:90]}  {it.get('prys', '')}  {terms}")
    return 0


def main(argv=None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="radar", description="Erfenis-Radar")
    sub = parser.add_subparsers(dest="cmd")
    p_begin = sub.add_parser("begin", help="Begin radar + kontrolepaneel (verstek)")
    p_begin.add_argument("--poort", type=int)
    p_begin.add_argument("--geen-blaaier", action="store_true")
    p_scan = sub.add_parser("skandeer", help="Een skandering (vir wolk)")
    p_scan.add_argument("--net-wat-moet", action="store_true", help="Net bronne wie se interval verby is")
    p_test = sub.add_parser("toets", help="Toets een webadres")
    p_test.add_argument("url")
    p_test.add_argument("--soek", default=None, help="Soekterm vir adresse met {q}")
    sub.add_parser("weergawe")
    args = parser.parse_args(argv)
    if args.cmd in (None, "begin"):
        if args.cmd is None:
            args.poort, args.geen_blaaier = None, False
        return cmd_begin(args)
    if args.cmd == "skandeer":
        return cmd_skandeer(args)
    if args.cmd == "toets":
        return cmd_toets(args)
    print(__version__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
