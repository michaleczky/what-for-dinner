#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tesztek az ügynyilvántartó alkalmazáshoz.

Futtatás:
    /usr/bin/python3 -m unittest test_ugynyilvantarto -v

Az adatbázis-tesztek mindig lefutnak; a GUI-tesztek csak akkor, ha van
kijelző (DISPLAY) és elérhető a tkinter. A párbeszédablakokat (messagebox)
stub válaszokkal helyettesítjük, így a teszt nem blokkol.

Minden teszt ideiglenes adatbázist használ, a valós ugyek.db-t nem érinti.
"""

import os
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ugynyilvantarto as m  # noqa: E402


class TestCaseWithTempDb(unittest.TestCase):
    """Kozos segedek: ideiglenes adatbazis + tesztyugek felvetele."""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        m.DB_PATH = os.path.join(self._tmpdir.name, "test.db")
        self.conn = m.connect()

    def tearDown(self):
        self.conn.close()
        self._tmpdir.cleanup()

    def insert_case(self, ev, datum, kliensek, kockazat="", perszam="",
                    megjegyzes=""):
        """Ugy felvetele kozvetlenul az adatbazisba (ugyszamozassal)."""
        sorszam = m.next_case_number(self.conn, ev)
        cur = self.conn.execute(
            "INSERT INTO ugy (ev, sorszam, megbizas_datum, kockazat, perszam,"
            " megjegyzes) VALUES (?, ?, ?, ?, ?, ?)",
            (ev, sorszam, datum, kockazat, perszam, megjegyzes))
        case_id = cur.lastrowid
        self.conn.executemany(
            "INSERT INTO ugyfel (ugy_id, nev) VALUES (?, ?)",
            [(case_id, nev) for nev in kliensek])
        self.conn.commit()
        return case_id

    def clients_of(self, case_id):
        return sorted(r["nev"] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ?", (case_id,)))


class TestDatabase(TestCaseWithTempDb):
    """Adatbazis-es szamitasok, GUI nelkul."""

    def test_tablak_letrejonnek(self):
        tablak = {r["name"] for r in self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'")}
        self.assertTrue({"ugy", "ugyfel", "evi_sorszamlap"} <= tablak)

    def test_ugyszam_evenkent_ujrakezdodik(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2025, "2025-03-15", ["Beta"])
        self.insert_case(2026, "2026-01-05", ["Gamma"])
        ugyszamok = [f"{r['ev']}/{r['sorszam']}" for r in self.conn.execute(
            "SELECT ev, sorszam FROM ugy ORDER BY ev, sorszam")]
        self.assertEqual(ugyszamok, ["2025/1", "2025/2", "2026/1"])

    def test_torolt_sorszam_nem_ujrahasznosul(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2025, "2025-02-01", ["Beta"])
        self.conn.execute("DELETE FROM ugy WHERE id = ?", (case_id,))
        self.conn.commit()
        self.assertEqual(m.next_case_number(self.conn, 2025), 3)

    def test_parse_date_elfogadott_formatumok(self):
        self.assertEqual(m.parse_date("2025-03-15"), date(2025, 3, 15))
        self.assertEqual(m.parse_date("2025.03.15"), date(2025, 3, 15))
        self.assertEqual(m.parse_date("2025/3/15"), date(2025, 3, 15))
        self.assertEqual(m.parse_date("  2025.3.15  "), date(2025, 3, 15))

    def test_parse_date_hibas_input(self):
        for hibas in ("", "15.03.2025", "2025-13-01", "meg Egy hét"):
            self.assertIsNone(m.parse_date(hibas), repr(hibas))

    def test_ugyfel_torlodik_az_uggyel(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa", "Beta"])
        self.conn.execute("DELETE FROM ugy WHERE id = ?", (case_id,))
        self.conn.commit()
        self.assertEqual(self.clients_of(case_id), [])


def gui_available():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(gui_available(), "kijelzo (DISPLAY) es tkinter szukseges")
class TestGui(TestCaseWithTempDb):
    """GUI-viselkedes: lista, ugyvaltas, figyelmeztetesek.

    A messagebox-hivasokat stub-bal valtjuk ki, a valaszokat a
    `self.valasz` fuggveny adja meg.
    """

    VALTAS_MEGSE = None   # "Megse" gomb
    VALTAS_NEM = False    # "Nem" (eldob) gomb
    VALTAS_IGEN = True    # "Igen" (mentes) gomb

    def setUp(self):
        super().setUp()
        self.valasz = None
        self.kerdesek = []
        patcher = mock.patch.object(
            m.messagebox, "askyesnocancel",
            side_effect=lambda *a, **k: self.kerdesek.append(a) or self.valasz)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hibak = []
        error_patcher = mock.patch.object(
            m.messagebox, "showerror",
            side_effect=lambda *a, **k: self.hibak.append(a) or None)
        error_patcher.start()
        self.addCleanup(error_patcher.stop)
        self.app = m.App(self.conn)
        self.addCleanup(self.app.destroy)

    def kivalaszt(self, case_id):
        self.app.refresh_list()
        self.app.tree.selection_set(str(case_id))
        self.app.update()

    def test_lista_megjeleniti_az_ugyeket(self):
        case_id = self.insert_case(
            2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"],
            kockazat="alacsony")
        self.app.refresh_list()
        self.app.update()
        values = self.app.tree.item(str(case_id), "values")
        self.assertEqual(values[0], "2025/1")
        self.assertEqual(values[1], "Kovács Anna; Nagy Béla")
        self.assertEqual(values[3], "alacsony")

    def test_modositas_nelkuli_valtas_nem_kerdez(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(egy)
        self.kivalaszt(ketto)
        self.assertEqual(self.app.current_id, ketto)
        self.assertEqual(self.kerdesek, [])

    def test_valtas_megse_esett_marad(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(egy)
        m.set_entry(self.app.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_MEGSE
        self.kivalaszt(ketto)
        self.assertEqual(self.app.current_id, egy)
        self.assertEqual(self.app.tree.selection(), (str(egy),))
        self.assertEqual(self.app.datum_entry.get(), "2025.06.15")

    def test_valtas_nem_eldobja_a_modositasokat(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(egy)
        m.set_entry(self.app.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_NEM
        self.kivalaszt(ketto)
        self.assertEqual(self.app.current_id, ketto)
        self.assertEqual(self.app.datum_entry.get(), "2025-02-01")

    def test_valtas_igen_ementi_a_modositasokat(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(ketto)
        self.app.ugyfel_list.insert("end", "Gamma Bt.")
        self.valasz = self.VALTAS_IGEN
        self.app.new_case()  # "Uj ugy" gomb is figyelmeztet
        self.app.update()
        self.assertEqual(self.clients_of(ketto), ["Beta", "Gamma Bt."])
        self.assertIsNone(self.app.current_id)
        self.assertEqual(self.app.ugyfel_list.size(), 0)

    def test_mentes_hibas_datummal_nem_valt(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(ketto)
        m.set_entry(self.app.datum_entry, "hibás dátum")
        self.valasz = self.VALTAS_IGEN  # mentest probal, de hibat dob
        self.kivalaszt(egy)
        self.assertEqual(self.app.current_id, ketto)
        self.assertTrue(self.hibak, "nem jelent meg hibaüzenet")

    def test_mentes_uj_ugyet_kiallit(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.app.refresh_list()
        m.set_entry(self.app.datum_entry, "2025.09.20")
        self.app.ugyfel_list.insert("end", "Új Ügyfél Kft.")
        self.app.kockazat_var.set("magas")
        m.set_text(self.app.perszam_text, "P.2025.123.")
        self.app.save_case()
        self.app.update()
        row = self.conn.execute(
            "SELECT ev, sorszam, megbizas_datum, kockazat, perszam"
            " FROM ugy WHERE id = ?", (self.app.current_id,)).fetchone()
        self.assertEqual(f"{row['ev']}/{row['sorszam']}", "2025/2")
        self.assertEqual(row["megbizas_datum"], "2025-09-20")
        self.assertEqual(row["kockazat"], "magas")
        self.assertEqual(row["perszam"], "P.2025.123.")
        self.assertEqual(self.app.ugyszam_var.get(), "2025/2")

    def test_torles_eltavolitja_az_ugyet(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(m.messagebox, "askyesno", return_value=True):
            self.app.delete_case()
        self.assertEqual(
            self.conn.execute("SELECT COUNT(*) FROM ugy").fetchone()[0], 0)
        self.assertIsNone(self.app.current_id)

    def test_ugyfel_hozzaad_es_eltavolit(self):
        m.set_entry(self.app.uj_ugyfel_entry, "Teszt Elek")
        self.app.add_client()
        self.app.add_client()  # ures nev ne keruljon be
        self.assertEqual(list(self.app.ugyfel_list.get(0, "end")),
                         ["Teszt Elek"])
        self.app.ugyfel_list.selection_set(0)
        self.app.remove_client()
        self.assertEqual(self.app.ugyfel_list.size(), 0)


if __name__ == "__main__":
    unittest.main()
