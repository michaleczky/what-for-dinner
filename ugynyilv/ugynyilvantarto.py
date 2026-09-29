#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ügyvédi iroda ügynyilvántartó alkalmazás.

Stdlib alapú (tkinter + sqlite3), külső csomag nem szükséges hozzá.
Az adatokat az alkalmazás könyvtárában ugyek.db fájlban tárolja.

Ügyszám: <év>/<sorszám> alakban, évenként újrainduló folyamatos sorszámozással
(2025/1, 2025/2, ...). Az ügyszám az első mentéskor kerül kiosztásra a
megbízás dátumának éve alapján, utána nem változik.
"""

import os
import sqlite3
from datetime import date, datetime

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except ModuleNotFoundError as exc:
    if exc.name in ("_tkinter", "tkinter"):
        raise SystemExit(
            "Hiba: a Python nem tartalmazza a Tk (tkinter) modult.\n"
            "Megoldasok:\n"
            "  - rendszer Pythonnal futtassa:  /usr/bin/python3 "
            "ugynyilvantarto.py\n"
            "  - vagy telepitse:  brew install python-tk@3.14"
        ) from exc
    raise

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ugyek.db")

RISK_LEVELS = ["", "alacsony", "közepes", "magas"]
DATE_FORMATS = ["%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d"]

# Ügylista oszlopai: (azonosito, cim, szelesseg)
LIST_COLUMNS = (
    ("ugyszam", "Ügyszám", 90),
    ("ugyfelek", "Ügyfelek", 260),
    ("datum", "Megbízás dátuma", 120),
    ("kockazat", "Kockázat", 90),
)


# ------------------------------------------------------------------- adatbázis

def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ugy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ev INTEGER NOT NULL,
            sorszam INTEGER NOT NULL,
            megbizas_datum TEXT NOT NULL,
            kockazat TEXT NOT NULL DEFAULT '',
            perszam TEXT NOT NULL DEFAULT '',
            megjegyzes TEXT NOT NULL DEFAULT '',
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
    conn.commit()
    return conn


def next_case_number(conn, ev):
    """Kiszabja a megadott ev kovetkezo sorszamat a sorszamlap alapjan."""
    row = conn.execute("SELECT utolso FROM evi_sorszamlap WHERE ev = ?",
                       (ev,)).fetchone()
    sorszam = (row["utolso"] if row else 0) + 1
    conn.execute("INSERT INTO evi_sorszamlap (ev, utolso) VALUES (?, ?)"
                 " ON CONFLICT(ev) DO UPDATE SET utolso = excluded.utolso",
                 (ev, sorszam))
    return sorszam


def parse_date(text):
    """Elfogadott dátumformátumok: 2025-03-15, 2025.03.15, 2025/03.15."""
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


# ------------------------------------------------------------- tkinter segédek

def set_entry(entry, value):
    entry.delete(0, "end")
    entry.insert(0, value)


def set_text(text_widget, value):
    text_widget.delete("1.0", "end")
    text_widget.insert("1.0", value)


def get_text(text_widget):
    return text_widget.get("1.0", "end").strip()


class App(tk.Tk):
    def __init__(self, conn):
        super().__init__()
        self.conn = conn
        self.current_id = None  # None = új ügy szerkesztése
        self.title("Ügynyilvántartó – ügyvédi iroda")
        self.minsize(1000, 600)
        self._build_ui()
        self.clear_form()
        self.refresh_list()

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        main = ttk.PanedWindow(self, orient="horizontal")
        main.pack(fill="both", expand=True, padx=8, pady=8)

        self._build_list(main)
        self._build_form(main)

    def _build_list(self, parent):
        left = ttk.Frame(parent)
        parent.add(left, weight=3)

        ttk.Label(left, text="Ügyek").pack(anchor="w")
        columns = [c[0] for c in LIST_COLUMNS]
        self.tree = ttk.Treeview(left, columns=columns, show="headings",
                                 selectmode="browse")
        for col_id, title, width in LIST_COLUMNS:
            self.tree.heading(col_id, text=title)
            self.tree.column(col_id, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(left, command=self.tree.yview,
                      orient="vertical").pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def _build_form(self, parent):
        right = ttk.Frame(parent, padding=8)
        parent.add(right, weight=2)
        right.columnconfigure(1, weight=1)

        # Ügyszám (csak megjelenítés, külön formázással)
        ttk.Label(right, text="Ügyszám:").grid(row=0, column=0, sticky="w")
        self.ugyszam_var = tk.StringVar(value="—")
        ttk.Label(right, textvariable=self.ugyszam_var,
                  font=("", 11, "bold")).grid(row=0, column=1, sticky="w")

        self.datum_entry = ttk.Entry(right)
        self._form_row(right, 1, "Megbízás dátuma:", self.datum_entry)
        ttk.Label(right, text="(pl. 2025.03.15)",
                  foreground="gray").grid(row=2, column=1, sticky="w")

        ugyfel_frame = self._build_client_editor(right)
        self._form_row(right, 3, "Ügyfelek:", ugyfel_frame, sticky="ew")

        self.kockazat_var = tk.StringVar(value="")
        self._form_row(right, 4, "Kockázat:", ttk.Combobox(
            right, textvariable=self.kockazat_var,
            values=RISK_LEVELS, state="readonly"))

        self.perszam_text = tk.Text(right, height=2, wrap="word")
        self._form_row(right, 5, "Perszámok:", self.perszam_text)

        self.megjegyzes_text = tk.Text(right, height=6, wrap="word")
        self._form_row(right, 6, "Megjegyzés:", self.megjegyzes_text,
                       rowspan=2)

        self._build_buttons(right)

    def _form_row(self, parent, row, label, widget,
                  sticky="ew", rowspan=1):
        """Egy cimke + widget sor az adatlap gridjeben."""
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w",
                                           pady=(8, 0))
        widget.grid(row=row, column=1, sticky=sticky, pady=(8, 0),
                    rowspan=rowspan)

    def _build_client_editor(self, parent):
        frame = ttk.Frame(parent)
        frame.columnconfigure(0, weight=1)
        self.ugyfel_list = tk.Listbox(frame, height=4, exportselection=False)
        self.ugyfel_list.grid(row=0, column=0, sticky="ew")
        ttk.Button(frame, text="Eltávolít",
                   command=self.remove_client).grid(row=0, column=1,
                                                    sticky="ns",
                                                    padx=(4, 0))
        self.uj_ugyfel_entry = ttk.Entry(frame)
        self.uj_ugyfel_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.uj_ugyfel_entry.bind("<Return>", lambda _e: self.add_client())
        ttk.Button(frame, text="Hozzáad",
                   command=self.add_client).grid(row=1, column=1,
                                                 sticky="ew", padx=(4, 0),
                                                 pady=(4, 0))
        return frame

    def _build_buttons(self, parent):
        btns = ttk.Frame(parent)
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        for i, (title, command) in enumerate((
                ("Új ügy", self.new_case),
                ("Mentés", self.save_case),
                ("Törlés", self.delete_case))):
            btns.columnconfigure(i, weight=1)
            ttk.Button(btns, text=title, command=command).grid(
                row=0, column=i, sticky="ew",
                padx=0 if i == 0 else 4)

    # --------------------------------------------------------------- műveletek

    def refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.conn.execute("""
            SELECT u.id, u.ev, u.sorszam, u.megbizas_datum, u.kockazat,
                   (SELECT GROUP_CONCAT(nev, '; ')
                      FROM ugyfel WHERE ugy_id = u.id ORDER BY nev
                  ) AS ugyfelek
            FROM ugy u
            ORDER BY u.ev DESC, u.sorszam DESC
        """).fetchall()
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                f"{row['ev']}/{row['sorszam']}",
                row["ugyfelek"] or "",
                row["megbizas_datum"],
                row["kockazat"]))

    def clear_form(self):
        self.current_id = None
        self.ugyszam_var.set("— (mentéskor kiosztásra kerül)")
        set_entry(self.datum_entry, date.today().isoformat())
        self.ugyfel_list.delete(0, "end")
        set_entry(self.uj_ugyfel_entry, "")
        self.kockazat_var.set("")
        set_text(self.perszam_text, "")
        set_text(self.megjegyzes_text, "")
        self.tree.selection_remove(self.tree.selection())
        self._saved_state = self._current_state()

    def new_case(self):
        if not self._confirm_switch():
            return
        self.clear_form()

    def _form_values(self):
        """Az adatlap aktualis tartalma, normalizalva."""
        return {
            "datum": parse_date(self.datum_entry.get()),
            "clients": [c.strip() for c in
                        self.ugyfel_list.get(0, "end") if c.strip()],
            "kockazat": self.kockazat_var.get(),
            "perszam": get_text(self.perszam_text),
            "megjegyzes": get_text(self.megjegyzes_text),
        }

    def _current_state(self):
        return tuple(self._form_values().values())

    def _error(self, title, message):
        messagebox.showerror(title, message, parent=self)

    def _confirm_switch(self):
        """True, ha valthatunk ugyat; Figyelmeztet el nem mentett
        modositasok eseten (Igen = ment, Nem = eldob, Megse = marad)."""
        if self._current_state() == self._saved_state:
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
            # Sikertelen mentes (pl. hibas datum) eseten maradjunk az ugyon.
            return self._current_state() == self._saved_state
        return True

    def on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        case_id = int(sel[0])
        if case_id == self.current_id:
            return
        if not self._confirm_switch():
            # A valtas megszakitasa: visszaallitjuk az eredeti kijelolest.
            if self.current_id is not None and self.tree.exists(
                    str(self.current_id)):
                self.tree.selection_set(str(self.current_id))
            else:
                self.tree.selection_remove(sel)
            return
        self._load_case(case_id)

    def _load_case(self, case_id):
        row = self.conn.execute(
            "SELECT ev, sorszam, megbizas_datum, kockazat, perszam, megjegyzes"
            " FROM ugy WHERE id = ?", (case_id,)).fetchone()
        clients = [r["nev"] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ? ORDER BY nev",
            (case_id,))]
        self.current_id = case_id
        self.ugyszam_var.set(f"{row['ev']}/{row['sorszam']}")
        set_entry(self.datum_entry, row["megbizas_datum"])
        self.ugyfel_list.delete(0, "end")
        if clients:
            self.ugyfel_list.insert(0, *clients)
        self.kockazat_var.set(row["kockazat"])
        set_text(self.perszam_text, row["perszam"])
        set_text(self.megjegyzes_text, row["megjegyzes"])
        self._saved_state = self._current_state()

    def add_client(self):
        name = self.uj_ugyfel_entry.get().strip()
        if name:
            self.ugyfel_list.insert("end", name)
            set_entry(self.uj_ugyfel_entry, "")

    def remove_client(self):
        for index in reversed(self.ugyfel_list.curselection()):
            self.ugyfel_list.delete(index)

    def save_case(self):
        data = self._form_values()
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
            if self.current_id is None:
                ev = data["datum"].year
                sorszam = next_case_number(self.conn, ev)
                cur = self.conn.execute(
                    "INSERT INTO ugy (ev, sorszam, megbizas_datum, kockazat,"
                    " perszam, megjegyzes) VALUES (?, ?, ?, ?, ?, ?)",
                    (ev, sorszam, data["datum"].isoformat(), data["kockazat"],
                     data["perszam"], data["megjegyzes"]))
                case_id = cur.lastrowid
            else:
                case_id = self.current_id
                self.conn.execute(
                    "UPDATE ugy SET megbizas_datum = ?, kockazat = ?,"
                    " perszam = ?, megjegyzes = ? WHERE id = ?",
                    (data["datum"].isoformat(), data["kockazat"],
                     data["perszam"], data["megjegyzes"], case_id))
                self.conn.execute("DELETE FROM ugyfel WHERE ugy_id = ?",
                                  (case_id,))
            self.conn.executemany(
                "INSERT INTO ugyfel (ugy_id, nev) VALUES (?, ?)",
                [(case_id, c) for c in data["clients"]])
            self.conn.commit()
        except sqlite3.Error as exc:
            self.conn.rollback()
            self._error("Adatbázis hiba", str(exc))
            return
        self.refresh_list()
        self._load_case(case_id)
        self.tree.selection_set(str(case_id))
        self.tree.focus(str(case_id))
        self.tree.see(str(case_id))

    def delete_case(self):
        if self.current_id is None:
            messagebox.showinfo("Törlés", "Először válasszon ki egy ügyet.",
                                parent=self)
            return
        if not messagebox.askyesno(
                "Törlés megerősítése",
                f"Biztosan törli a(z) {self.ugyszam_var.get()} számú ügyet?",
                parent=self):
            return
        self.conn.execute("DELETE FROM ugy WHERE id = ?", (self.current_id,))
        self.conn.commit()
        self.clear_form()
        self.refresh_list()


def main():
    app = App(connect())
    app.mainloop()


if __name__ == "__main__":
    main()
