#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GUI-réteg: önálló widget-osztályok.

- CaseListPanel: ügyek listája treeview-val
- CasePreviewPanel: a kijelölt ügy listában nem látszó adatai
- CaseForm: adatlap az ügy adataival, a mentett állapot nyilvántartásával
- CaseFormDialog: az adatlap saját dialógusablaka
- ClientEditor: ügyfélnevek szerkesztése
"""

import os
import tkinter as tk
from tkinter import ttk
from datetime import date

from database import fold_text, parse_date

RISK_LEVELS = ["", "alacsony", "normál", "fokozott"]
DEFAULT_RISK_LEVEL = "alacsony"

# Kiemelt közszereplő v. hozzátartozója: legördülő értékei.
KKOZSZEREPL_VALUES = ["igen", "nem"]

# Ügylista oszlopai: (azonosito, cim, szelesseg)
LIST_COLUMNS = (
    ("ugyszam", "Ügyszám", 90),
    ("ugyfelek", "Ügyfelek", 390),
    ("ugytipus", "Ügytípus", 160),
    ("datum", "Megbízás", 100),
    ("kockazat", "Kockázat", 90),
    ("jub", "JÜB", 50),
    ("irattar_hely", "Irattár hely", 160),
)


# ------------------------------------------------------------- megjelenés

# Színpaletta: a modern megjelenés alapértelmezett színeit a
# setup_style alkalmazza a ttk stílusokra.
PALETTE = {
    "bg": "#f4f5f7",
    "card": "#ffffff",
    "border": "#d8dce3",
    "text": "#1f2430",
    "muted": "#6b7280",
    "accent": "#2563eb",
    "accent_active": "#1d4ed8",
    "accent_disabled": "#a7bde8",
    "danger": "#b91c1c",
    "danger_bg": "#fdecea",
    "danger_active": "#f9d8d4",
    "select": "#dbeafe",
    "stripe": "#f7f9fc",
}

# Az Ügyfelek névmezőjének placeholder szövege.
CLIENT_PLACEHOLDER = "Új ügyfél neve…"


def setup_style(root):
    """Modern megjelenés a teljes alkalmazásra: clam téma + paletta.

    Az alkalmazás gyökérablakán hívandó meg egyszer; a ttk stílusok
    az adott Tcl-értelmező minden ablakára érvényesek. Hiányzó clam
    téma esetén a rendszer témán marad.
    """
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    p = PALETTE
    root.configure(background=p["bg"])
    style.configure(".", background=p["bg"], foreground=p["text"],
                    bordercolor=p["border"], lightcolor=p["card"],
                    darkcolor=p["border"], troughcolor=p["bg"])
    style.configure("TFrame", background=p["bg"])
    style.configure("TLabel", background=p["bg"], foreground=p["text"])
    style.configure("TLabelframe", background=p["bg"],
                    bordercolor=p["border"], lightcolor=p["bg"],
                    darkcolor=p["border"], relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=p["bg"],
                    foreground=p["text"])
    style.configure("TEntry", fieldbackground=p["card"],
                    bordercolor=p["border"], insertcolor=p["text"],
                    padding=(6, 4))
    style.map("TEntry",
              bordercolor=[("focus", p["accent"])],
              lightcolor=[("focus", p["card"])])
    style.configure("TCombobox", fieldbackground=p["card"],
                    bordercolor=p["border"], arrowcolor=p["muted"],
                    padding=(6, 4))
    style.map("TCombobox",
              fieldbackground=[("readonly", p["card"])],
              bordercolor=[("focus", p["accent"])])
    style.configure("TButton", background=p["card"], bordercolor=p["border"],
                    lightcolor=p["card"], darkcolor=p["border"],
                    padding=(12, 5))
    style.map("TButton",
              background=[("disabled", p["bg"]),
                          ("active", "#eef1f5")],
              bordercolor=[("focus", p["accent"])])
    style.configure("Accent.TButton", background=p["accent"],
                    foreground="#ffffff")
    style.map("Accent.TButton",
              background=[("disabled", p["accent_disabled"]),
                          ("pressed", "#1e40af"),
                          ("active", p["accent_active"])],
              foreground=[("disabled", "#f1f5fb")])
    style.configure("Danger.TButton", background=p["danger_bg"],
                    foreground=p["danger"])
    style.map("Danger.TButton",
              background=[("disabled", p["bg"]),
                          ("active", p["danger_active"])],
              foreground=[("disabled", p["muted"])])
    style.configure("TCheckbutton", background=p["bg"], focuscolor=p["bg"])
    style.map("TCheckbutton", background=[("active", p["bg"])])
    style.configure("Treeview", background=p["card"],
                    fieldbackground=p["card"], bordercolor=p["border"],
                    lightcolor=p["card"], darkcolor=p["border"],
                    rowheight=26)
    style.map("Treeview",
              background=[("selected", p["select"])],
              foreground=[("selected", p["text"])])
    style.configure("Treeview.Heading", background="#eef0f4",
                    foreground=p["muted"], relief="flat", padding=(8, 4))
    style.map("Treeview.Heading", background=[("active", "#e3e7ee")])
    style.configure("TScrollbar", background=p["border"],
                     troughcolor=p["bg"], bordercolor=p["bg"],
                     arrowcolor=p["muted"], relief="flat")
    style.map("TScrollbar", background=[("active", "#c4cad3")])


def set_entry(entry, value):
    entry.delete(0, "end")
    entry.insert(0, value)


def set_text(text_widget, value):
    text_widget.delete("1.0", "end")
    text_widget.insert("1.0", value)


def get_text(text_widget):
    return text_widget.get("1.0", "end").strip()


# Ügyfélnév-javaslatok maximális száma a legördülő listában.
MAX_SUGGESTIONS = 20

# A javaslatlista ennyi ms múlva zárul be, ha a névmező elveszti a
# fókuszt (a kattintás így még elfér).
POPUP_HIDE_MS = 150


# Gombikonok: 32 px-es PNG fájlok az icons/ könyvtárból – a WooFunction
# (Liam McKay, GPL) és a Koloria (GraphicRating) ikoncsomagból.
ICONS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "icons")
BUTTON_ICONS = (
    ("Új ügy", "add-icon.png"),
    ("Mentés", "save-icon.png"),
    ("Törlés", "close-icon.png"),
    ("Lomtár", "trash-icon.png"),
    ("Módosít", "pencil-icon.png"),
    ("Bezár", "close-icon.png"),
)


def load_icon(name):
    """A gombikon PNG-je az icons/ könyvtárból; hiányzó fájl esetén
    None, ekkor a gomb csak szöveggel jelenik meg."""
    path = os.path.join(ICONS_DIR, name)
    if not os.path.exists(path):
        return None
    return tk.PhotoImage(file=path)


def icon_button(parent, title, command, icons, style="TButton"):
    """Ikonos gomb; az ikonok szótárát a hívónak életben kell
    tartania (a Tkinter az image-referenciát nem őrzi meg)."""
    btn = ttk.Button(parent, text=title, command=command, style=style)
    ikon = icons.get(title)
    if ikon:
        btn.configure(image=ikon, compound="left")
    return btn


class FilterPanel(ttk.Frame):
    """Szűrőpanel az ügylista fölé: év + szabad szöveges keresés.

    A keresés az ügyfelek nevében, a megjegyzésben és a perszámokban
    keres; mindkét vezérlő változásakor a konstruktornak átadott
    visszahívás fut le.
    """

    MINDEN_EV = "minden év"

    def __init__(self, parent, on_change):
        super().__init__(parent)
        ttk.Label(self, text="Év:").pack(side="left")
        self.ev_var = tk.StringVar(value=self.MINDEN_EV)
        self.ev_box = ttk.Combobox(self, textvariable=self.ev_var,
                                   values=[self.MINDEN_EV],
                                   state="readonly", width=10)
        self.ev_box.pack(side="left", padx=(4, 12))
        self.ev_box.bind("<<ComboboxSelected>>", lambda _e: on_change())
        ttk.Label(self, text="Keresés:").pack(side="left")
        self.keres_entry = ttk.Entry(self)
        self.keres_entry.pack(side="left", fill="x", expand=True, padx=4)
        self.keres_entry.bind("<KeyRelease>", lambda _e: on_change())
        self.keres_entry.bind("<Escape>", lambda _e: self.clear(on_change))

    def clear(self, on_change):
        set_entry(self.keres_entry, "")
        on_change()

    def update_years(self, years):
        values = [self.MINDEN_EV] + [str(ev) for ev in years]
        self.ev_box["values"] = values
        if self.ev_var.get() not in values:
            self.ev_var.set(self.MINDEN_EV)

    def year_filter(self):
        ev = self.ev_var.get()
        return int(ev) if ev.isdigit() else None

    def search_text(self):
        return self.keres_entry.get().strip() or None


class CasePreviewPanel(ttk.LabelFrame):
    """Előnézeti panel: a listában kijelölt ügy olyan adatai, amelyek
    az ügyek listájának oszlopaiban nem látszanak.

    A bal oldali oszlopban az egysoros mezők (eljárás száma, tényleges
    tulajdonos, kiemelt közszereplő), a jobb oldali oszlopban a
    Megjegyzés szerepel, így a több soros szöveg is olvasható marad.
    A fill(row) a repo.get_case által adott ügy-sort tölti be, a
    clear() kijelölés nélkül üríti a mezőket. Az üres értékek helyén
    „—” jel megjelenik.
    """

    def __init__(self, parent):
        super().__init__(parent, text="Előnézet", padding=(8, 4))
        self.perszam_var = tk.StringVar(value="")
        self.tulajdonos_var = tk.StringVar(value="")
        self.kkozszereplo_var = tk.StringVar(value="")
        self.megjegyzes_var = tk.StringVar(value="")

        # Bal oldali oszlop: egysoros mezők.
        self.bal_panel = ttk.Frame(self)
        self.bal_panel.pack(side="left", fill="both", expand=True)
        self.bal_panel.columnconfigure(1, weight=1)
        self._values = (
            ("Eljárás száma:", self.perszam_var),
            ("Tényleges tulajdonos:", self.tulajdonos_var),
            ("Kiemelt közszereplő v. hozzátartozója:", self.kkozszereplo_var))
        for i, (cimke, var) in enumerate(self._values):
            ttk.Label(self.bal_panel, text=cimke).grid(
                row=i, column=0, sticky="w", padx=(0, 8))
            ttk.Label(self.bal_panel, textvariable=var,
                      wraplength=300).grid(row=i, column=1, sticky="w")
        self.perszam_label = self.bal_panel.grid_slaves(row=0, column=1)[0]

        # Jobb oldali oszlop: a Megjegyzés külön, tördelve.
        self.jobb_panel = ttk.Frame(self)
        self.jobb_panel.pack(side="left", fill="both", expand=True)
        ttk.Label(self.jobb_panel, text="Megjegyzés:").pack(anchor="w")
        self.megjegyzes_label = ttk.Label(
            self.jobb_panel, textvariable=self.megjegyzes_var,
            wraplength=300, justify="left")
        self.megjegyzes_label.pack(anchor="nw", fill="x")

        # A hosszú szövegek tördelése kövesse az oszlopok szélességét.
        self.bal_panel.bind("<Configure>", self._on_configure)
        self.jobb_panel.bind("<Configure>", self._on_configure)

    def _on_configure(self, event):
        if event.widget is self.bal_panel:
            cimkek = max(w.winfo_reqwidth()
                         for w in self.bal_panel.grid_slaves(column=0))
            hatar = max(150, event.width - cimkek - 16)
            for child in self.bal_panel.grid_slaves(column=1):
                child.configure(wraplength=hatar)
        else:
            self.megjegyzes_label.configure(
                wraplength=max(150, event.width))

    def fill(self, row):
        self.perszam_var.set(row["perszam"] or "—")
        self.tulajdonos_var.set(row["tenyleges_tulajdonos"] or "—")
        self.kkozszereplo_var.set(row["kkozszereplo"] or "—")
        self.megjegyzes_var.set(row["megjegyzes"] or "—")

    def clear(self):
        for _cimke, var in self._values:
            var.set("—")
        self.megjegyzes_var.set("—")


class CaseListPanel(ttk.Frame):
    """Ügyek listája treeview-val, fölötte szűrőpanellel.

    A kijelölés megváltozásáról a konstruktornak átadott visszahívást
    értesíti; a kijelölt ügyet a selected_id() adja vissza. Az
    oszlopfejlécre kattintva a lista az adott oszlop szerint
    rendezhető; ismételt kattintásra a sorrend megfordul (ügyszámnál
    az év mindig csökkenő marad, csak a sorszám iránya fordul meg).
    """

    def __init__(self, parent, on_select, on_filter):
        super().__init__(parent)
        self.filter_panel = FilterPanel(self, on_filter)
        self.filter_panel.pack(fill="x", pady=(0, 4))
        ttk.Label(self, text="Ügyek").pack(anchor="w")
        columns = [c[0] for c in LIST_COLUMNS]
        self.tree = ttk.Treeview(self, columns=columns, show="headings",
                                 selectmode="browse")
        # Aktuális rendezés: oszlopazonosító és csökkenő-e a sorrend.
        self._sort_col = None
        self._sort_desc = False
        for col_id, title, width in LIST_COLUMNS:
            self.tree.heading(col_id, text=title,
                              command=lambda c=col_id: self.sort_by(c))
            self.tree.column(col_id, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(self, command=self.tree.yview,
                      orient="vertical").pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: on_select())

    def fill(self, rows):
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                f"{row['ev']}/{row['sorszam']}",
                row["ugyfelek"] or "",
                row["ugytipus"],
                row["megbizas_datum"],
                row["kockazat"],
                "x" if row["jub"] else "",
                row["irattar_hely"] or ""))
        self._apply_sort()

    def sort_by(self, col_id):
        """Rendezés az oszlop szerint; ugyanarra a fejlécre újból
        kattintva a sorrend megfordul. Ügyszámnál az év mindig
        csökkenő marad (újabb év felül), az irányváltás csak a
        sorszámokra vonatkozik."""
        if self._sort_col == col_id:
            self._sort_desc = not self._sort_desc
        else:
            self._sort_col = col_id
            self._sort_desc = False
        self._apply_sort()

    def _sort_key(self, iid):
        """Egy sor rendezési kulcsa a látható oszlopértékből."""
        value = self.tree.set(iid, self._sort_col)
        if self._sort_col == "ugyszam":
            # A „év/sorszám” alak numerikus rendezésre bontva. A
            # nyilvántartás konvenciója szerint az év mindig csökkenő
            # (újabb év felül); a kattintással váltott irány csak a
            # sorszámokra vonatkozik.
            ev, _, sorszam = value.partition("/")
            try:
                ev, sorszam = int(ev), int(sorszam)
            except ValueError:
                return (1, 0, 0, value)
            return (0, -ev, sorszam if not self._sort_desc else -sorszam)
        # Szöveges oszlopok: ékezet- és kis/nagybetű-mentesen.
        return (0, fold_text(value))

    def _apply_sort(self):
        """A sorok sorrendbe rakása; a fill() után is ez tartja meg
        a felhasználó által választott rendezést. Az üres oszlopérték
        mindig a lista végére kerül."""
        if self._sort_col is None:
            return
        items = self.tree.get_children("")
        rendezesre = [iid for iid in items
                      if self.tree.set(iid, self._sort_col)]
        uresek = [iid for iid in items
                  if not self.tree.set(iid, self._sort_col)]
        # Ügyszámnál az irány a kulcsban már benne van (az év mindig
        # csökkenő), a többi oszlopnál az egész rendezés fordul meg.
        reverse = self._sort_desc and self._sort_col != "ugyszam"
        for iid in (sorted(rendezesre, key=self._sort_key,
                           reverse=reverse) + uresek):
            self.tree.move(iid, "", "end")

    def selected_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def has(self, case_id):
        return self.tree.exists(str(case_id))

    def select(self, case_id):
        if not self.tree.exists(str(case_id)):
            return
        self.tree.selection_set(str(case_id))
        self.tree.focus(str(case_id))
        self.tree.see(str(case_id))

    def clear_selection(self):
        self.tree.selection_remove(self.tree.selection())


class _SuggestionPopup:
    """A beviteli mező alatti keret nélküli javaslatlista.

    Soha nem kap fókuszt, így a gépelés a beviteli mezőben
    folytatódik; a kattintás a kiválasztott nevet az on_accept
    visszahívásnak adja át.
    """

    def __init__(self, owner, on_accept):
        self._on_accept = on_accept
        self._visible = False
        self._hide_job = None
        self.top = tk.Toplevel(owner)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.listbox = tk.Listbox(self.top, exportselection=False,
                                 activestyle="none",
                                 highlightthickness=1,
                                 highlightbackground=PALETTE["border"],
                                 highlightcolor=PALETTE["accent"],
                                 relief="flat",
                                 selectbackground=PALETTE["accent"],
                                 selectforeground="#ffffff")
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<ButtonRelease-1>", self._on_click)

    def _on_click(self, event):
        index = self.listbox.nearest(event.y)
        box = self.listbox.bbox(index) if index is not None and \
            index < self.listbox.size() else None
        # Csak akkor fogadunk kattintást, ha az ténylegesen egy sorra esett.
        if box and box[1] <= event.y <= box[1] + box[3]:
            self._on_accept(self.listbox.get(index))

    def show(self, names, entry):
        """Megjeleníti a neveket a beviteli mező alatt (üres lista
        esetén elrejti)."""
        if not names:
            self.hide()
            return
        self.listbox.delete(0, "end")
        self.listbox.insert(0, *names)
        self.listbox.configure(height=min(len(names), MAX_SUGGESTIONS))
        self.listbox.configure(
            width=min(60, max(24, len(max(names, key=len)) + 2)))
        self._set_active(0)
        x = entry.winfo_rootx()
        y = entry.winfo_rooty() + entry.winfo_height()
        self.top.wm_geometry(f"+{x}+{y}")
        self.top.deiconify()
        self.top.lift()
        self._visible = True

    def hide(self):
        if self._hide_job is not None:
            self.top.after_cancel(self._hide_job)
            self._hide_job = None
        self.top.withdraw()
        self._visible = False

    def schedule_hide(self):
        """Késleltetett elrejtés fókuszváltáskor, hogy a lista egyik
        elemére kattintás még elférjen."""
        self.cancel_hide()
        self._hide_job = self.top.after(POPUP_HIDE_MS, self.hide)

    def visible(self):
        return self._visible

    def move(self, delta):
        """A kijelölt javaslat léptetése le/fel; nem záródik körbe."""
        if not self._visible:
            return
        size = self.listbox.size()
        index = self.listbox.index("active") + delta
        if 0 <= index < size:
            self._set_active(index)

    def _set_active(self, index):
        self.listbox.selection_clear(0, "end")
        self.listbox.activate(index)
        self.listbox.selection_set(index)
        self.listbox.see(index)

    def active_text(self):
        """A kijelölt javaslat szövege (üres listánál None)."""
        if self._visible and self.listbox.size():
            return self.listbox.get("active")
        return None

    def cancel_hide(self):
        if self._hide_job is not None:
            self.top.after_cancel(self._hide_job)
            self._hide_job = None


class _SuggestionMixin:
    """Közös javaslatlista-viselkedés beviteli mezőkhöz.

    A keverő osztálynak kell: self.entry (beviteli mező), self.get_names
    (a javaslatokat adó visszahívás) és self._popup (_SuggestionPopup).
    Az Enter kezelését (_on_return) a konkrét mező határozza meg.
    """

    # Ezek a billentyűk nem váltanak ki javaslatfrissítést.
    _IGNORED_KEYS = {"Left", "Right", "Home", "End", "Prior", "Next",
                     "Shift_L", "Shift_R", "Control_L", "Control_R",
                     "Alt_L", "Alt_R", "Caps_Lock", "Return", "Escape",
                     "Tab", "Up", "Down"}

    def _matching_names(self):
        """A beírt töredékhez illeszkedő javaslatok."""
        names = self.get_names() if self.get_names else []
        text = fold_text(self.entry.get().strip())
        if text:
            names = [n for n in names if text in fold_text(n)]
        return names[:MAX_SUGGESTIONS]

    def _on_key(self, event):
        if event.keysym == "Down":
            if self._popup.visible():
                self._popup.move(1)
            else:
                self._popup.show(self._matching_names(), self.entry)
            return
        if event.keysym == "Up":
            if self._popup.visible():
                self._popup.move(-1)
            return
        if event.keysym in self._IGNORED_KEYS:
            return
        self._update_suggestions()

    def _update_suggestions(self):
        # Üres mezőnél csak akkor frissítünk, ha a lista már nyitva van
        # (a le nyíl vagy a Nevek gomb nyithatja meg a teljes listát).
        if not self.entry.get().strip() and not self._popup.visible():
            return
        self._popup.show(self._matching_names(), self.entry)

    def _toggle_popup(self):
        """A javaslatlista megnyitása/elzárása; üres mezőnél a teljes
        listát mutatja."""
        if self._popup.visible():
            self._popup.hide()
        else:
            self._popup.show(self._matching_names(), self.entry)
            self.entry.focus_set()

    def _on_escape(self, _event):
        if self._popup.visible():
            self._popup.hide()
            return "break"
        return None

    def _accept_suggestion(self, name):
        """A kiválasztott javaslat bekerül a mezőbe."""
        self._popup.cancel_hide()
        set_entry(self.entry, name)
        self._popup.hide()
        self.entry.focus_set()
        self.entry.icursor("end")

    def _notify_change(self):
        if self._on_change:
            self._on_change()

    def _bind_suggestions(self, entry):
        """A mező javaslatlista-kötéseinek felrakása."""
        entry.bind("<KeyRelease>", self._on_key)
        entry.bind("<Return>", self._on_return)
        entry.bind("<Escape>", self._on_escape)
        entry.bind("<FocusOut>", lambda _e: self._popup.schedule_hide())


class _TreeClientList:
    """Egynoszlopos Treeview lista a régi tk.Listbox API-jával.

    Kompatibilitási réteg a ClientEditorhez (és a meglévő tesztekhez):
    a listbox műveleteit (insert, delete, get, size, curselection,
    selection_set) valósítja meg sávozott sorokkal egy ttk.Treeview
    fölött, így a megjelenés követi a ttk stílusbeállításokat.
    """

    def __init__(self, parent, on_select=None, height=4):
        self.tree = ttk.Treeview(parent, show="", selectmode="extended",
                                 height=height, columns=("nev",))
        self.tree.column("nev", stretch=True, anchor="w", width=280)
        p = PALETTE
        # Sávozás; a kijelölt sor "sel" taget kap, mert a tag
        # háttérszíne felülírná a stílus kijelölésszínét.
        self.tree.tag_configure("even", background=p["card"])
        self.tree.tag_configure("odd", background=p["stripe"])
        self.tree.tag_configure("sel", background=p["select"],
                                foreground=p["text"])
        self._names = []
        self._on_select = on_select
        self._rebuilding = False
        self.tree.bind("<<TreeviewSelect>>", self._selection_changed)

    # ------------------------------------------------ listbox-kompatibilis API

    def insert(self, index, *nevek):
        if index == "end":
            hely = len(self._names)
        else:
            hely = max(0, min(int(index), len(self._names)))
        self._names[hely:hely] = list(nevek)
        self._rebuild()

    def delete(self, first, last=None):
        if last is None:
            last = first
        kezdo, veg = self._index(first), self._index(last)
        if kezdo >= 0 and veg >= kezdo:
            del self._names[kezdo:veg + 1]
            self._rebuild()

    def get(self, first, last=None):
        if last is None:
            return self._names[self._index(first)]
        return tuple(self._names[self._index(first):self._index(last) + 1])

    def size(self):
        return len(self._names)

    def curselection(self):
        return sorted(int(iid) for iid in self.tree.selection())

    def selection_set(self, index):
        self.tree.selection_set(str(int(index)))

    # ------------------------------------------------------------------ segédek

    def _index(self, value):
        """Listbox-index („end” = utolsó elem)."""
        if value == "end":
            return len(self._names) - 1
        return int(value)

    def _rebuild(self):
        """Sorok újraépítése; a kijelölést a nevek alapján őrzi meg."""
        kijelolt = {self.tree.item(iid, "values")[0]
                    for iid in self.tree.selection()}
        self._rebuilding = True
        try:
            for iid in self.tree.get_children(""):
                self.tree.delete(iid)
            for i, name in enumerate(self._names):
                iid = str(i)
                self.tree.insert("", "end", iid=iid, values=(name,),
                                 tags=("even",) if i % 2 == 0 else ("odd",))
                if name in kijelolt:
                    self.tree.selection_add(iid)
        finally:
            self._rebuilding = False
        self._restripe()
        self._selection_changed()

    def _restripe(self):
        """Sávozás frissítése; a kijelölt sorok sel taget kapnak."""
        selected = set(self.tree.selection())
        for i, iid in enumerate(self.tree.get_children("")):
            if iid in selected:
                tag = "sel"
            else:
                tag = "even" if i % 2 == 0 else "odd"
            self.tree.item(iid, tags=(tag,))

    def _selection_changed(self, _event=None):
        if not self._rebuilding:
            self._restripe()
        if self._on_select:
            self._on_select()


class ClientEditor(_SuggestionMixin, ttk.Frame):
    """Ügyfélnevek szerkesztése sávozott listával és vezérlőgombokkal.

    A lista egynoszlopos Treeview (a _TreeClientList réteg a régi
    listbox API-val). A névmező alatti javaslatlista gépelés közben
    felajánlja a már rögzített ügyfélnevek közül az illeszkedőket (a
    get_names visszahívás szolgáltatja a neveket, az illesztést a
    fold_text végzi), de a mező szabadon írható marad. A javaslatlista
    nem vesz el a fókuszt. A Hozzáad gomb csak kitöltött névmezőnél,
    az Eltávolít gomb csak kijelölt sornál aktív.
    """

    def __init__(self, parent, get_names=None, on_change=None):
        super().__init__(parent)
        self.get_names = get_names
        self._on_change = on_change
        self.columnconfigure(0, weight=1)
        self.listbox = _TreeClientList(self, on_select=self._update_buttons)
        self.listbox.tree.grid(row=0, column=0, sticky="ew")
        scrollbar = ttk.Scrollbar(self, orient="vertical",
                                  command=self.listbox.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.listbox.tree.config(yscrollcommand=scrollbar.set)
        self.remove_button = ttk.Button(self, text="Eltávolít",
                                        style="Danger.TButton",
                                        command=self.remove_selected)
        self.remove_button.grid(row=0, column=2, sticky="ns", padx=(4, 0))
        # Delete törli a kijelölt ügyfelet; dupla kattintásra a név
        # szerkesztésre kerül a mezőbe.
        self.listbox.tree.bind("<Delete>",
                               lambda _e: self.remove_selected())
        self.listbox.tree.bind("<Double-1>", self._edit_selected)
        self.entry = ttk.Entry(self)
        self.entry.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self._popup = _SuggestionPopup(self, self._accept_suggestion)
        self._bind_suggestions(self.entry)
        # Placeholder a névmezőben, amíg nincs kitöltve és nincs fókuszban.
        self.entry.bind("<FocusIn>", self._placeholder_hide, add=True)
        self.entry.bind("<FocusOut>", self._placeholder_show, add=True)
        self.names_button = ttk.Button(self, text="Nevek ▾",
                                       command=self._toggle_popup)
        self.names_button.grid(row=1, column=1, sticky="ns", padx=(4, 0),
                               pady=(4, 0))
        self.add_button = ttk.Button(self, text="Hozzáad",
                                     style="Accent.TButton",
                                     command=self.add)
        self.add_button.grid(row=1, column=2, sticky="ew", padx=(4, 0),
                             pady=(4, 0))
        # A gombok állapota a névmező tartalmát és a kijelölést
        # követi; StringVar-rel, hogy a programozott töltés is
        # frissítse őket.
        self._entry_var = tk.StringVar()
        self.entry.configure(textvariable=self._entry_var)
        self._entry_var.trace_add(
            "write", lambda *_args: self._update_buttons())
        self._placeholder_show()
        self._update_buttons()

    def _on_return(self, _event=None):
        """Enter: a kijelölt javaslat a mezőbe kerül (kiegészítés);
        ha a beírt név maga a kijelölt javaslat, rögtön felveszi."""
        name = self._popup.active_text()
        if name is not None and fold_text(name) != fold_text(
                self.entry.get()):
            self._accept_suggestion(name)
            return "break"
        self.add()
        return "break"

    # ------------------------------------------------------------- ügyfelek

    def names(self):
        return [n.strip() for n in self.listbox.get(0, "end") if n.strip()]

    def set_names(self, names):
        self.listbox.delete(0, "end")
        if names:
            self.listbox.insert(0, *names)

    def add(self):
        name = self._entry_text()
        # Ugyanaz a név (ékezet- és kis/nagybetű-mentesen) csak egyszer
        # kerül fel az ügyfél listájába.
        if name and all(fold_text(name) != fold_text(n)
                        for n in self.names()):
            self.listbox.insert("end", name)
        self.clear_entry()
        self._notify_change()

    def clear_entry(self):
        self._popup.hide()
        set_entry(self.entry, "")

    def remove_selected(self):
        for index in reversed(self.listbox.curselection()):
            self.listbox.delete(index)
        self._notify_change()

    def clear(self):
        self.listbox.delete(0, "end")
        self.clear_entry()

    # ------------------------------------------------------------- vezérlők

    def _toggle_popup(self):
        # A teljes névlista nyitása előtt a placeholder kerül le,
        # hogy ne szűrje a javaslatokat.
        self._placeholder_hide()
        super()._toggle_popup()

    def _entry_text(self):
        """A névmező tartalma, a placeholder nélkül."""
        text = self.entry.get().strip()
        return "" if text == CLIENT_PLACEHOLDER else text

    def _placeholder_show(self, _event=None):
        if not self.entry.get():
            set_entry(self.entry, CLIENT_PLACEHOLDER)
            self.entry.configure(foreground=PALETTE["muted"])

    def _placeholder_hide(self, _event=None):
        if self.entry.get() == CLIENT_PLACEHOLDER:
            set_entry(self.entry, "")
        self.entry.configure(foreground=PALETTE["text"])

    def _update_buttons(self):
        """Hozzáad csak kitöltött névmezőnél, Eltávolít csak
        kijelölt sornál aktív."""
        van_nev = bool(self._entry_text())
        self.add_button.state(["!disabled"] if van_nev else ["disabled"])
        van_kijeloles = bool(self.listbox.curselection())
        self.remove_button.state(["!disabled"] if van_kijeloles
                                 else ["disabled"])

    def _edit_selected(self, _event=None):
        """Dupla kattintás: a kijelölt név szerkesztésre a mezőbe."""
        kijelolt = self.listbox.curselection()
        if kijelolt:
            self._placeholder_hide()
            set_entry(self.entry, self.listbox.get(kijelolt[0]))
            self.entry.focus_set()
            self.entry.icursor("end")


class SuggestionEntry(_SuggestionMixin, ttk.Frame):
    """Szabad szöveges beviteli mező élő javaslatlistával (pl. Ügytípus).

    Gépelés közben a get_names visszahívás által adott értékekből
    javasol (legfeljebb MAX_SUGGESTIONS találat); a javaslat elfogadása
    nem kötelező, a mező szabadon írható.
    """

    def __init__(self, parent, get_names=None, on_change=None):
        super().__init__(parent)
        self.get_names = get_names
        self._on_change = on_change
        self.columnconfigure(0, weight=1)
        self.entry = ttk.Entry(self)
        self.entry.grid(row=0, column=0, sticky="ew")
        self._popup = _SuggestionPopup(self, self._accept_suggestion)
        self._bind_suggestions(self.entry)

    def _on_return(self, _event=None):
        """Enter: a kijelölt javaslat kiegészít; különben nem tesz
        semmit (egyetlen értékű mező)."""
        name = self._popup.active_text()
        if name is not None and fold_text(name) != fold_text(
                self.entry.get()):
            self._accept_suggestion(name)
        return "break"

    def _accept_suggestion(self, name):
        super()._accept_suggestion(name)
        self._notify_change()

    def get(self):
        return self.entry.get().strip()

    def set(self, text):
        self._popup.hide()
        set_entry(self.entry, text)


class CaseForm(ttk.Frame):
    """Adatlap az ügy adatainak szerkesztéséhez.

    Nyilvántartja az utolsó betöltött/mentett állapotot, így az
    is_modified() megmondja, van-e el nem mentett módosítás.
    """

    def __init__(self, parent, on_save, on_close,
                 get_client_names=None, get_ugytipusok=None):
        super().__init__(parent, padding=8)
        self.columnconfigure(1, weight=1)
        self._saved_state = None
        self._build(on_save, on_close, get_client_names,
                    get_ugytipusok)

    # ------------------------------------------------------------------ UI

    def _build(self, on_save, on_close,
               get_client_names=None, get_ugytipusok=None):
        # Ügyszám (csak megjelenítés, külön formázással)
        ttk.Label(self, text="Ügyszám:").grid(row=0, column=0, sticky="w")
        self.ugyszam_var = tk.StringVar(value="—")
        ugyadat_sor = ttk.Frame(self)
        ugyadat_sor.grid(row=0, column=1, sticky="ew")
        ttk.Label(ugyadat_sor, textvariable=self.ugyszam_var,
                  font=("", 11, "bold")).pack(side="left")
        ttk.Label(ugyadat_sor, text="Irattár hely:").pack(
            side="left", padx=(24, 4))
        self.irattar_hely_entry = ttk.Entry(ugyadat_sor)
        self.irattar_hely_entry.pack(side="left", fill="x", expand=True)

        self.datum_entry = ttk.Entry(self)
        self._row(1, "Megbízás dátuma:", self.datum_entry)
        ttk.Label(self, text="(pl. 2025.03.15)",
                  foreground="gray").grid(row=2, column=1, sticky="w")

        self.ugytipus_entry = SuggestionEntry(self, get_names=get_ugytipusok,
                                              on_change=self._on_change)
        self._row(3, "Ügytípus:", self.ugytipus_entry, sticky="ew")

        self.client_editor = ClientEditor(self, get_names=get_client_names,
                                          on_change=self._on_change)
        self._row(4, "Ügyfelek:", self.client_editor, sticky="ew")

        self.perszam_text = tk.Text(self, height=2, width=40, wrap="word")
        self._row(5, "Eljárás száma:", self.perszam_text)

        self.megjegyzes_text = tk.Text(self, height=6, width=40,
                                       wrap="word")
        self._row(6, "Megjegyzés:", self.megjegyzes_text, sticky="nsew",
                  rowspan=2)
        # A megjegyzés sora nyúlik a szabad helyre, így a gombsor az
        # ablak alján marad.
        self.rowconfigure(7, weight=1)

        # Kockázat és JÜB egy sorban, a Megjegyzés alatt.
        self.kockazat_var = tk.StringVar(value=DEFAULT_RISK_LEVEL)
        self.jub_var = tk.BooleanVar(value=False)
        also_sor = ttk.Frame(self)
        self._row(8, "", also_sor)
        ttk.Label(also_sor, text="Kockázat:").pack(side="left")
        ttk.Combobox(also_sor, textvariable=self.kockazat_var,
                     values=RISK_LEVELS, state="readonly",
                     width=max(len(sz) for sz in RISK_LEVELS)).pack(
            side="left", padx=(4, 24))
        ttk.Label(also_sor, text="JÜB:").pack(side="left")
        ttk.Checkbutton(also_sor, variable=self.jub_var).pack(
            side="left", padx=(4, 0))

        # Tényleges tulajdonos és kiemelt közszereplő egy sorban, a
        # Kockázat és JÜB sora alatt.
        self.kkozszereplo_var = tk.StringVar(value="nem")
        tulajdonos_sor = ttk.Frame(self)
        self._row(9, "", tulajdonos_sor)
        ttk.Label(tulajdonos_sor, text="Tényleges tulajdonos:").pack(
            side="left")
        self.tulajdonos_entry = ttk.Entry(tulajdonos_sor)
        self.tulajdonos_entry.pack(side="left", fill="x", expand=True,
                                   padx=(4, 24))
        ttk.Label(tulajdonos_sor,
                  text="Kiemelt közszereplő v. hozzátartozója:").pack(
            side="left")
        ttk.Combobox(tulajdonos_sor, textvariable=self.kkozszereplo_var,
                     values=KKOZSZEREPL_VALUES, state="readonly",
                     width=max(len(sz) for sz in KKOZSZEREPL_VALUES)).pack(
            side="left", padx=(4, 0))

        self._build_buttons(on_save, on_close)
        self._watch_changes()

    def _row(self, row, label, widget, sticky="ew", rowspan=1):
        """Egy címke + widget sor az adatlap gridjében."""
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w",
                                         pady=(8, 0))
        widget.grid(row=row, column=1, sticky=sticky, pady=(8, 0),
                    rowspan=rowspan)

    def _build_buttons(self, on_save, on_close):
        btns = ttk.Frame(self)
        btns.grid(row=10, column=0, columnspan=2, sticky="sew", pady=(12, 0))
        ikonok = {cim: load_icon(fajl) for cim, fajl in BUTTON_ICONS}
        self._button_icons = ikonok  # referencia az image-ekhez
        self.action_buttons = []
        for i, (title, command) in enumerate((
                ("Mentés", on_save),
                ("Bezár", on_close))):
            btns.columnconfigure(i, weight=1)
            btn = icon_button(btns, title, command, ikonok,
                              "Accent.TButton" if title == "Mentés"
                              else "TButton")
            btn.grid(row=0, column=i, sticky="ew",
                     padx=0 if i == 0 else 4)
            if title == "Mentés":
                self.save_button = btn
            self.action_buttons.append(btn)

    # --------------------------------------------------------------- tartalom

    def values(self):
        """Az adatlap aktuális tartalma, normalizálva."""
        return {
            "datum": parse_date(self.datum_entry.get()),
            "ugytipus": self.ugytipus_entry.get(),
            "clients": self.client_editor.names(),
            "kockazat": self.kockazat_var.get(),
            "perszam": get_text(self.perszam_text),
            "megjegyzes": get_text(self.megjegyzes_text),
            "jub": self.jub_var.get(),
            "tenyleges_tulajdonos": self.tulajdonos_entry.get().strip(),
            "kkozszereplo": self.kkozszereplo_var.get(),
            "irattar_hely": self.irattar_hely_entry.get().strip(),
        }

    def is_modified(self):
        return self._snapshot() != self._saved_state

    def case_ev(self):
        """A betöltött ügy éve (None = új ügy, a mentéskor kiosztásra
        kerülő év)."""
        return self._case_ev

    def _on_change(self, *_args):
        """A Mentés gomb állapotának frissítése a módosításokkor."""
        self._update_save_button()

    def _watch_changes(self):
        """Minden módosítható vezérlő jelzi a változást, így a Mentés
        gomb pontosan követi az el nem mentett módosításokat."""
        widgets = (self.datum_entry, self.ugytipus_entry.entry,
                   self.tulajdonos_entry, self.irattar_hely_entry,
                   self.perszam_text,
                   self.megjegyzes_text)
        for widget in widgets:
            for seq in ("<KeyRelease>", "<<Paste>>", "<<Cut>>",
                        "<<Clear>>"):
                widget.bind(seq, self._on_change, add=True)
        for var in (self.kockazat_var, self.jub_var, self.kkozszereplo_var):
            var.trace_add("write", self._on_change)

    def _update_save_button(self):
        """A Mentés gomb csak el nem mentett módosítás esetén
        kattintható."""
        self.save_button.state(["!disabled"] if self.is_modified()
                               else ["disabled"])

    def _snapshot(self):
        return tuple(self.values().values())

    def clear(self):
        """Üres adatlap új ügyhöz (ügyszám mentéskor kerül kiosztásra)."""
        self.ugyszam_var.set("— (mentéskor kiosztásra kerül)")
        self._case_ev = None
        set_entry(self.datum_entry, date.today().isoformat())
        self.ugytipus_entry.set("")
        self.client_editor.clear()
        self.kockazat_var.set(DEFAULT_RISK_LEVEL)
        self.jub_var.set(False)
        set_entry(self.tulajdonos_entry, "ugyanaz")
        set_entry(self.irattar_hely_entry, "")
        self.kkozszereplo_var.set("nem")
        set_text(self.perszam_text, "")
        set_text(self.megjegyzes_text, "")
        self._saved_state = self._snapshot()
        self._update_save_button()

    def load(self, ugyszam, row, clients):
        """Betölt egy ügyet; az állapot mentettként jelölődik."""
        self.ugyszam_var.set(ugyszam)
        self._case_ev = row["ev"]
        set_entry(self.datum_entry, row["megbizas_datum"])
        self.ugytipus_entry.set(row["ugytipus"])
        self.client_editor.set_names(clients)
        self.kockazat_var.set(row["kockazat"])
        self.jub_var.set(bool(row["jub"]))
        set_entry(self.tulajdonos_entry, row["tenyleges_tulajdonos"])
        set_entry(self.irattar_hely_entry, row["irattar_hely"])
        self.kkozszereplo_var.set(row["kkozszereplo"])
        set_text(self.perszam_text, row["perszam"])
        set_text(self.megjegyzes_text, row["megjegyzes"])
        self._saved_state = self._snapshot()
        self._update_save_button()


class CaseFormDialog(tk.Toplevel):
    """Szerkesztő dialógus: az ügy adatlapja külön ablakban.

    Az ablak bezárása (X gomb és a Bezár gomb egyaránt) az
    on_close visszahíváson át történik, így a hívó oldalon az el
    nem mentett módosítások kezelése is lefut. A Mentés gomb az
    on_save visszahívást hívja.
    """

    def __init__(self, parent, on_save, on_close,
                 get_client_names=None, get_ugytipusok=None):
        super().__init__(parent)
        self.title("Ügy szerkesztése")
        self.minsize(540, 560)
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", on_close)
        self.form = CaseForm(self, on_save, on_close,
                             get_client_names=get_client_names,
                             get_ugytipusok=get_ugytipusok)
        self.form.pack(fill="both", expand=True)


class TrashDialog(tk.Toplevel):
    """Lomtár: logikailag törölt ügyek listája.

    A restore visszahívás az ügy azonosítóját kapja; az adatok
    frissítéséről a fill() gondoskodik, azt a visszahívás után újra
    meg kell hívni.
    """

    def __init__(self, parent, on_restore):
        super().__init__(parent)
        self.title("Lomtár – törölt ügyek")
        self.minsize(520, 320)
        self.transient(parent)

        columns = ("ugyszam", "ugyfelek", "torles")
        self.tree = ttk.Treeview(self, columns=columns, show="headings",
                                 selectmode="browse")
        for col_id, title, width in (
                ("ugyszam", "Ügyszám", 90),
                ("ugyfelek", "Ügyfelek", 260),
                ("torles", "Törlés időpontja", 150)):
            self.tree.heading(col_id, text=title)
            self.tree.column(col_id, width=width, anchor="w")
        self.tree.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(self, command=self.tree.yview,
                      orient="vertical").pack(side="right", fill="y")

        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=6, pady=6)
        ttk.Button(btns, text="Visszaállít",
                   command=lambda: on_restore(self.selected_id())).pack(
            side="left", padx=(0, 4))
        ttk.Button(btns, text="Bezár", command=self.destroy).pack(
            side="right")

    def fill(self, rows):
        self.tree.delete(*self.tree.get_children())
        for row in rows:
            self.tree.insert("", "end", iid=str(row["id"]), values=(
                f"{row['ev']}/{row['sorszam']}",
                row["ugyfelek"] or "",
                row["torles_datuma"] or ""))

    def selected_id(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None
