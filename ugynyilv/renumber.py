#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Karbantartó eszköz: egy megadott év ügyszámainak újrászámozása a
megbízás dátuma szerint. Nem része a grafikus felületnek – csak
szándékosan, a parancssorból futtatható.

Az újrászámozás az adott év összes ügyét (a Lomtárban lévőket is) a
megbízás dátuma szerint rendben 1-től folyamatosan számozza újra; más
évek ügyeit nem érinti, és az ügyszám év komponense nem változik.

Használat:
    python3 renumber.py 2025                # előnézet: kilistázza a változásokat
    python3 renumber.py 2025 --yes          # végrehajtás, előtte automatikus mentés
    python3 renumber.py 2025 --db UTAUTVONAL # másik adatbázison (pl. másolaton)
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import DB_PATH, CaseRepository, connect


def print_changes(terv):
    """Kilistázza az újrászámozás változásait (csak az eltérőket)."""
    valtozasok = [t for t in terv if t[2] != t[3]]
    if not valtozasok:
        print("Az ügyszámok már a megbízás dátumának sorrendjében vannak.")
        return
    print(f"{len(valtozasok)} ügy sorszáma változik:\n")
    print(f"{'Ügyszám (régi → új)':<22}{'Megbízás dátuma':<17}Ügyfelek")
    for _id, ev, regi, uj, datum, ugyfelek in valtozasok:
        cim = f"{ev}/{regi} → {ev}/{uj}"
        print(f"{cim:<22}{datum:<17}{ugyfelek}")


def main():
    parser = argparse.ArgumentParser(
        description="Egy megadott év ügyszámainak újrászámozása a megbízás"
                    " dátuma szerint.")
    parser.add_argument("ev", type=int,
                        help="az újrászámozandó év, pl. 2025")
    parser.add_argument("--db", default=DB_PATH,
                        help="adatbázisfájl (alapértelmezés a szokásos ugyek.db)")
    parser.add_argument("--yes", action="store_true",
                        help="végrehajtja az újrászámozást"
                             " (előtte automatikus mentést készít)")
    args = parser.parse_args()
    if not os.path.exists(args.db):
        raise SystemExit(f"Hiba: nem létező adatbázis: {args.db}")

    conn = connect(args.db)
    try:
        repo = CaseRepository(conn)
        try:
            terv = repo.renumber_plan(args.ev)
            if not terv:
                raise SystemExit(f"Nincs ügy a(z) {args.ev}. évben.")
            if not args.yes:
                print("Előnézet (nincs módosítás)."
                      " A végrehajtáshoz futtassa --yes kapcsolóval.\n")
                print_changes(terv)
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
                    "az újrászámozás elmaradt.")
            terv = repo.renumber_cases(args.ev)
            print(f"Mentés: {mentes}")
            print_changes(terv)
        except ValueError as exc:
            raise SystemExit(f"Hiba: {exc}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
