#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ügy szerkesztése ablak tesztjei: megnyitás/bezárás, mentés,
el nem mentett módosítások kezelése, adatlap-mezők.

Futtatás:
    /usr/bin/python3 -m unittest test_szerkeszto -v
"""

import tkinter as tk
import unittest

import gui
from testcommon import GuiTestBase


class TestSzerkesztoAblak(GuiTestBase):
    """Szerkesztő dialógus: adatlap, mentés, módosításkezelés."""

    def test_szerkeszto_kulon_dialógusban(self):
        """Módosításra az adatlap külön Toplevel ablakban nyílik, a
        listán dupla kattintás is megnyitja, és Bezár bezárja."""
        self.assertIsNone(self.app._editor)
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertIsInstance(self.app._editor, tk.Toplevel)
        self.assertEqual(form.master, self.app._editor)
        self.assertEqual(self.app._editor.title(),
                         "Ügy szerkesztése – 2025/1")
        self.assertEqual(self.app.current_id, case_id)
        self.app.close_editor()
        self.assertIsNone(self.app._editor)
        # A listán dupla kattintásra is a szerkesztő nyílik.
        self.assertIn("<Double-Button-1>", self.app.list_panel.tree.bind())

    def test_szerkeszto_bezaras_modositasnál_kerdez(self):
        """A szerkesztő ablak bezárása el nem mentett módosításnál
        figyelmeztet; Mégse esetén nyitva marad, Nem esetén bezárul."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2025.01.15")
        self.valasz = self.VALTAS_MEGSE
        self.app.close_editor()
        self.assertTrue(self.app._editor.winfo_exists())
        self.valasz = self.VALTAS_NEM
        self.app.close_editor()
        self.assertIsNone(self.app._editor)
        self.assertIsNone(self.app.current_id)

    def test_mentes_gomb_modositasig_tiltva(self):
        """A Mentés gomb betöltés után tiltva, csak el nem mentett
        módosítás esetén kattintható."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertTrue(form.save_button.instate(["disabled"]))
        gui.set_entry(form.datum_entry, "2025-01-11")
        form.datum_entry.focus_force()
        self.app.update()
        form.datum_entry.event_generate("<KeyRelease>")
        self.assertFalse(form.save_button.instate(["disabled"]))
        self.app.save_case()
        self.app.update()
        self.assertTrue(form.save_button.instate(["disabled"]))

    def test_mentes_gomb_ugyfel_es_javaslat_valtozasra_aktival(self):
        """Ügyfél felvétele és ügytípus-javaslat elfogadása (programozott
        mezőbeírás) is aktiválja a Mentés gombot."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.insert_case(2026, "2026-01-05", ["Beta"],
                         ugytipus="Szerződéskötés")
        form = self.modosit(case_id)
        gui.set_entry(form.client_editor.entry, "Bővítés")
        form.client_editor.add()
        self.assertFalse(form.save_button.instate(["disabled"]))
        self.app.save_case()
        self.app.update()
        self.assertTrue(form.save_button.instate(["disabled"]))
        gui.set_entry(form.ugytipus_entry.entry, "Szerz")
        form.ugytipus_entry._update_suggestions()
        form.ugytipus_entry._on_return()
        self.assertEqual(form.ugytipus_entry.get(), "Szerződéskötés")
        self.assertFalse(form.save_button.instate(["disabled"]))

    def test_mentes_masik_evvel_hibat_ad(self):
        """Meglévő ügy dátuma nem módosítható másik évre mentéssel."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2026-01-15")
        self.app.save_case()
        self.assertEqual(self.hibak[0][0], "Év nem módosítható")
        row = self.conn.execute(
            "SELECT ev, megbizas_datum FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        self.assertEqual((row["ev"], row["megbizas_datum"]),
                         (2025, "2025-01-10"))
        self.assertEqual(self.app.current_id, case_id)

    def test_mentes_even_beluli_datumjavitas_mukodik(self):
        """Az éven belüli dátumjavítás mentéssel működik."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        gui.set_entry(form.datum_entry, "2025-01-20")
        self.app.save_case()
        self.app.update()
        self.assertEqual(self.hibak, [])
        row = self.conn.execute(
            "SELECT megbizas_datum FROM ugy WHERE id = ?",
            (case_id,)).fetchone()
        self.assertEqual(row["megbizas_datum"], "2025-01-20")
        for btn in form.action_buttons:
            self.assertTrue(str(btn.cget("image")),
                            f"{btn.cget('text')} nincs ikonositva")

    def test_valtas_megse_esett_marad(self):
        """Módosítás megszakítása (Mégse) esetén a szerkesztő az
        eredeti ügyön marad, a listán is az eredeti ügy van kijelölve."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(egy)
        gui.set_entry(form.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_MEGSE
        self.modosit(ketto)
        self.assertEqual(self.app.current_id, egy)
        self.assertEqual(self.app.list_panel.selected_id(), egy)
        self.assertEqual(form.datum_entry.get(), "2025.06.15")

    def test_valtas_nem_eldobja_a_modositasokat(self):
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(egy)
        gui.set_entry(form.datum_entry, "2025.06.15")
        self.valasz = self.VALTAS_NEM
        form = self.modosit(ketto)
        self.assertEqual(self.app.current_id, ketto)
        self.assertEqual(form.datum_entry.get(), "2025-02-01")

    def test_valtas_igen_ementi_a_modositasokat(self):
        """Új ügy gomb el nem mentett módosítások esetén figyelmeztet;
        Igen esetén menti, majd üres adatlapot ad."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(ketto)
        form.client_editor.listbox.insert("end", "Gamma Bt.")
        self.valasz = self.VALTAS_IGEN
        form = self.uj_ugy()
        self.app.update()
        self.assertEqual(self.clients_of(ketto), ["Beta", "Gamma Bt."])
        self.assertIsNone(self.app.current_id)
        self.assertEqual(form.client_editor.listbox.size(), 0)

    def test_mentes_hibas_datummal_nem_valt(self):
        """Ha a mentés (Igen) hibás dátum miatt nem sikerül, a
        szerkesztő az eredeti ügyön marad."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"])
        form = self.modosit(ketto)
        gui.set_entry(form.datum_entry, "hibás dátum")
        self.valasz = self.VALTAS_IGEN  # mentést próbál, de hibát dob
        self.modosit(egy)
        self.assertEqual(self.app.current_id, ketto)
        self.assertTrue(self.hibak, "nem jelent meg hibaüzenet")

    def test_mentes_uj_ugyet_kiallit(self):
        self.insert_case(2025, "2025-01-10", ["Alfa"])
        self.app.refresh_list()
        form = self.uj_ugy()
        gui.set_entry(form.datum_entry, "2025.09.20")
        form.client_editor.listbox.insert("end", "Új Ügyfél Kft.")
        form.kockazat_var.set("fokozott")
        gui.set_text(form.perszam_text, "P.2025.123.")
        self.app.save_case()
        self.app.update()
        row, clients = self.repo.get_case(self.app.current_id)
        self.assertEqual(f"{row['ev']}/{row['sorszam']}", "2025/2")
        self.assertEqual(row["megbizas_datum"], "2025-09-20")
        self.assertEqual(row["kockazat"], "fokozott")
        self.assertEqual(row["perszam"], "P.2025.123.")
        self.assertEqual(clients, ["Új Ügyfél Kft."])
        self.assertEqual(self.app._editor.form.ugyszam_var.get(), "2025/2")

    def test_tulajdonos_es_kkozszereplo_mezok(self):
        """A Tényleges tulajdonos mező és a kiemelt közszereplő
        legördülő az alapértelmezett értékekkel indul; a mentés elmenti,
        a betöltés visszatölti, az „Új ügy” visszaállítja az alapértéket."""
        form = self.uj_ugy()
        self.assertEqual(form.tulajdonos_entry.get(), "ugyanaz")
        self.assertEqual(form.kkozszereplo_var.get(), "nem")
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"],
            tenyleges_tulajdonos="Alfa társtulajdonosa",
            kkozszereplo="igen")
        form = self.modosit(case_id)
        self.assertEqual(form.tulajdonos_entry.get(),
                         "Alfa társtulajdonosa")
        self.assertEqual(form.kkozszereplo_var.get(), "igen")
        gui.set_entry(form.tulajdonos_entry, "ugyanaz")
        form.kkozszereplo_var.set("nem")
        self.app.save_case()
        self.app.update()
        row, _ = self.repo.get_case(case_id)
        self.assertEqual(row["tenyleges_tulajdonos"], "ugyanaz")
        self.assertEqual(row["kkozszereplo"], "nem")
        # Az Új ügy gomb a nyitva lévő szerkesztőt üríti ki.
        form = self.uj_ugy()
        self.assertEqual(form.tulajdonos_entry.get(), "ugyanaz")
        self.assertEqual(form.kkozszereplo_var.get(), "nem")

    def test_ugytipus_javaslat_es_mentes(self):
        """Az Ügytípus mező javasol és Enterrel kiegészül; a mentés
        elmenti, a betöltés visszatölti az értéket."""
        egy = self.insert_case(2025, "2025-01-10", ["Alfa"])
        ketto = self.insert_case(2025, "2025-02-01", ["Beta"],
                                 ugytipus="Szerződéskötés")
        form = self.modosit(egy)
        editor = form.ugytipus_entry
        self.assertEqual(editor.get(), "")
        gui.set_entry(editor.entry, "szerz")
        editor._update_suggestions()
        self.assertTrue(editor._popup.visible())
        self.assertEqual(editor._popup.listbox.get(0, "end"),
                         ("Szerződéskötés",))
        editor._on_return()
        self.assertEqual(editor.get(), "Szerződéskötés")
        self.app.save_case()
        self.app.update()
        row, _ = self.repo.get_case(egy)
        self.assertEqual(row["ugytipus"], "Szerződéskötés")
        form = self.modosit(ketto)
        self.assertEqual(form.ugytipus_entry.get(), "Szerződéskötés")

    def test_irattar_hely_szerkesztheto_es_a_lista_vegere_kerul(self):
        """Az irattár hely mező visszatöltődik, menthető, és a lista
        utolsó oszlopában jelenik meg."""
        case_id = self.insert_case(
            2025, "2025-01-10", ["Alfa"], irattar_hely="Polc 3")
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[6], "Polc 3")
        self.assertEqual(
            self.app.list_panel.tree.heading("irattar_hely", "text"),
            "Irattár hely")

        form = self.modosit(case_id)
        self.assertEqual(form.irattar_hely_entry.get(), "Polc 3")
        gui.set_entry(form.irattar_hely_entry, "Szekrény 2")
        self.app.save_case()
        self.app.update()
        row, _clients = self.repo.get_case(case_id)
        self.assertEqual(row["irattar_hely"], "Szekrény 2")
        self.assertEqual(
            self.app.list_panel.tree.item(str(case_id), "values")[6],
            "Szekrény 2")

    def test_jub_checkbox_es_listaoszlop(self):
        """A JÜB jelölőnégyzet betöltéskor veszi fel az ügy értékét;
        a listában az „x” jelzi a bejelölt ügyeket."""
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"], jub=True)
        self.app.refresh_list()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[5], "x")
        self.assertEqual(
            self.app.list_panel.tree.heading("jub", "text"), "JÜB")
        form = self.modosit(case_id)
        self.assertTrue(form.jub_var.get())
        form.jub_var.set(False)
        self.app.save_case()
        self.app.update()
        values = self.app.list_panel.tree.item(str(case_id), "values")
        self.assertEqual(values[5], "")
        row, _ = self.repo.get_case(case_id)
        self.assertFalse(row["jub"])

    def test_form_load_utallapot_mentettnek_jelol(self):
        case_id = self.insert_case(2025, "2025-01-10", ["Alfa"])
        form = self.modosit(case_id)
        self.assertFalse(form.is_modified())
        form.client_editor.listbox.insert("end", "Bővítés")
        self.assertTrue(form.is_modified())


if __name__ == "__main__":
    unittest.main()
