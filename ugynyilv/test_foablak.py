#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Főablak-tesztek: gombsor, lista, szűrés, keresés, rendezés,
előnézeti panel, menü, adatmentés, ügyszám-javítás, törlés.

Futtatás:
    /usr/bin/python3 -m unittest test_foablak -v
"""

import os
import sqlite3
import unittest
from datetime import datetime
from unittest import mock

import gui
from database import CaseRepository, connect, parse_date
from testcommon import GuiTestBase, app_module


class TestFoAblak(GuiTestBase):
    """Főablak: lista, gombok, menü, előnézet, törlés."""

    def test_foablak_gombsora_es_lomtar(self):
        """A lista alatt egyetlen gombsor van: Módosít, Új ügy és Törlés
        balról, a Lomtár gomb ugyanabban a sorban jobbra; Módosít és
        Törlés kijelölés nélkül tiltott, kijelölt ügynél aktív."""
        self.assertEqual([btn.cget("text") for btn in self.app.main_buttons],
                         ["Módosít", "Új ügy", "Törlés"])
        self.assertEqual(self.app.trash_button.cget("text"), "Lomtár")
        # Mind a négy gomb ugyanabban a sorban van.
        sorok = {btn.master for btn in
                 (*self.app.main_buttons, self.app.trash_button)}
        self.assertEqual(len(sorok), 1)
        self.assertTrue(self.app.edit_button.instate(["disabled"]))
        self.assertTrue(self.app.delete_button.instate(["disabled"]))
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        self.assertFalse(self.app.edit_button.instate(["disabled"]))
        self.assertFalse(self.app.delete_button.instate(["disabled"]))

    def test_gombok_ikonositottak(self):
        """Az összes műveleti gomb (Módosít, Új ügy, Törlés, Lomtár,
        Mentés, Bezár) ikont kap."""
        form = self.uj_ugy()
        self.assertEqual([btn.cget("text") for btn in form.action_buttons],
                         ["Mentés", "Bezár"])
        ikonos = (self.app.edit_button, self.app.new_button,
                  self.app.delete_button, self.app.trash_button,
                  *form.action_buttons)
        self.assertTrue(all(btn.cget("image") for btn in ikonos))

    def test_elonezet_panel(self):
        """A lista és a gombsor közti előnézeti panel a kijelölt ügy
        listában nem szereplő adatait mutatja; kijelölés nélkül
        „—” értékek állnak benne."""
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"], perszam="P.2025.1.",
            megjegyzes="Hosszú megjegyzés szöveg",
            tenyleges_tulajdonos="Alfa Kft.", kkozszereplo="igen")
        self.app.refresh_list()
        self.app.update()
        p = self.app.preview_panel
        self.assertEqual(p.perszam_var.get(), "—")
        self.assertEqual(p.megjegyzes_var.get(), "—")
        self.kivalaszt(case_id)
        self.assertEqual(p.perszam_var.get(), "P.2025.1.")
        self.assertEqual(p.tulajdonos_var.get(), "Alfa Kft.")
        self.assertEqual(p.kkozszereplo_var.get(), "igen")
        self.assertEqual(p.megjegyzes_var.get(), "Hosszú megjegyzés szöveg")
        # A Megjegyzés külön, jobb oldali oszlopban jelenik meg.
        self.app.update()
        self.assertGreater(p.megjegyzes_label.winfo_rootx(),
                          p.perszam_label.winfo_rootx())
        # Törlés után, üres listában újra a „—” áll.
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.app.update()
        self.assertEqual(p.perszam_var.get(), "—")
        self.assertEqual(p.megjegyzes_var.get(), "—")

    def test_elonezet_mentes_utan_frissul(self):
        """A szerkesztőben mentett módosítás a listába visszatöltés
        után az előnézetben is megjelenik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_text(form.megjegyzes_text, "Új megjegyzés")
        self.app.save_case()
        self.app.update()
        self.assertEqual(self.app.preview_panel.megjegyzes_var.get(),
                         "Új megjegyzés")

    def test_lista_megjeleniti_az_ugyeket(self):
        case_id = self.insert_case(
            2025, "2025-01-10", ["Kovács Anna", "Nagy Béla"],
            kockazat="alacsony", ugytipus="Szerződéskötés")
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[0], "2025/1")
        self.assertEqual(values[1], "Kovács Anna; Nagy Béla")
        self.assertEqual(values[2], "Szerződéskötés")
        self.assertEqual(values[3], "2025-01-10")
        self.assertEqual(values[4], "alacsony")
        self.assertEqual(
            self.app.list_panel.tree.heading("ugytipus", "text"), "Ügytípus")

    def test_kijeloles_nem_nit_szerkesztot_es_nem_kerdez(self):
        """A listán kijelölés önmagában nem nyit szerkesztőt és nem
        kérdez."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        self.kivalaszt(egy)
        self.kivalaszt(ketto)
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(self.kerdesek, [])

    def test_torles_lomtarba_kerul(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.assertEqual(
            self.conn.execute(
                "SELECT COUNT(*) FROM ugy WHERE torolve = 0").fetchone()[0], 0)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(
            [r["id"] for r in self.repo.list_deleted()], [case_id])

    def test_torles_zarja_a_szerkesztot(self):
        """Ha a szerkesztő épp a törölt ügyet tartja nyitva, a törlés
        bezárja."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.modosit(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True):
            self.app.delete_case()
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)
        self.assertEqual(
            [r["id"] for r in self.repo.list_deleted()], [case_id])

    def test_torles_adatbazis_hibanal_marad(self):
        """Sikertelen törlés esetén hibaüzenet jelenik meg, az ügy
        változatlanul megmarad a listában."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox, "askyesno",
                               return_value=True), \
             mock.patch.object(self.repo, "delete_case",
                               side_effect=sqlite3.OperationalError(
                                   "database is locked")):
            self.app.delete_case()
        self.assertEqual(self.hibak[0][0], "Adatbázis hiba")
        self.assertEqual(len(self.repo.list_cases()), 1)
        self.assertTrue(self.app.list_panel.has(case_id))

    def test_menuben_ugy_es_szerviz_menu_van(self):
        menubar = self.app.nametowidget(self.app.cget("menu"))
        labels = [menubar.entrycget(i, "label")
                  for i in range(menubar.index("end") + 1)
                  if menubar.type(i) == "cascade"]
        self.assertIn("Ügy", labels)
        self.assertIn("Szervíz", labels)

    def test_adatmentes_fajlba_ir(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        path = os.path.join(self._tmpdir.name, "mentes.db")
        with mock.patch.object(app_module.filedialog,
                               "asksaveasfilename",
                               return_value=path), \
             mock.patch.object(app_module.messagebox, "showinfo") as info:
            self.app.backup_data()
        self.assertTrue(os.path.exists(path))
        masolat = connect(path)
        self.addCleanup(masolat.close)
        self.assertEqual(len(CaseRepository(masolat).list_cases()), 1)
        info.assert_called_once()

    def test_adatmentes_megszakitas_nem_ir_fajlt(self):
        path = os.path.join(self._tmpdir.name, "mentes.db")
        with mock.patch.object(app_module.filedialog,
                               "asksaveasfilename", return_value=""):
            self.app.backup_data()
        self.assertFalse(os.path.exists(path))

    # ------------------------------------------------- ügyszám javítása

    def _fix_menu_state(self):
        return self.app._szerviz_menu.entrycget(
            self.app._fix_menu_index, "state")

    def test_ugyszam_javitas_menupont_allapota(self):
        """Az Ügyszám javítása... menüpont csak kijelölt, korábbi évi
        ügynél aktív."""
        self.assertEqual(self._fix_menu_state(), "disabled")
        ev = datetime.now().year
        regi = self.insert_case(ev - 1, f"{ev - 1}.01.10", ["Alfa"])
        uj = self.insert_case(ev, f"{ev}.01.10", ["Beta"])
        self.kivalaszt(regi)
        self.assertEqual(self._fix_menu_state(), "normal")
        self.kivalaszt(uj)
        self.assertEqual(self._fix_menu_state(), "disabled")
        self.app.list_panel.clear_selection()
        self.app.update()
        self.assertEqual(self._fix_menu_state(), "disabled")

    def test_ugyszam_javitas_jelenlegi_evinel_figyelmeztet(self):
        """Jelenlegi évi ügyre a menüpont már tiltott, de hívásra is
        csak figyelmeztet; dialógus nem nyílik."""
        ev = datetime.now().year
        case_id = self.insert_case(ev, f"{ev}.01.10", ["Alfa"])
        self.kivalaszt(case_id)
        with mock.patch.object(app_module.messagebox,
                               "showinfo") as info:
            self.app.fix_case_number()
        info.assert_called_once()
        self.assertFalse(self.app._fixer is not None
                         and self.app._fixer.winfo_exists())
        row, _clients = self.repo.get_case(case_id)
        self.assertEqual((row["ev"], row["sorszam"]), (ev, 1))

    def test_ugyszam_javitas_dialogus(self):
        """Korábbi évi ügy sorszámának javítása: a dialógus csak a
        sorszámot engedi módosítani, a lista és a nyitott szerkesztő
        is az új ügyszámot mutatja a javítás után."""
        ev = datetime.now().year
        egy = self.insert_case(ev - 1, f"{ev - 1}.01.10", ["Alfa"])
        ketto = self.insert_case(ev - 1, f"{ev - 1}.02.01", ["Beta"])
        # A 2-es ügy elköltözik: az előző évben a 2-es szám szabad.
        self.repo.move_case(ketto, parse_date(f"{ev}.03.01"))
        self.modosit(egy)
        self.app.fix_case_number()
        self.app.update()
        fixer = self.app._fixer
        self.assertTrue(fixer.winfo_exists())
        self.assertEqual(fixer.title(), f"Ügyszám javítása – {ev - 1}")
        # Amíg a jelenlegivel egyezik a szám, a Mentés gomb tiltott.
        self.assertTrue(fixer.save_button.instate(["disabled"]))
        gui.set_entry(fixer.sorszam_entry, "2")
        self.assertTrue(fixer.save_button.instate(["!disabled"]))
        fixer.save_button.invoke()
        self.app.update()
        self.assertFalse(self.app._fixer.winfo_exists())
        row, _clients = self.repo.get_case(egy)
        self.assertEqual((row["ev"], row["sorszam"]), (ev - 1, 2))
        self.assertEqual(self.app.list_panel.selected_id(), egy)
        self.assertIn(f"{ev - 1}/2", self.app._editor.title())

    def test_ugyszam_javitas_foglalt_szamnal_hibaval_marad(self):
        """Foglalt sorszám esetén hibaüzenet jelenik meg, a dialógus
        nyitva marad, az ügyszám nem változik."""
        ev = datetime.now().year
        egy = self.insert_case(ev - 1, f"{ev - 1}.01.10", ["Alfa"])
        ketto = self.insert_case(ev - 1, f"{ev - 1}.02.01", ["Beta"])
        self.kivalaszt(egy)
        self.app.fix_case_number()
        self.app.update()
        fixer = self.app._fixer
        gui.set_entry(fixer.sorszam_entry, "2")
        fixer.save_button.invoke()
        self.app.update()
        self.assertTrue(self.app._fixer.winfo_exists())
        self.assertEqual(self.hibak[0][0], "Ügyszám javítása")
        self.assertEqual(self.sorszamok(), {egy: 1, ketto: 2})

    def test_ev_szuro_a_listaban(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2026, "2026-01-05", ["Beta"])
        self.app.refresh_list()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)
        fp = self.app.list_panel.filter_panel
        fp.ev_var.set("2025")
        self.app.refresh_list()
        self.assertEqual(
            self.app.list_panel.tree.get_children(), (str(egy),))
        fp.ev_var.set("minden év")
        self.app.refresh_list()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)

    def test_kereses_a_listaban(self):
        self.insert_case(2025, "2025-01-10", ["Nagy Bela"])
        self.insert_case(2025, "2025-02-01", ["Teszt Kft."])
        self.app.refresh_list()
        fp = self.app.list_panel.filter_panel
        gui.set_entry(fp.keres_entry, "Nagy")
        # A Tk billentyű-eseményei csak fókuszált widgetnél váltanak
        # ki kötést.
        fp.keres_entry.focus_force()
        self.app.update()
        fp.keres_entry.event_generate("<KeyRelease>")
        self.app.update()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 1)
        fp.keres_entry.event_generate("<Escape>")
        self.app.update()
        self.assertEqual(len(self.app.list_panel.tree.get_children()), 2)

    # ------------------------------------------------------------- rendezés

    def test_lista_rendezese_ugyszam_szerint(self):
        """Az ügyszám oszlop rendezése a nyilvántartás konvencióját
        követi: az év mindig csökkenő (újabb év felül), a sorszám
        kattintásra numerikusan növekvő, majd csökkenő (2025/2 a
        2025/11 előtt)."""
        for i in range(1, 12):
            self.insert_case(2025, f"2025-01-{i:02d}", [f"Alfa {i}"])
        self.insert_case(2026, "2026-01-05", ["Gamma"])
        self.insert_case(2024, "2024-01-05", ["Beta"])
        self.app.refresh_list()
        panel = self.app.list_panel
        # A fejléc kattintásra van kötve.
        self.assertTrue(panel.tree.heading("ugyszam", "command"))
        panel.sort_by("ugyszam")
        self.assertEqual(
            [panel.tree.set(i, "ugyszam")
             for i in panel.tree.get_children()],
            ["2026/1"] + [f"2025/{n}" for n in range(1, 12)] + ["2024/1"])
        panel.sort_by("ugyszam")
        self.assertEqual(
            [panel.tree.set(i, "ugyszam")
             for i in panel.tree.get_children()],
            ["2026/1"] + [f"2025/{n}" for n in range(11, 0, -1)]
            + ["2024/1"])

    def test_lista_rendezese_szoveges_oszlop_szerint(self):
        """Az ügyfelek, ügytípus és kockázat oszlop ékezet- és
        kis/nagybetű-mentesen rendez; az üres kockázat a lista
        végén marad mindkét irányban."""
        egy = self.insert_case(2025, "2025-01-10", ["Kovács"],
                               ugytipus="Peres eljárás", kockazat="fokozott")
        ketto = self.insert_case(2025, "2025-02-01", ["Álmos"],
                                 ugytipus="Zálogjog", kockazat="alacsony")
        harom = self.insert_case(2025, "2025-03-01", ["bárd"],
                                 ugytipus="adásvétel")
        self.app.refresh_list()
        panel = self.app.list_panel
        panel.sort_by("ugyfelek")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        panel.sort_by("ugytipus")
        self.assertEqual(self.lista_sorrend(), [harom, egy, ketto])
        panel.sort_by("kockazat")
        self.assertEqual(self.lista_sorrend(), [ketto, egy, harom])
        panel.sort_by("kockazat")
        self.assertEqual(self.lista_sorrend(), [egy, ketto, harom])

    def test_lista_rendezese_datum_es_jub_szerint(self):
        """Megbízás dátuma és JÜB oszlop rendezése; a kijelölés a
        rendezésnél megmarad, és a rendezés frissítés után is
        fennáll (a fill újra alkalmazza)."""
        egy = self.insert_case(2025, "2025-03-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-01-05", ["Beta"], jub=True)
        harom = self.insert_case(2025, "2025-02-01", ["Gamma"], jub=True)
        self.app.refresh_list()
        panel = self.app.list_panel
        panel.sort_by("datum")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        # A bepipált JÜB az élre kerül, a pipa nélküli a végére.
        panel.sort_by("jub")
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])
        panel.sort_by("datum")
        panel.tree.selection_set(str(egy))
        self.assertEqual(panel.selected_id(), egy)
        self.app.refresh_list()
        self.assertEqual(self.lista_sorrend(), [ketto, harom, egy])


if __name__ == "__main__":
    unittest.main()
