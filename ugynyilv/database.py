#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adatréteg: adatbázis-séma és az ügyek perzisztenciája.

Minden SQL-kód ebbe a modulba kerül; a GUI réteg kizárólag a
CaseRepository metódusain keresztül éri el az adatokat.
"""

import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ugyek.db")

DATE_FORMATS = ["%Y-%m-%d", "%Y.%m.%d", "%Y.%m.%d.", "%Y%m%d"]

# Újrászámozáskor ideiglenesen ennyivel toljuk el a meglévő
# sorszámokat, hogy a UNIQUE(ev, sorszam) kényszer a két lépés
# között se sérüljön.
RENUMBER_OFFSET = 1_000_000


def parse_date(text):
    """Dátum szövegből; elfogadott formátumok: 2025-03-15, 2025.03.15,
    2025.03.15. és 20250315. Hibás input esetén None."""
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


# Ékezet nélküli kisbetűs alakra fordítás a kereséshez, így a
# "kovacs" töredék a "Kovács" nevet is megtalálja.
_ACCENT_FOLD = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ",
                            "aeiooouuuAEIOOOUUU")


def fold_text(text):
    """Szöveg ékezet nélküli, kisbetűs alakja."""
    return text.translate(_ACCENT_FOLD).casefold()


def connect(path=None):
    """Megnyitja (és szükség esetén létrehozza) az adatbázist."""
    conn = sqlite3.connect(path or DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    _create_schema(conn)
    return conn


def _create_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ugy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ev INTEGER NOT NULL,
            sorszam INTEGER NOT NULL,
            megbizas_datum TEXT NOT NULL,
            kockazat TEXT NOT NULL DEFAULT '',
            perszam TEXT NOT NULL DEFAULT '',
            megjegyzes TEXT NOT NULL DEFAULT '',
            ugytipus TEXT NOT NULL DEFAULT '',
            jogugylet_biztonsag_ell INTEGER NOT NULL DEFAULT 0,
            tenyleges_tulajdonos TEXT NOT NULL DEFAULT 'ugyanaz',
            kkozszereplo TEXT NOT NULL DEFAULT 'nem',
            torolve INTEGER NOT NULL DEFAULT 0,
            torles_datuma TEXT,
            UNIQUE (ev, sorszam)
        )""")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ugyfel (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ugy_id INTEGER NOT NULL REFERENCES ugy(id) ON DELETE CASCADE,
            nev TEXT NOT NULL
        )""")
    # Evi sorszamlap: a kiosztott sorszam torles utan sem kerul
    # ujra kiosztasra.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS evi_sorszamlap (
            ev INTEGER PRIMARY KEY,
            utolso INTEGER NOT NULL
        )""")
    # Migracio: a regebbi adatbazisokban hianyzo oszlopok potolasa.
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(ugy)")}
    if "ugytipus" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN ugytipus TEXT NOT NULL"
                     " DEFAULT ''")
    if "jogugylet_biztonsag_ell" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN jogugylet_biztonsag_ell"
                     " INTEGER NOT NULL DEFAULT 0")
    if "tenyleges_tulajdonos" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN tenyleges_tulajdonos"
                     " TEXT NOT NULL DEFAULT 'ugyanaz'")
    if "kkozszereplo" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN kkozszereplo"
                     " TEXT NOT NULL DEFAULT 'nem'")
    if "irattar_hely" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN irattar_hely"
                     " TEXT NOT NULL DEFAULT ''")
    if "torolve" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN torolve"
                     " INTEGER NOT NULL DEFAULT 0")
    if "torles_datuma" not in columns:
        conn.execute("ALTER TABLE ugy ADD COLUMN torles_datuma TEXT")
    conn.commit()


