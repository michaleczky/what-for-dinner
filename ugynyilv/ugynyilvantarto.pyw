#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ügyvédi iroda ügynyilvántartó alkalmazás – belépési pont.

Stdlib alapú (tkinter + sqlite3), külső csomag nem szükséges hozzá.
Az adatokat az alkalmazás könyvtárában ugyek.db fájlban tárolja.

Ügyszám: <év>/<sorszám> alakban, évenként újrainduló folyamatos sorszámozással
(2025/1, 2025/2, ...). Az ügyszám az első mentéskor kerül kiosztásra a
megbízás dátumának éve alapján, utána nem változik.

Fájlszerkezet:
    ugynyilvantarto.pyw – belépési pont
    app.py             – CaseManagerApp (főablak, eseménykezelés)
    gui.py             – GUI-osztályok (lista, adatlap, ügyfélszerkesztő)
    style.py           – megjelenés (ttk stílusok, színpaletta)
    reporting.py       – nyomtatható jelentések (HTML → böngésző)
    database.py        – adatréteg (séma + CaseRepository, minden SQL)
    renumber.py        – karbantartó: ügyszámok újrászámozása (csak parancssorból)
    move_case.py       – karbantartó: ügy áthelyezése másik évbe (csak parancssorból)
"""

try:
    import tkinter  # noqa: F401  # korán importoljuk az érthető hibaüzenetért
except ModuleNotFoundError as exc:
    if exc.name in ("_tkinter", "tkinter"):
        raise SystemExit(
            "Hiba: a Python nem tartalmazza a Tk (tkinter) modult.\n"
            "Megoldasok:\n"
            "  - rendszer Pythonnal futtassa:  /usr/bin/python3 "
            "ugynyilvantarto.pyw\n"
            "  - vagy telepitse:  brew install python-tk@3.14"
        ) from exc
    raise

from app import CaseManagerApp
from database import CaseRepository, connect


def main():
    conn = connect()
    try:
        app = CaseManagerApp(CaseRepository(conn))
        app.mainloop()
    finally:
        conn.close()


if __name__ == "__main__":
    main()
