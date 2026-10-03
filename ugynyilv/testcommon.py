#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Közös teszt-infrastruktúra: ősosztályok és segédek.

A tesztek ablakonként külön modulban élnek (test_foablak, test_szerkeszto,
test_ugyfelszerkeszto, test_lomtar, test_adatbazis, test_karbantarto);
ez a modul tartalmazza a közös bázisokat:

- TestCaseWithTempDb: ideiglenes adatbázis + repository + tesztügyek
- GuiTestBase: főablak + messagebox-stubok + ablaksegédek

Futtatás (összes teszt):
    /usr/bin/python3 -m unittest discover -p "test_*.py" -v
Egyik ablak tesztjei:
    /usr/bin/python3 -m unittest test_foablak -v

Minden teszt ideiglenes adatbázist használ, a valós ugyek.db-t nem érinti.
"""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
from app import CaseManagerApp  # noqa: E402
from database import CaseRepository, connect, parse_date  # noqa: E402


class TestCaseWithTempDb(unittest.TestCase):
    """Közös segédek: ideiglenes adatbázis + repository + tesztügyek."""

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.conn = connect(os.path.join(self._tmpdir.name, "test.db"))
        self.repo = CaseRepository(self.conn)

    def tearDown(self):
        self.conn.close()
        self._tmpdir.cleanup()

    def insert_case(self, ev, datum, kliensek, kockazat="", perszam="",
                    megjegyzes="", jub=False, ugytipus="",
                    tenyleges_tulajdonos="ugyanaz", kkozszereplo="nem",
                    irattar_hely=""):
        """Ügy felvétele a repozitóriumon keresztül."""
        return self.repo.save_case(None, {
            "datum": parse_date(datum),
            "clients": kliensek,
            "kockazat": kockazat,
            "perszam": perszam,
            "megjegyzes": megjegyzes,
            "jub": jub,
            "ugytipus": ugytipus,
            "tenyleges_tulajdonos": tenyleges_tulajdonos,
            "kkozszereplo": kkozszereplo,
            "irattar_hely": irattar_hely,
        })

    def clients_of(self, case_id):
        return sorted(r["nev"] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ?", (case_id,)))

    def sorszamok(self):
        """Az ügyazonosítók jelenlegi sorszámait adja vissza."""
        return {r["id"]: r["sorszam"] for r in self.conn.execute(
            "SELECT id, sorszam FROM ugy")}


def gui_available():
    try:
        import tkinter
        tkinter.Tk().destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(gui_available(), "kijelzo (DISPLAY) es tkinter szukseges")
class GuiTestBase(TestCaseWithTempDb):
    """GUI-tesztek közös bázisa: főablak + stubolt messageboxok.

    A messagebox-hívásokat stub-bal váltjuk ki, a válaszokat a
    `self.valasz` függvény adja meg.
    """

    VALTAS_MEGSE = None   # "Mégse" gomb
    VALTAS_NEM = False    # "Nem" (eldob) gomb
    VALTAS_IGEN = True    # "Igen" (mentés) gomb

    def setUp(self):
        super().setUp()
        self.valasz = None
        self.kerdesek = []
        patcher = mock.patch.object(
            app_module.messagebox, "askyesnocancel",
            side_effect=lambda *a, **k: self.kerdesek.append(a) or self.valasz)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hibak = []
        error_patcher = mock.patch.object(
            app_module.messagebox, "showerror",
            side_effect=lambda *a, **k: self.hibak.append(a) or None)
        error_patcher.start()
        self.addCleanup(error_patcher.stop)
        info_patcher = mock.patch.object(
            app_module.messagebox, "showinfo",
            side_effect=lambda *a, **k: None)
        info_patcher.start()
        self.addCleanup(info_patcher.stop)
        self.app = CaseManagerApp(self.repo)
        self.addCleanup(self.app.destroy)

    def kivalaszt(self, case_id):
        self.app.refresh_list()
        self.app.list_panel.select(case_id)
        self.app.update()

    def modosit(self, case_id):
        """Szerkesztő ablak megnyitása a megadott ügyre."""
        self.kivalaszt(case_id)
        self.app.edit_selected()
        self.app.update()
        return self.app._editor.form

    def uj_ugy(self):
        """Szerkesztő ablak megnyitása üres, új ügyre."""
        self.app.new_case()
        self.app.update()
        return self.app._editor.form

    def lista_sorrend(self):
        """Az ügyazonosítók a listában látható sorrendben."""
        return [int(i) for i in self.app.list_panel.tree.get_children()]
