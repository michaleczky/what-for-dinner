#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alkalmazás-réteg: a főablak, amely összefogja a GUI-t és az adatréteget.

A CaseManagerApp tartalmazza az eseménykezelést (ügyváltás, mentés,
törlés, el nem mentett módosítások figyelmeztetése) és a CaseRepository-n
keresztül éri el az adatokat.
"""

import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from gui import CaseForm, CaseListPanel, TrashDialog


class CaseManagerApp(tk.Tk):
    def __init__(self, repo):
        super().__init__()
        self.repo = repo
        self.current_id = None  # None = új ügy szerkesztése
        self._trash = None
        self.title("Ügynyilvántartó – ügyvédi iroda")
        self.minsize(1000, 700)
        self._build_menu()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True, padx=8, pady=8)
        self.list_panel = CaseListPanel(paned, self._on_list_select,
                                        self.refresh_list)
        self.form = CaseForm(paned, self.new_case, self.save_case,
                             self.delete_case, self.open_trash,
                             get_client_names=self.repo.list_client_names,
                             get_ugytipusok=self.repo.list_ugytipusok)
        paned.add(self.list_panel, weight=1)
        paned.add(self.form, weight=2)
        # A panelek kezdeti megoszlása a kért magasságokból állna össze;
        # az első elrendezéskor a sávot a lista fölé, az ablak felső
        # harmadára állítjuk: a form az alsó kétharmadot kapja.
        self.paned = paned
        self._initial_sash_done = False
        paned.bind("<Configure>", self._on_paned_configure)

        self.form.clear()
        self.refresh_list()

    def _on_paned_configure(self, event):
        if not self._initial_sash_done and event.height > 200:
            self._initial_sash_done = True
            self.paned.sashpos(0, int(event.height / 3))

    # ------------------------------------------------------------------ menü

    def _build_menu(self):
        menubar = tk.Menu(self, tearoff=0)

        ugy_menu = tk.Menu(menubar, tearoff=0)
        ugy_menu.add_command(label="Új ügy", accelerator="Ctrl+N",
                             command=self.new_case)
        ugy_menu.add_command(label="Mentés", accelerator="Ctrl+S",
                             command=self.save_case)
        ugy_menu.add_command(label="Törlés", accelerator="Ctrl+D",
                             command=self.delete_case)
        ugy_menu.add_separator()
        ugy_menu.add_command(label="Lomtár", command=self.open_trash)
        menubar.add_cascade(label="Ügy", menu=ugy_menu)

        fajl_menu = tk.Menu(menubar, tearoff=0)
        fajl_menu.add_command(label="Adatmentés...", accelerator="Ctrl+B",
                              command=self.backup_data)
        fajl_menu.add_separator()
        fajl_menu.add_command(label="Kilépés", accelerator="Ctrl+Q",
                              command=self.quit_app)
        menubar.add_cascade(label="Szervíz", menu=fajl_menu)

        self.config(menu=menubar)
        for keys, command in (("<Control-n>", self.new_case),
                              ("<Control-s>", self.save_case),
                              ("<Control-d>", self.delete_case),
                              ("<Control-b>", self.backup_data),
                              ("<Control-q>", self.quit_app)):
            self.bind_all(keys, lambda _e, c=command: c())

    # --------------------------------------------------------------- műveletek

    def refresh_list(self):
        filter_panel = self.list_panel.filter_panel
        try:
            years = self.repo.list_years()
            rows = self.repo.list_cases(
                ev=filter_panel.year_filter(),
                keres=filter_panel.search_text())
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        filter_panel.update_years(years)
        self.list_panel.fill(rows)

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
        if self.current_id is not None and \
                data["datum"].year != self.form.case_ev():
            self._error(
                "Év nem módosítható",
                "A megbízás dátuma másik évre nem módosítható mentéssel,"
                " mert az ügyszám éve nem változhat.\n"
                "Az ügy másik évbe helyezéséhez használja a"
                " move_case.py karbantartó szkriptet.")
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
        try:
            self.repo.delete_case(self.current_id)
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        self.current_id = None
        self.form.clear()
        self.list_panel.clear_selection()
        self.refresh_list()

    # ------------------------------------------------------------------ lomtár

    def open_trash(self):
        if self._trash is None or not self._trash.winfo_exists():
            self._trash = TrashDialog(self, self._restore_case)
        self._trash.fill(self.repo.list_deleted())
        self._trash.deiconify()
        self._trash.lift()

    def _restore_case(self, case_id):
        if case_id is None:
            return
        try:
            self.repo.restore_case(case_id)
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        self.refresh_list()
        self._trash.fill(self.repo.list_deleted())

    # --------------------------------------------------------------- kilépés

    def quit_app(self):
        """Kilépés; el nem mentett módosítások esetén figyelmeztet."""
        if self._confirm_switch():
            self.destroy()

    # -------------------------------------------------------------- adatmentés

    def backup_data(self):
        """Az adatbázis teljes másolatának mentése fájlba."""
        alapnev = f"ugyek-backup-{datetime.now():%Y%m%d-%H%M}.db"
        path = filedialog.asksaveasfilename(
            parent=self, title="Adatmentés",
            defaultextension=".db", initialfile=alapnev,
            filetypes=[("SQLite adatbázis", "*.db"),
                       ("Minden fájl", "*.*")])
        if not path:
            return
        try:
            self.repo.backup_to(path)
        except (sqlite3.Error, OSError) as exc:
            self._error("Adatmentési hiba",
                        f"Nem sikerült elmenteni az adatokat:\n{exc}")
            return
        messagebox.showinfo("Adatmentés",
                            f"Az adatok mentve:\n{path}", parent=self)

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
