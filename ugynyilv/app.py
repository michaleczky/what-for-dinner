#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alkalmazás-réteg: a főablak, amely összefogja a GUI-t és az adatréteget.

A CaseManagerApp tartalmazza az eseménykezelést (ügy kiválasztása,
szerkesztés dialógusablakban, mentés, törlés, el nem mentett
módosítások figyelmeztetése) és a CaseRepository-n keresztül éri el
az adatokat.
"""

import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from gui import (BUTTON_ICONS, CaseFormDialog, CaseListPanel,
                 CaseNumberDialog, CasePreviewPanel, TrashDialog,
                 icon_button, load_icon)
from reporting import case_list_html, open_report
from style import setup_style


class CaseManagerApp(tk.Tk):
    def __init__(self, repo):
        super().__init__()
        setup_style(self)
        self.repo = repo
        self.current_id = None  # None = új ügy szerkesztése
        self._editor = None
        self._fixer = None
        self._fixer_case_id = None
        self._trash = None
        self.title("Ügynyilvántartó – ügyvédi iroda")
        self.minsize(900, 500)
        self._build_menu()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

        main = ttk.Frame(self, padding=8)
        main.pack(fill="both", expand=True)
        ikonok = {cim: load_icon(fajl) for cim, fajl in BUTTON_ICONS}
        self._button_icons = ikonok  # referencia az image-ekhez

        self.list_panel = CaseListPanel(main, self._on_list_select,
                                        self.refresh_list)
        self.list_panel.pack(fill="both", expand=True)
        self.list_panel.tree.bind("<Double-1>",
                                  lambda _e: self.edit_selected())

        # Műveleti gombok a lista alá.
        gombsor = ttk.Frame(main)
        gombsor.pack(side="bottom", fill="x", pady=(8, 0))
        self.edit_button = icon_button(gombsor, "Módosít",
                                       self.edit_selected, ikonok)
        self.edit_button.pack(side="left")
        self.new_button = icon_button(gombsor, "Új ügy", self.new_case,
                                      ikonok)
        self.new_button.pack(side="left", padx=(8, 0))
        self.delete_button = icon_button(gombsor, "Törlés",
                                         self.delete_case, ikonok)
        self.delete_button.pack(side="left", padx=(8, 0))
        self.main_buttons = (self.edit_button, self.new_button,
                             self.delete_button)

        # A Lomtár gomb ugyanabban a sorban, jobbra zártan marad.
        self.trash_button = icon_button(gombsor, "Lomtár", self.open_trash,
                                        ikonok)
        self.trash_button.pack(side="right")

        # Előnézeti panel a lista és a gombsor közé: a kijelölt ügy
        # listában nem látszó adatai.
        self.preview_panel = CasePreviewPanel(main)
        self.preview_panel.pack(side="bottom", fill="x", pady=(4, 0))

        self.refresh_list()
        self._update_action_buttons()

    # ------------------------------------------------------------------ menü

    def _build_menu(self):
        menubar = tk.Menu(self, tearoff=0)

        ugy_menu = tk.Menu(menubar, tearoff=0)
        ugy_menu.add_command(label="Új ügy", accelerator="Ctrl+N",
                             command=self.new_case)
        ugy_menu.add_command(label="Módosít", accelerator="Ctrl+M",
                             command=self.edit_selected)
        ugy_menu.add_command(label="Mentés", accelerator="Ctrl+S",
                             command=self.save_case)
        ugy_menu.add_command(label="Törlés", accelerator="Ctrl+D",
                             command=self.delete_case)
        ugy_menu.add_command(label="Nyomtatás", accelerator="Ctrl+P",
                             command=self.print_list)
        ugy_menu.add_separator()
        ugy_menu.add_command(label="Lomtár", command=self.open_trash)
        menubar.add_cascade(label="Ügy", menu=ugy_menu)

        fajl_menu = tk.Menu(menubar, tearoff=0)
        fajl_menu.add_command(label="Adatmentés...", accelerator="Ctrl+B",
                              command=self.backup_data)
        fajl_menu.add_command(label="Ügyszám javítása...",
                              command=self.fix_case_number)
        self._fix_menu_index = fajl_menu.index("end")
        fajl_menu.add_separator()
        fajl_menu.add_command(label="Kilépés", accelerator="Ctrl+Q",
                              command=self.quit_app)
        menubar.add_cascade(label="Szervíz", menu=fajl_menu)

        self.config(menu=menubar)
        # A Szervíz menü Ügyszám javítása... pontja a kijelölést és az
        # ügy évét követi; a mutatóját a _update_action_buttons állítja.
        self._szerviz_menu = fajl_menu
        for keys, command in (("<Control-n>", self.new_case),
                              ("<Control-m>", self.edit_selected),
                              ("<Control-s>", self.save_case),
                              ("<Control-d>", self.delete_case),
                              ("<Control-p>", self.print_list),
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
        self._update_action_buttons()
        self._update_preview()

    def _on_list_select(self):
        """Kijelölés változásakor frissül a gombsor állapota és az
        előnézeti panel."""
        self._update_action_buttons()
        self._update_preview()

    def _update_preview(self):
        case_id = self.list_panel.selected_id()
        if case_id is None:
            self.preview_panel.clear()
            return
        try:
            row, _clients = self.repo.get_case(case_id)
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        self.preview_panel.fill(row)

    def _update_action_buttons(self):
        """A Módosít és Törlés gombok csak kijelölt ügynél, az Ügyszám
        javítása... menüpont csak korábbi évi kijelölt ügynél aktív."""
        van_kijeloles = self.list_panel.selected_id() is not None
        allapot = ["!disabled"] if van_kijeloles else ["disabled"]
        self.edit_button.state(allapot)
        self.delete_button.state(allapot)
        javithato = False
        if van_kijeloles:
            ugyszam = self.list_panel.selected_ugyszam()
            javithato = (ugyszam is not None
                         and ugyszam[0] < datetime.now().year)
        self._szerviz_menu.entryconfigure(
            self._fix_menu_index,
            state="normal" if javithato else "disabled")

    def edit_selected(self):
        """A kijelölt ügy szerkesztése a dialógusablakban."""
        case_id = self.list_panel.selected_id()
        if case_id is None:
            messagebox.showinfo("Módosítás",
                                "Először válasszon ki egy ügyet.",
                                parent=self)
            return
        if not self._confirm_switch():
            # A váltás megszakítása: visszaállítjuk az eredeti kijelölést.
            if (self.current_id is not None
                    and self.list_panel.has(self.current_id)):
                self.list_panel.select(self.current_id)
            return
        self._open_editor()
        self._load_case(case_id)

    def new_case(self):
        if not self._confirm_switch():
            return
        self._open_editor()
        self.current_id = None
        self._editor.form.clear()
        self._editor.title("Új ügy")

    def save_case(self):
        if self._editor is None or not self._editor.winfo_exists():
            return
        form = self._editor.form
        data = form.values()
        if data["datum"] is None:
            self._error(
                "Hibás dátum",
                "A megbízás dátuma hiányzik vagy hibás formátumú.\n"
                "Elfogadott formátumok: 2025-03-15, 2025.03.15,"
                " 2025.03.15., 20250315.")
            return
        if not data["clients"]:
            self._error("Hiányzó adat",
                        "Legalább egy ügyfélnevet adjon meg.")
            return
        if self.current_id is not None and \
                data["datum"].year != form.case_ev():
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
        case_id = self.list_panel.selected_id()
        if case_id is None:
            messagebox.showinfo("Törlés",
                                "Először válasszon ki egy ügyet.",
                                parent=self)
            return
        ugyszam = self.list_panel.tree.item(str(case_id), "values")[0]
        if not messagebox.askyesno(
                "Törlés megerősítése",
                f"Biztosan törli a(z) {ugyszam} számú ügyet?\n"
                "Az ügy a Lomtárba kerül, onnan visszaállítható.",
                parent=self):
            return
        try:
            self.repo.delete_case(case_id)
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        # Ha a szerkesztő épp ezt az ügyet tartja nyitva, zárjuk be.
        if (self._editor is not None and self._editor.winfo_exists()
                and self.current_id == case_id):
            self._editor.destroy()
            self._editor = None
        self.current_id = None
        self.refresh_list()

    # ------------------------------------------------- ügyszám javítása

    def fix_case_number(self):
        """A kijelölt ügy sorszámának javítása; csak korábbi évi ügy
        esetén érhető el (a menüpont is csak akkor aktív)."""
        case_id = self.list_panel.selected_id()
        if case_id is None:
            messagebox.showinfo("Ügyszám javítása",
                                "Először válasszon ki egy ügyet.",
                                parent=self)
            return
        ugyszam = self.list_panel.selected_ugyszam()
        if ugyszam is None:
            self._error("Ügyszám javítása",
                        "A kijelölt ügy ügyszáma nem értelmezhető.")
            return
        ev, sorszam = ugyszam
        if ev >= datetime.now().year:
            messagebox.showinfo(
                "Ügyszám javítása",
                f"A(z) {ev}/{sorszam} ügy a jelenlegi évben van; az"
                " ügyszám csak korábbi években javítható.", parent=self)
            return
        if not self._confirm_switch():
            return
        if self._fixer is not None and self._fixer.winfo_exists():
            self._fixer.destroy()
        self._fixer_case_id = case_id
        self._fixer = CaseNumberDialog(self, ev, sorszam,
                                       self._save_case_number)
        self._fixer.lift()

    def _save_case_number(self, uj_sorszam):
        """A javító dialógus Mentése: a sorszám cseréje, majd a lista
        és a nyitott szerkesztő frissítése."""
        case_id = self._fixer_case_id
        try:
            ev, sorszam = self.repo.change_case_number(case_id, uj_sorszam)
        except ValueError as exc:
            self._error("Ügyszám javítása", str(exc))
            return
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        if self._fixer is not None and self._fixer.winfo_exists():
            self._fixer.destroy()
        self.refresh_list()
        self.list_panel.select(case_id)
        # Ha a szerkesztő épp ezt az ügyet tartja nyitva, frissüljön a
        # látható ügyszáma és a címsora.
        if (self._editor is not None and self._editor.winfo_exists()
                and self.current_id == case_id):
            self._load_case(case_id)

    # ------------------------------------------------------ szerkesztő ablak

    def _open_editor(self):
        """A szerkesztő dialógus megnyitása, vagy meglévő
        újrahasznosítása."""
        if self._editor is None or not self._editor.winfo_exists():
            self._editor = CaseFormDialog(
                self, self.save_case, self.close_editor,
                get_client_names=self.repo.list_client_names,
                get_ugytipusok=self.repo.list_ugytipusok)
        self._editor.deiconify()
        self._editor.lift()

    def close_editor(self):
        """A szerkesztő bezárása; el nem mentett módosítások esetén
        figyelmeztet."""
        if self._editor is None or not self._editor.winfo_exists():
            return
        if not self._confirm_switch():
            return
        self._editor.destroy()
        self._editor = None
        self.current_id = None

    def _load_case(self, case_id):
        row, clients = self.repo.get_case(case_id)
        self.current_id = case_id
        self._editor.form.load(f"{row['ev']}/{row['sorszam']}", row, clients)
        self._editor.title(f"Ügy szerkesztése – {row['ev']}/{row['sorszam']}")
        self.list_panel.select(case_id)

    # --------------------------------------------------------------- nyomtatás

    def print_list(self):
        """Az ügylista HTML-jelentése a böngészőben.

        A jelentés a képernyőn látható ügyeket tartalmazza (a szűrés
        és a választott rendezés szerint); minden listasor alatti
        részletblokk az ügy többi adatát mutatja. A böngésző
        nyomtatási előnézetéből nyomtatható vagy menthető PDF-be.
        """
        ids = self.list_panel.visible_ids()
        if not ids:
            messagebox.showinfo(
                "Nyomtatás",
                "A lista üres, nincs nyomtatható ügy.", parent=self)
            return
        ugyek = []
        try:
            for case_id in ids:
                row, clients = self.repo.get_case(case_id)
                ugyek.append({
                    "ugyszam": f"{row['ev']}/{row['sorszam']}",
                    "ugyfelek": ", ".join(clients),
                    "ugytipus": row["ugytipus"],
                    "datum": row["megbizas_datum"],
                    "reszletek": (
                        ("Kockázat", row["kockazat"]),
                        ("JÜB", "igen" if row["jub"] else None),
                        ("Irattár hely", row["irattar_hely"]),
                        ("Eljárás száma", row["perszam"]),
                        ("Tényleges tulajdonos",
                         row["tenyleges_tulajdonos"]),
                        ("Kiemelt közszereplő v. hozzátartozója",
                         row["kkozszereplo"]),
                        ("Megjegyzés", row["megjegyzes"]),
                    ),
                })
        except sqlite3.Error as exc:
            self._error("Adatbázis hiba", str(exc))
            return
        filter_panel = self.list_panel.filter_panel
        feltetelek = []
        if filter_panel.year_filter():
            feltetelek.append(f"év: {filter_panel.year_filter()}")
        if filter_panel.search_text():
            feltetelek.append(f"keresés: {filter_panel.search_text()}")
        feltetelek.append(f"{datetime.now():%Y.%m.%d}")
        html = case_list_html(
            ugyek,
            cim="Ügynyilvántartó – ügyek listája",
            alcim=" · ".join(feltetelek))
        open_report(html, fajlnev="ugylista.html")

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

    def _confirm_switch(self):
        """True, ha válthatunk ügyet; figyelmeztet el nem mentett
        módosítások esetén (Igen = ment, Nem = eldob, Mégse = marad)."""
        if (self._editor is None or not self._editor.winfo_exists()
                or not self._editor.form.is_modified()):
            return True
        valasz = messagebox.askyesnocancel(
            "Nem mentett módosítások",
            "A szerkesztett ügy el nem mentett módosításokat tartalmaz.\n"
            "Szeretné menteni, mielőtt továbblép?",
            parent=self._editor)
        if valasz is None:
            return False
        if valasz:
            self.save_case()
            # Sikertelen mentés (pl. hibás dátum) esetén maradjunk az ügyön.
            return not self._editor.form.is_modified()
        return True

    def _error(self, title, message):
        messagebox.showerror(title, message,
                             parent=self._editor if self._editor is not None
                             and self._editor.winfo_exists() else self)