class CaseRepository:
    """Az ügyek és ügyfelek összes adatbázis-művelete."""

    def __init__(self, conn):
        self.conn = conn

    def list_cases(self, ev=None, keres=None):
        """Az aktív ügyek, újabb évtől felfelé.

        ev: csak ezt az évet listázza (None = minden év).
        keres: részletszöveg, amit az ügyfelek nevében, a megjegyzésben
            és a perszámokban keres (None = nincs keresés). A keresés
            ékezet- és kis/nagybetű-mentes: a "kovacs" megtalálja a
            "Kovács" nevet.
        """
        where = ["u.torolve = 0"]
        params = {}
        if ev is not None:
            where.append("u.ev = :ev")
            params["ev"] = ev
        rows = self.conn.execute(f"""
            SELECT u.id, u.ev, u.sorszam, u.megbizas_datum, u.kockazat,
                   u.ugytipus, u.jogugylet_biztonsag_ell AS jub,
                   u.perszam, u.megjegyzes, u.irattar_hely,
                   (SELECT GROUP_CONCAT(nev, '; ')
                      FROM ugyfel WHERE ugy_id = u.id ORDER BY nev
                  ) AS ugyfelek
            FROM ugy u
            WHERE {' AND '.join(where)}
            ORDER BY u.ev DESC, u.sorszam DESC
        """, params).fetchall()
        if keres:
            res = fold_text(keres)
            rows = [r for r in rows
                    if res in fold_text(r["perszam"])
                    or res in fold_text(r["megjegyzes"])
                    or res in fold_text(r["ugyfelek"])]
        return rows

    def list_client_names(self):
        """Az ismert ügyfélnevek ábécérendben, duplikátumok nélkül.

        A Lomtárban lévő ügyek ügyfeleit is tartalmazza: a törlés az
        ügyet érinti, nem az ügyfelet.
        """
        return [r["nev"] for r in self.conn.execute(
            "SELECT DISTINCT nev FROM ugyfel ORDER BY nev")]

    def list_ugytipusok(self):
        """A rögzített ügytípusok ábécérendben, duplikátumok nélkül.

        Az üres ügytípust nem javasoljuk, a Lomtárban lévő ügyek
        típusait is tartalmazza.
        """
        return [r["ugytipus"] for r in self.conn.execute(
            "SELECT DISTINCT ugytipus FROM ugy"
            " WHERE ugytipus != '' ORDER BY ugytipus")]

    def list_years(self):
        """Az adatbázisban szereplő évek, csökkenő sorrendben."""
        return [r["ev"] for r in self.conn.execute(
            "SELECT DISTINCT ev FROM ugy ORDER BY ev DESC")]

    def list_deleted(self):
        """A logikailag törölt ügyek, legutóbb törölttől lefelé."""
        return self.conn.execute("""
            SELECT u.id, u.ev, u.sorszam, u.torles_datuma,
                   (SELECT GROUP_CONCAT(nev, '; ')
                      FROM ugyfel WHERE ugy_id = u.id ORDER BY nev
                  ) AS ugyfelek
            FROM ugy u
            WHERE u.torolve = 1
            ORDER BY u.torles_datuma DESC, u.ev DESC, u.sorszam DESC
        """).fetchall()

    def get_case(self, case_id):
        """Visszaadja az ügy sorát és az ügyfélnév-listáját."""
        row = self.conn.execute(
            "SELECT ev, sorszam, megbizas_datum, kockazat, perszam,"
            " megjegyzes, ugytipus, jogugylet_biztonsag_ell AS jub,"
            " tenyleges_tulajdonos, kkozszereplo, irattar_hely"
            " FROM ugy WHERE id = ?", (case_id,)).fetchone()
        clients = [r["nev"] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ? ORDER BY nev",
            (case_id,))]
        return row, clients

    def peek_next_case_number(self, ev):
        """A következő kiosztandó sorszám az évben, a sorszámlap
        módosítása nélkül."""
        row = self.conn.execute("SELECT utolso FROM evi_sorszamlap"
                                " WHERE ev = ?", (ev,)).fetchone()
        return (row["utolso"] if row else 0) + 1

    def next_case_number(self, ev):
        """Kiszabja az adott év következő sorszámát a sorszamlap alapján."""
        sorszam = self.peek_next_case_number(ev)
        self.conn.execute(
            "INSERT INTO evi_sorszamlap (ev, utolso) VALUES (?, ?)"
            " ON CONFLICT(ev) DO UPDATE SET utolso = excluded.utolso",
            (ev, sorszam))
        return sorszam

    def find_case_id(self, ev, sorszam):
        """Az év/sorszám pároshoz tartozó ügyazonosító (None, ha nincs)."""
        row = self.conn.execute(
            "SELECT id FROM ugy WHERE ev = ? AND sorszam = ?",
            (ev, sorszam)).fetchone()
        return row["id"] if row else None

    def save_case(self, case_id, data):
        """Új ügy beszúrása vagy meglévő frissítése egy tranzakcióban.

        data: {"datum": date, "clients": [str], "kockazat": str,
               "perszam": str, "megjegyzes": str, "ugytipus": str,
               "jub": bool, "tenyleges_tulajdonos": str,
               "kkozszereplo": str, "irattar_hely": str}
        Új ügynél (case_id None) a sorszámot a datum éve alapján osztja ki.
        Visszaadja az ügy azonosítóját.
        """
        jub = int(data["jub"])
        tulajdonos = data["tenyleges_tulajdonos"]
        kkozszereplo = data["kkozszereplo"]
        irattar_hely = data.get("irattar_hely", "")
        try:
            if case_id is None:
                ev = data["datum"].year
                sorszam = self.next_case_number(ev)
                cur = self.conn.execute(
                    "INSERT INTO ugy (ev, sorszam, megbizas_datum, kockazat,"
                    " perszam, megjegyzes, ugytipus,"
                    " jogugylet_biztonsag_ell, tenyleges_tulajdonos,"
                    " kkozszereplo, irattar_hely)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (ev, sorszam, data["datum"].isoformat(),
                     data["kockazat"], data["perszam"], data["megjegyzes"],
                     data["ugytipus"], jub, tulajdonos, kkozszereplo,
                     irattar_hely))
                case_id = cur.lastrowid
            else:
                self.conn.execute(
                    "UPDATE ugy SET megbizas_datum = ?, kockazat = ?,"
                    " perszam = ?, megjegyzes = ?, ugytipus = ?,"
                    " jogugylet_biztonsag_ell = ?, tenyleges_tulajdonos = ?,"
                    " kkozszereplo = ?, irattar_hely = ? WHERE id = ?",
                    (data["datum"].isoformat(), data["kockazat"],
                     data["perszam"], data["megjegyzes"], data["ugytipus"],
                     jub, tulajdonos, kkozszereplo, irattar_hely, case_id))
                self.conn.execute("DELETE FROM ugyfel WHERE ugy_id = ?",
                                  (case_id,))
            self.conn.executemany(
                "INSERT INTO ugyfel (ugy_id, nev) VALUES (?, ?)",
                [(case_id, nev) for nev in data["clients"]])
            self.conn.commit()
        except sqlite3.Error:
            self.conn.rollback()
            raise
        return case_id

    def delete_case(self, case_id):
        """Logikai törlés: az ügy a Lomtárból visszaállítható."""
        self.conn.execute(
            "UPDATE ugy SET torolve = 1, torles_datuma = ? WHERE id = ?",
            (datetime.now().isoformat(sep=" ", timespec="seconds"),
             case_id))
        self.conn.commit()

    def restore_case(self, case_id):
        """Visszaállítja a logikailag törölt ügyet az eredeti ügyszámával."""
        self.conn.execute(
            "UPDATE ugy SET torolve = 0, torles_datuma = NULL"
            " WHERE id = ?", (case_id,))
        self.conn.commit()

    # --------------------------------------------------------- karbantartás

    def renumber_plan(self, ev):
        """A megadott év újrászámozási terve, adatváltozás nélkül.

        Az év összes ügyét (a Lomtárban lévőket is) a megbízás dátuma
        szerint rendezetten (azonos dátumnál a jelenlegi sorszám dönt)
        1-től folyamatos sorszámra tervezi átszámozni. A visszaadott
        sorok: (id, ev, regi, uj, megbizas_datum, ugyfelek); ügy
        nélküli évnél üres lista.
        """
        rows = self.conn.execute("""
            SELECT u.id, u.ev, u.sorszam, u.megbizas_datum,
                   (SELECT GROUP_CONCAT(nev, '; ')
                      FROM ugyfel WHERE ugy_id = u.id ORDER BY nev
                  ) AS ugyfelek
            FROM ugy u
            WHERE u.ev = ?
            ORDER BY u.sorszam
        """, (ev,)).fetchall()
        ertelmezett = []
        for row in rows:
            datum = parse_date(row["megbizas_datum"])
            if datum is None:
                raise ValueError(
                    f"Értelmezhetetlen megbízás dátuma a(z) "
                    f"{row['ev']}/{row['sorszam']} számú ügynél: "
                    f"{row['megbizas_datum']!r}")
            ertelmezett.append((datum, row))
        terv = []
        rendezve = sorted(ertelmezett,
                          key=lambda t: (t[0], t[1]["sorszam"]))
        for uj, (datum, row) in enumerate(rendezve, start=1):
            terv.append((row["id"], row["ev"], row["sorszam"], uj,
                         row["megbizas_datum"], row["ugyfelek"] or ""))
        return terv

    def renumber_cases(self, ev):
        """Végrehajtja a megadott év újrászámozását egy tranzakcióban.

        A tervet frissen számolja ki, és a renumber_plan() formátumú
        sorokat adja vissza. Csak az adott év ügyeit érinti, és az év
        evi_sorszamlapját szinkronizálja, így a következő új ügy
        sorszáma az újrászámolt legnagyobb sorszám után folytatódik.
        """
        terv = self.renumber_plan(ev)
        if not terv:
            return terv
        try:
            # Kétlépéses frissítés: a UNIQUE(ev, sorszam) miatt előbb
            # minden sorszámot félretolunk, és csak utána írjuk a
            # végleges értékeket.
            self.conn.execute(
                "UPDATE ugy SET sorszam = sorszam + ? WHERE ev = ?",
                (RENUMBER_OFFSET, ev))
            for id_, _ev, _regi, uj, _datum, _ugyfelek in terv:
                self.conn.execute(
                    "UPDATE ugy SET sorszam = ? WHERE id = ?", (uj, id_))
            utolso = max(t[3] for t in terv)
            self.conn.execute(
                "INSERT INTO evi_sorszamlap (ev, utolso) VALUES (?, ?)"
                " ON CONFLICT(ev) DO UPDATE SET utolso = excluded.utolso",
                (ev, utolso))
            self.conn.commit()
        except sqlite3.Error:
            self.conn.rollback()
            raise
        return terv

    def move_case(self, case_id, datum):
        """Áthelyezi az ügyet a dátum évébe, a céltév következő szabad
        sorszámára.

        A megbízás dátuma a megadottra módosul, az ügyszám éve és
        sorszáma a céltévben változik; a régi sorszám többé nem kerül
        kiosztásra. Az ügy többi adata nem változik. Ugyanabba az évbe
        áthelyezni nem lehet (a dátum éven belüli javítása mentéssel
        történik). Visszaadja az új (ev, sorszam) párt.
        """
        row = self.conn.execute(
            "SELECT ev, sorszam FROM ugy WHERE id = ?", (case_id,)).fetchone()
        if row is None:
            raise ValueError(f"Nincs {case_id} azonosítójú ügy.")
        if row["ev"] == datum.year:
            raise ValueError(
                f"A(z) {row['ev']}/{row['sorszam']} ügy már"
                f" {datum.year}-ben van; a dátum mentéssel módosítható.")
        try:
            uj_ev = datum.year
            sorszam = self.next_case_number(uj_ev)
            self.conn.execute(
                "UPDATE ugy SET ev = ?, sorszam = ?, megbizas_datum = ?"
                " WHERE id = ?",
                (uj_ev, sorszam, datum.isoformat(), case_id))
            self.conn.commit()
        except sqlite3.Error:
            self.conn.rollback()
            raise
        return uj_ev, sorszam

    def change_case_number(self, case_id, uj_sorszam):
        """Az ügy sorszámának javítása, az év változatlanul hagyva.

        Az új sorszám csak akkor fogadható el, ha az évben szabad: a
        Lomtárban lévő ügyek sorszámai is foglaltak, mert a
        UNIQUE(ev, sorszam) kényszer miatt a visszaállításuk ütközne.
        Sikeres javítás után az év evi_sorszamlapját újraszámítja: a
        soron következő kiadható sorszám az évben lévő (a Lomtárban
        lévőket is tartalmazó) legnagyobb sorszám után következik.
        Visszaadja az új (ev, sorszam) párt.
        """
        row = self.conn.execute(
            "SELECT ev, sorszam FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        if row is None:
            raise ValueError(f"Nincs {case_id} azonosítójú ügy.")
        if isinstance(uj_sorszam, bool) or not isinstance(uj_sorszam, int) \
                or uj_sorszam < 1:
            raise ValueError("Az ügyszám pozitív egész szám lehet.")
        if uj_sorszam == row["sorszam"]:
            raise ValueError("Az új ügyszám egyezik a jelenlegivel.")
        foglalo = self.conn.execute(
            "SELECT torolve FROM ugy WHERE ev = ? AND sorszam = ?",
            (row["ev"], uj_sorszam)).fetchone()
        if foglalo is not None:
            hol = ("a Lomtárban lévő ügy" if foglalo["torolve"]
                   else "másik ügy")
            raise ValueError(f"A(z) {row['ev']}/{uj_sorszam} ügyszám már"
                             f" foglalt ({hol}).")
        try:
            self.conn.execute(
                "UPDATE ugy SET sorszam = ? WHERE id = ?",
                (uj_sorszam, case_id))
            utolso = self.conn.execute(
                "SELECT COALESCE(MAX(sorszam), 0) AS utolso FROM ugy"
                " WHERE ev = ?", (row["ev"],)).fetchone()["utolso"]
            self.conn.execute(
                "INSERT INTO evi_sorszamlap (ev, utolso) VALUES (?, ?)"
                " ON CONFLICT(ev) DO UPDATE SET utolso = excluded.utolso",
                (row["ev"], utolso))
            self.conn.commit()
        except sqlite3.Error:
            self.conn.rollback()
            raise
        return row["ev"], uj_sorszam

    def backup_to(self, path):
        """Az adatbázis teljes, konzisztens másolatát írja a fájlba."""
        dest = sqlite3.connect(path)
        try:
            self.conn.backup(dest)
        finally:
            dest.close()
