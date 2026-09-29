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


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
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
    sorszam = (row[0] if row else 0) + 1
    conn.execute("INSERT INTO evi_sorszamlap (ev, utolso) VALUES (?, ?)"
                 " ON CONFLICT(ev) DO UPDATE SET utolso = excluded.utolso",
                 (ev, sorszam))
    return sorszam


def parse_date(text):
    """Elfogadott dátumformátumok: 2025-03-15, 2025.03.15, 2025/03/15."""
    text = text.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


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

        # --- Bal oldal: ügylista -------------------------------------------
        left = ttk.Frame(main)
        main.add(left, weight=3)

        ttk.Label(left, text="Ügyek").pack(anchor="w")
        columns = ("ugyszam", "ugyfelek", "datum", "kockazat")
        self.tree = ttk.Treeview(left, columns=columns, show="headings",
                                 selectmode="browse")
        self.tree.heading("ugyszam", text="Ügyszám")
        self.tree.heading("ugyfelek", text="Ügyfelek")
        self.tree.heading("datum", text="Megbízás dátuma")
        self.tree.heading("kockazat", text="Kockázat")
        self.tree.column("ugyszam", width=90, anchor="w")
        self.tree.column("ugyfelek", width=260, anchor="w")
        self.tree.column("datum", width=120, anchor="w")
        self.tree.column("kockazat", width=90, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(left, command=self.tree.yview,
                      orient="vertical").pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

        # --- Jobb oldal: adatlap ------------------------------------------
        right = ttk.Frame(main, padding=8)
        main.add(right, weight=2)

        right.columnconfigure(1, weight=1)

        ttk.Label(right, text="Ügyszám:").grid(row=0, column=0, sticky="w")
        self.ugyszam_var = tk.StringVar(value="—")
        ttk.Label(right, textvariable=self.ugyszam_var,
                  font=("", 11, "bold")).grid(row=0, column=1, sticky="w")

        ttk.Label(right, text="Megbízás dátuma:").grid(row=1, column=0,
                                                       sticky="w", pady=(8, 0))
        self.datum_entry = ttk.Entry(right)
        self.datum_entry.grid(row=1, column=1, sticky="ew", pady=(8, 0))
        ttk.Label(right, text="(pl. 2025.03.15)",
                  foreground="gray").grid(row=2, column=1, sticky="w")

        ttk.Label(right, text="Ügyfelek:").grid(row=3, column=0, sticky="nw",
                                                pady=(8, 0))
        ugyfel_frame = ttk.Frame(right)
        ugyfel_frame.grid(row=3, column=1, sticky="ew", pady=(8, 0))
        ugyfel_frame.columnconfigure(0, weight=1)
        self.ugyfel_list = tk.Listbox(ugyfel_frame, height=4, exportselection=False)
        self.ugyfel_list.grid(row=0, column=0, sticky="ew")
        ugyfel_btns = ttk.Frame(ugyfel_frame)
        ugyfel_btns.grid(row=0, column=1, sticky="ns", padx=(4, 0))
        ttk.Button(ugyfel_btns, text="Eltávolít",
                   command=self.remove_client).pack(fill="x")

        self.uj_ugyfel_entry = ttk.Entry(ugyfel_frame)
        self.uj_ugyfel_entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.uj_ugyfel_entry.bind("<Return>", lambda e: self.add_client())
        ttk.Button(ugyfel_frame, text="Hozzáad",
                   command=self.add_client).grid(row=1, column=1,
                                                 sticky="ew", padx=(4, 0),
                                                 pady=(4, 0))

        ttk.Label(right, text="Kockázat:").grid(row=4, column=0, sticky="w",
                                                pady=(8, 0))
        self.kockazat_var = tk.StringVar(value="")
        ttk.Combobox(right, textvariable=self.kockazat_var,
                     values=RISK_LEVELS, state="readonly").grid(
            row=4, column=1, sticky="ew", pady=(8, 0))

        ttk.Label(right, text="Perszámok:").grid(row=5, column=0, sticky="nw",
                                                pady=(8, 0))
        self.perszam_text = tk.Text(right, height=2, wrap="word")
        self.perszam_text.grid(row=5, column=1, sticky="ew", pady=(8, 0))

        ttk.Label(right, text="Megjegyzés:").grid(row=6, column=0, sticky="nw",
                                                pady=(8, 0))
        self.megjegyzes_text = tk.Text(right, height=6, wrap="word")
        self.megjegyzes_text.grid(row=6, column=1, sticky="ew", pady=(8, 0),
                                  rowspan=2)

        btns = ttk.Frame(right)
        btns.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        for i in range(3):
            btns.columnconfigure(i, weight=1)
        ttk.Button(btns, text="Új ügy", command=self.new_case).grid(
            row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(btns, text="Mentés", command=self.save_case).grid(
            row=0, column=1, sticky="ew", padx=4)
        ttk.Button(btns, text="Törlés", command=self.delete_case).grid(
            row=0, column=2, sticky="ew", padx=(4, 0))

    # --------------------------------------------------------------- műveletek

    def refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        rows = self.conn.execute("""
            SELECT u.id, u.ev, u.sorszam, u.megbizas_datum, u.kockazat,
                   (SELECT GROUP_CONCAT(nev, '; ')
                      FROM ugyfel WHERE ugy_id = u.id ORDER BY nev)
            FROM ugy u
            ORDER BY u.ev DESC, u.sorszam DESC
        """).fetchall()
        for r in rows:
            self.tree.insert("", "end", iid=str(r[0]), values=(
                f"{r[1]}/{r[2]}", r[5] or "", r[3], r[4]))

    def clear_form(self):
        self.current_id = None
        self.ugyszam_var.set("— (mentéskor kiosztásra kerül)")
        self.datum_entry.delete(0, "end")
        self.datum_entry.insert(0, date.today().isoformat())
        self.ugyfel_list.delete(0, "end")
        self.uj_ugyfel_entry.delete(0, "end")
        self.kockazat_var.set("")
        self.perszam_text.delete("1.0", "end")
        self.megjegyzes_text.delete("1.0", "end")
        self.tree.selection_remove(self.tree.selection())
        self._saved_state = self._current_state()

    def new_case(self):
        if not self._confirm_switch():
            return
        self.clear_form()

    def _current_state(self):
        return (
            self.datum_entry.get().strip(),
            tuple(self.ugyfel_list.get(i).strip()
                  for i in range(self.ugyfel_list.size())),
            self.kockazat_var.get(),
            self.perszam_text.get("1.0", "end").strip(),
            self.megjegyzes_text.get("1.0", "end").strip(),
        )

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
        clients = [r[0] for r in self.conn.execute(
            "SELECT nev FROM ugyfel WHERE ugy_id = ? ORDER BY nev",
            (case_id,))]
        self.current_id = case_id
        self.ugyszam_var.set(f"{row[0]}/{row[1]}")
        self.datum_entry.delete(0, "end")
        self.datum_entry.insert(0, row[2])
        self.ugyfel_list.delete(0, "end")
        for name in clients:
            self.ugyfel_list.insert("end", name)
        self.kockazat_var.set(row[3])
        self.perszam_text.delete("1.0", "end")
        self.perszam_text.insert("1.0", row[4])
        self.megjegyzes_text.delete("1.0", "end")
        self.megjegyzes_text.insert("1.0", row[5])
        self._saved_state = self._current_state()

    def add_client(self):
        name = self.uj_ugyfel_entry.get().strip()
        if name:
            self.ugyfel_list.insert("end", name)
            self.uj_ugyfel_entry.delete(0, "end")

    def remove_client(self):
        for index in reversed(self.ugyfel_list.curselection()):
            self.ugyfel_list.delete(index)

    def _form_data(self):
        datum = parse_date(self.datum_entry.get())
        clients = [self.ugyfel_list.get(i).strip()
                   for i in range(self.ugyfel_list.size())]
        return {
            "datum": datum,
            "clients": [c for c in clients if c],
            "kockazat": self.kockazat_var.get(),
            "perszam": self.perszam_text.get("1.0", "end").strip(),
            "megjegyzes": self.megjegyzes_text.get("1.0", "end").strip(),
        }

    def save_case(self):
        data = self._form_data()
        if data["datum"] is None:
            messagebox.showerror(
                "Hibás dátum",
                "A megbízás dátuma hiányzik vagy hibás formátumú.\n"
                "Elfogadott formátumok: 2025-03-15, 2025.03.15, 2025/03/15.",
                parent=self)
            return
        if not data["clients"]:
            messagebox.showerror(
                "Hiányzó adat", "Legalább egy ügyfélnevet adjon meg.",
                parent=self)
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
            messagebox.showerror("Adatbázis hiba", str(exc), parent=self)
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
