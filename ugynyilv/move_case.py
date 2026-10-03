#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Karbantartó eszköz: egy ügy áthelyezése másik évbe új megbízási
dátummal. Nem része a grafikus felületnek – csak szándékosan, a
parancssorból futtatható. A futtatás előtt zárja be az alkalmazást.

Az ügy megbízás dátuma a megadott dátumra módosul, az ügyszáma a
céltév következő szabad számára vált; a régi sorszám többé nem kerül
kiosztásra. Az éven belüli sorrendet utána a renumber.py tudja
rendezni.

Használat:
    python3 move_case.py 2025/3 2026-01-15            # előnézet
    python3 move_case.py 2025/3 2026-01-15 --yes       # végrehajtás, előtte mentés
    python3 move_case.py 2025/3 2026.01.15 --db UTVONAL --yes
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import DB_PATH, CaseRepository, connect, parse_date


def parse_ugyszam(szoveg):
    """„év/sorszám" alakú ügyszám (ev, sorszam) párrá."""
    ev, _, sorszam = szoveg.partition("/")
    try:
        return int(ev), int(sorszam)
    except ValueError:
        raise SystemExit(f"Hibás ügyszám: {szoveg!r} (várt alak: 2025/3)")


def main():
    parser = argparse.ArgumentParser(
        description="Egy ügy áthelyezése másik évbe új megbízási dátummal,"
                    " a céltév következő szabad sorszámára.")
    parser.add_argument("ugyszam", help="az ügy ügyszáma, pl. 2025/3")
    parser.add_argument("datum",
                        help="új megbízási dátum, pl. 2026-01-15")
    parser.add_argument("--db", default=DB_PATH,
                        help="adatbázisfájl (alapértelmezés a szokásos ugyek.db)")
    parser.add_argument("--yes", action="store_true",
                        help="végrehajtja az áthelyezést"
                             " (előtte automatikus mentést készít)")
    args = parser.parse_args()
    if not os.path.exists(args.db):
        raise SystemExit(f"Hiba: nem létező adatbázis: {args.db}")
    ev, sorszam = parse_ugyszam(args.ugyszam)
    datum = parse_date(args.datum)
    if datum is None:
        raise SystemExit(
            f"Hibás dátum: {args.datum!r}"
            " (elfogadott: 2026-01-15, 2026.01.15, 2026/01/15)")

    conn = connect(args.db)
    try:
        repo = CaseRepository(conn)
        case_id = repo.find_case_id(ev, sorszam)
        if case_id is None:
            raise SystemExit(f"Hiba: nincs {ev}/{sorszam} számú ügy.")
        if datum.year == ev:
            raise SystemExit(
                f"Hiba: a(z) {ev}/{sorszam} ügy már {ev}-ben van;"
                " a dátum éven belüli módosítása mentéssel történik.")
        uj_sorszam = repo.peek_next_case_number(datum.year)
        print(f"{ev}/{sorszam} → {datum.year}/{uj_sorszam}"
              f" (megbízás dátuma: {datum.isoformat()})")
        if not args.yes:
            print("Előnézet (nincs módosítás)."
                  " A végrehajtáshoz futtassa --yes kapcsolóval.")
            return
        # Végrehajtás előtt mentést készítünk.
        mentes = os.path.join(
            os.path.dirname(os.path.abspath(args.db)),
            f"ugyek-backup-{datetime.now():%Y%m%d-%H%M%S}.db")
        try:
            repo.backup_to(mentes)
        except (sqlite3.Error, OSError) as exc:
            raise SystemExit(
                f"Hiba: nem sikerült a mentés ({exc}); "
                "az áthelyezés elmaradt.")
        try:
            uj_ev, uj_sorszam = repo.move_case(case_id, datum)
        except ValueError as exc:
            raise SystemExit(f"Hiba: {exc}")
        print(f"Mentés: {mentes}")
        print(f"Kész: az ügy új ügyszáma {uj_ev}/{uj_sorszam}.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
