#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alkalmazás-réteg: a főablak, amely összefogja a GUI-t és az adatréteget.

A CaseManagerApp tartalmazza az eseménykezelést (ügyváltás, mentés,
törlés, el nem mentett módosítások figyelmeztetése) és a CaseRepository-n
keresztül éri el az adatokat.
"""

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from gui import CaseForm, CaseListPanel, TrashDialog


class CaseManagerApp(tk.Tk):
    def __init__(self, repo):
        super().__init__()
        self.repo = repo
        self.current_id = None  # None = új ügy szerkesztése
        self._trash = None
        self.title("Ügynyilvántartó – ügyvédi iroda")
        self.minsize(1000, 600)

        paned = ttk.PanedWindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True, padx=8, pady=8)
        self.list_panel = CaseListPanel(paned, self._on_list_select)
        self.form = CaseForm(paned, self.new_case, self.save_case,
                             self.delete_case, self.open_trash)
        paned.add(self.list_panel, weight=3)
        paned.add(self.form, weight=2)

        self.form.clear()
        self.refresh_list()

    # --------------------------------------------------------------- műveletek

    def refresh_list(self):
        self.list_panel.fill(self.repo.list_cases())

    def new_case(self):
        if not self._confirm_switch():
            return
        self.current_id = None
        self.form.clear()
        self.list_panel.clear_selection()

    def save_case(self):
        data = self.form.values()
        if data["datum"] is None:
            self._error(
                "Hibás dátum",
                "A megbízás dátuma hiányzik vagy hibás formátumú.\n"
                "Elfogadott formátumok: 2025-03-15, 2025.03.15, 2025/03.15.")
            return
        if not data["clients"]:
            self._error("Hiányzó adat",
                        "Legalább egy ügyfélnevet adjon meg.")
            return
        try:
            self.current_id = self.repo.save_case(self.current_id, data)
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        self.refresh_list()
        self._load_case(self.current_id)

    def delete_case(self):
        if self.current_id is None:
            messagebox.showinfo("Törlés", "Először válasszon ki egy ügyet.",
                                parent=self)
            return
        if not messagebox.askyesno(
                "Törlés megerősítése",
                f"Biztosan törli a(z) {self.form.ugyszam_var.get()}"
                " számú ügyet?\n"
                "Az ügy a Lomtárba kerül, onnan visszaállítható.",
                parent=self):
            return
        self.repo.delete_case(self.current_id)
        self.current_id = None
        self.form.clear()
        self.list_panel.clear_selection()
        self.refresh_list()

    # ------------------------------------------------------------------ lomtár

    def open_trash(self):
        if self._trash is None or not self._trash.winfo_exists():
            self._trash = TrashDialog(self, self._restore_case,
                                      self._purge_case)
        self._trash.fill(self.repo.list_deleted())
        self._trash.deiconify()
        self._trash.lift()

    def _restore_case(self, case_id):
        if case_id is None:
            return
        self.repo.restore_case(case_id)
        self.refresh_list()
        self._trash.fill(self.repo.list_deleted())

    def _purge_case(self, case_id):
        if case_id is None:
            return
        if not messagebox.askyesno(
                "Végleges törlés megerősítése",
                "Az ügy véglegesen törlődik, ez a művelet nem visszavonható.\n"
                "Biztosan folytatja?",
                parent=self._trash):
            return
        self.repo.purge_case(case_id)
        self._trash.fill(self.repo.list_deleted())

    # -------------------------------------------------------------- események

    def _on_list_select(self):
        case_id = self.list_panel.selected_id()
        if case_id is None or case_id == self.current_id:
            return
        if not self._confirm_switch():
            # A váltás megszakítása: visszaállítjuk az eredeti kijelölést.
            if self.current_id is not None and self.list_panel.has(
                    self.current_id):
                self.list_panel.select(self.current_id)
            else:
                self.list_panel.clear_selection()
            return
        self._load_case(case_id)

    def _confirm_switch(self):
        """True, ha válthatunk ügyet; figyelmeztet el nem mentett
        módosítások esetén (Igen = ment, Nem = eldob, Mégse = marad)."""
        if not self.form.is_modified():
            return True
        valasz = messagebox.askyesnocancel(
            "Nem mentett módosítások",
            "Az aktuális ügy el nem mentett módosításokat tartalmaz.\n"
            "Szeretné menteni, mielőtt továbblép?",
            parent=self)
        if valasz is None:
            return False
        if valasz:
            self.save_case()
            # Sikertelen mentés (pl. hibás dátum) esetén maradjunk az ügyön.
            return not self.form.is_modified()
        return True

    def _load_case(self, case_id):
        row, clients = self.repo.get_case(case_id)
        self.current_id = case_id
        self.form.load(f"{row['ev']}/{row['sorszam']}", row, clients)
        self.list_panel.select(case_id)

    def _error(self, title, message):
        messagebox.showerror(title, message, parent=self)
