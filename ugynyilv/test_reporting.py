#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nyomtatás-tesztek: az ügylista HTML-jelentése (oszlopok, cellák,
escape-elés), a fájlba írás és böngésző-megnyitás (mockkal), valamint
a menüből vezérelt nyomtatás a látható sorrenddel.

Futtatás:
    /usr/bin/python3 -m unittest test_reporting -v
"""

import html
import os
import subprocess
import tempfile
import unittest
from unittest import mock

import app as app_module
import reporting
from reporting import case_list_html, open_report
from testcommon import GuiTestBase


class TestCaseListHtml(unittest.TestCase):
    """Az ügylista HTML-jelentés felépítése."""

    OSZLOPOK = ("Ügyszám", "Ügyfelek")

    def test_oszlopok_cellak_es_lablec(self):
        oldal = case_list_html(self.OSZLOPOK,
                               [("2025/1", "Kovács Anna")],
                               cim="Ügyek listája", alcim="év: 2025")
        for szoveg in ("Ügyszám", "Ügyfelek", "2025/1", "Kovács Anna",
                      "év: 2025", "Összesen: 1 ügy"):
            self.assertIn(szoveg, oldal)

    def test_specialis_karakterek_escapeelve(self):
        """HTML-speciális karakterek nem kerülhetnek nyersen a lapra."""
        nev = 'Kovács <Bt.> & "Őzdi Űgynök"'
        oldal = case_list_html(self.OSZLOPOK, [("2025/1", nev)])
        self.assertIn(html.escape(nev), oldal)
        self.assertNotIn("<Bt.>", oldal)

    def test_ures_cella_kotojelet_kap(self):
        oldal = case_list_html(self.OSZLOPOK, [("2025/1", "")])
        self.assertIn("<td>–</td>", oldal)


class TestOpenReport(unittest.TestCase):
    """A jelentés fájlba írása és böngésző-megnyitása.

    A böngésző indítása nem a text/html társítás szerint történik
    (azt más program, pl. e-book szerkesztő is elnyelheti), hanem
    a rendszer böngészője indul explicit módon."""

    def _nyit_fallbackkel(self, *args, **kwargs):
        """open_report a böngészőparancs-keresés kikapcsolásával
        (így a webbrowser/xdg-open ágra fut)."""
        with mock.patch.object(reporting, "_default_browser_command",
                               return_value=None), \
             mock.patch.object(reporting, "_known_browser",
                               return_value=None), \
             mock.patch.object(reporting.webbrowser, "open") as megnyit:
            return open_report(*args, **kwargs), megnyit

    def test_fajlt_ir_es_megnyit(self):
        path, megnyit = self._nyit_fallbackkel("<p>teszt</p>",
                                               fajlnev="teszt.html")
        try:
            with open(path, encoding="utf-8") as fajl:
                self.assertEqual(fajl.read(), "<p>teszt</p>")
            megnyit.assert_called_once()
            self.assertTrue(
                megnyit.call_args[0][0].startswith("file://"))
            self.assertTrue(os.path.isabs(path))
        finally:
            os.unlink(path)

    def test_rendszerszintu_bongeszo_indul(self):
        """Van böngészőparancs: azt indítja, nem a webbrowsert."""
        with mock.patch.object(reporting, "_default_browser_command",
                               return_value=["/usr/lib/venebo"]), \
             mock.patch.object(reporting.subprocess, "Popen") as indit, \
             mock.patch.object(reporting.webbrowser, "open") as megnyit:
            path = open_report("<p>teszt</p>", fajlnev="teszt.html")
        try:
            indit.assert_called_once()
            parancs = indit.call_args[0][0]
            self.assertEqual(parancs[:-1], ["/usr/lib/venebo"])
            self.assertTrue(parancs[-1].startswith("file://"))
            megnyit.assert_not_called()
        finally:
            os.unlink(path)

    def test_desktop_exec_mezokkodok_nelkul(self):
        with tempfile.TemporaryDirectory() as konyvtar:
            fajl = os.path.join(konyvtar, "venebo.desktop")
            with open(fajl, "w", encoding="utf-8") as leiro:
                leiro.write("[Desktop Entry]\n"
                             "Exec=/usr/bin/venebo --profil %u\n")
            self.assertEqual(reporting._desktop_exec(fajl),
                             ["/usr/bin/venebo", "--profil"])
        self.assertIsNone(reporting._desktop_exec(
            os.path.join(tempfile.gettempdir(), "nincsilyen.desktop")))

    def test_ismert_bongeszo_fallback(self):
        """Nincs rendszertársítás: ismert böngésző futtatható fájlja."""
        with mock.patch.object(reporting.shutil, "which",
                               side_effect=lambda nev: "/usr/bin/librewolf"
                               if nev == "librewolf" else None):
            self.assertEqual(reporting._known_browser(),
                             ["/usr/bin/librewolf"])


class TestNyomtatasMenubol(GuiTestBase):
    """Az Ügy → Nyomtatás a látható listát nyitja meg a böngészőben."""

    def test_nyomtatas_a_latott_listat_tartalmazza(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Béla"])
        self.insert_case(2025, "2025-02-01", ["Alfa Bt."])
        self.app.refresh_list()
        self.app.update()
        with mock.patch.object(app_module, "open_report") as megnyit:
            self.app.print_list()
        (oldal,), kwargs = megnyit.call_args
        self.assertIn("Nagy Béla", oldal)
        self.assertIn("Alfa Bt.", oldal)
        self.assertIn("Összesen: 2 ügy", oldal)
        self.assertIn("Ügyszám", oldal)
        self.assertEqual(kwargs.get("fajlnev"), "ugylista.html")

    def test_nyomtatas_a_latott_rendezest_koveti(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Béla"])
        self.insert_case(2025, "2025-02-01", ["Alfa Bt."])
        self.app.refresh_list()
        self.app.list_panel.sort_by("ugyfelek")
        with mock.patch.object(app_module, "open_report") as megnyit:
            self.app.print_list()
        (oldal,) = megnyit.call_args[0]
        self.assertLess(oldal.index("Alfa Bt."), oldal.index("Nagy Béla"))

    def test_ures_listan_nem_nyit_meg(self):
        self.app.refresh_list()
        with mock.patch.object(app_module, "open_report") as megnyit:
            self.app.print_list()
        megnyit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
