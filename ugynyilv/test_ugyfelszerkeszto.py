#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ügyfélszerkesztő-tesztek: a szerkesztő ablak Ügyfelek mezőjének
listboxa, névjavaslatok, felvétel és eltávolítás.

Futtatás:
    /usr/bin/python3 -m unittest test_ugyfelszerkeszto -v
"""

import unittest

import gui
from testcommon import GuiTestBase


class TestFoldText(unittest.TestCase):
    """Ügyfélnév-javaslatok szövegalakja (mindig lefut, GUI nélkül)."""

    def test_fold_text_ekezet_es_betumeret_mentes(self):
        self.assertEqual(gui.fold_text("Kovács Őzdi Ügynök"),
                         "kovacs ozdi ugynok")
        self.assertEqual(gui.fold_text("Teszt Kft."), "teszt kft.")
        self.assertEqual(gui.fold_text(""), "")


class TestUgyfelSzerkeszto(GuiTestBase):
    """Ügyfelek listája a szerkesztő ablakban: hozzáad/eltávolít,
    javaslatok gépelés közben, Enter és nyilakezeltetés."""

    def test_ugyfel_hozzaad_es_eltavolit(self):
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Teszt Elek")
        editor.add()
        editor.add()  # üres név ne kerüljön be
        self.assertEqual(editor.names(), ["Teszt Elek"])
        # Ugyanaz a név más ékezettel/kisbetűvel sem kerül be újra.
        gui.set_entry(editor.entry, "teszt elek")
        editor.add()
        gui.set_entry(editor.entry, "Tészt Elék")
        editor.add()
        self.assertEqual(editor.names(), ["Teszt Elek"])
        editor.listbox.selection_set(0)
        editor.remove_selected()
        self.assertEqual(editor.names(), [])

    def test_ugyfelnev_javaslat_toredek_alapjan(self):
        """Gépelés közben a beírt töredékre illeszkedő nevek jelennek
        meg a javaslatlistában, ékezetek nélkül is; a lista nem vesz
        el a fókuszt a névmezőtől."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        self.insert_case(2025, "2025-02-01", ["Teszt Kft."])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        gui.set_entry(editor.entry, "Kov")
        editor.entry.event_generate("<KeyRelease>", keysym="v")
        self.app.update()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))
        # kisbetűs, ékezet nélküli töredék is illeszkedik
        gui.set_entry(editor.entry, "kov")
        editor._update_suggestions()
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))
        gui.set_entry(editor.entry, "nincsilyen")
        editor._update_suggestions()
        self.assertFalse(editor._popup.visible())

    def test_ugyfelnev_valos_gepeles_tovabb_mukodik(self):
        """Regression: az első karakter után is folytatható a gépelés,
        a javaslatlista nem vesz el fókuszt a névmezőtől."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        for i, char in enumerate("Kov", start=1):
            editor.entry.event_generate("<KeyPress>", keysym=char)
            editor.entry.event_generate("<KeyRelease>", keysym=char)
            self.app.update()
            self.assertEqual(editor.entry.get(), "Kov"[:i])
            self.assertEqual(editor.entry.focus_displayof(), editor.entry)
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Kovács Anna",))

    def test_ugyfelnev_javaslat_nevek_gomb_mindent_mutat(self):
        """A Nevek gomb üres névmezőnél a teljes névlistát nyitja meg."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"])
        editor = self.uj_ugy().client_editor
        editor._toggle_popup()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(sorted(editor._popup.listbox.get(0, "end")),
                         ["Kovács Anna", "Nagy Béla"])
        editor._toggle_popup()
        self.assertFalse(editor._popup.visible())

    def test_ugyfelnev_javaslat_enter_kiegeszit(self):
        """Enter a kijelölt javaslatot a mezőbe írja; második Enter
        már felveszi az ügyféllistába."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Kov")
        editor._update_suggestions()
        editor._on_return()
        self.assertEqual(editor.entry.get(), "Kovács Anna")
        self.assertEqual(editor.names(), [])
        editor._on_return()
        self.assertEqual(editor.names(), ["Kovács Anna"])

    def test_ugyfelnev_teljes_nev_enter_felvesz(self):
        """Ha a beírt név maga a kijelölt javaslat, egy Enter elég."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Kovács Anna")
        editor._update_suggestions()
        editor._on_return()
        self.assertEqual(editor.names(), ["Kovács Anna"])
        self.assertEqual(editor.entry.get(), "")

    def test_ugyfelnev_nyilakkal_leptetheto(self):
        self.insert_case(2025, "2025-01-10", ["Alfa Bt.", "Alfa Gamma"])
        editor = self.uj_ugy().client_editor
        editor.entry.focus_force()
        self.app.update()
        gui.set_entry(editor.entry, "Alfa")
        editor._update_suggestions()
        self.assertEqual(editor._popup.active_text(), "Alfa Bt.")
        editor.entry.event_generate("<KeyRelease>", keysym="Down")
        self.assertEqual(editor._popup.active_text(), "Alfa Gamma")
        editor.entry.event_generate("<KeyRelease>", keysym="Down")
        self.assertEqual(editor._popup.active_text(), "Alfa Gamma")
        editor.entry.event_generate("<KeyRelease>", keysym="Up")
        self.assertEqual(editor._popup.active_text(), "Alfa Bt.")
        editor._on_return()
        self.assertEqual(editor.entry.get(), "Alfa Bt.")

    def test_ugyfelnev_szabadon_irhato_marad(self):
        """A javaslatok nem gátolják új, még nem rögzített név beírását."""
        self.insert_case(2025, "2025-01-10", ["Kovács Anna"])
        editor = self.uj_ugy().client_editor
        gui.set_entry(editor.entry, "Új Ügyfél Kft.")
        editor._update_suggestions()  # nincs találat: nem nyílik lista
        self.assertFalse(editor._popup.visible())
        editor._on_return()
        self.assertEqual(editor.names(), ["Új Ügyfél Kft."])
        self.assertEqual(editor.entry.get(), "")


if __name__ == "__main__":
    unittest.main()
