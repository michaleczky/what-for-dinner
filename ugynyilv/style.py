#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Megjelenés-réteg: színpaletta és a ttk stílusok beállítása.

A setup_style az alkalmazás gyökérablakán hívandó meg egyszer; a ttk
stílusok az adott Tcl-értelmező minden ablakára érvényesek. Az egész
alkalmazás színvilága a PALETTE szótárban egy helyen szerkeszthető; a
GUI-osztályok a widget-specifikus színekhez (pl. sávozás) ugyanebből
olvassák.
"""

import tkinter as tk
from tkinter import ttk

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
    "heading": "#eef0f4",
}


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
    style.configure("Treeview.Heading", background=p["heading"],
                    foreground=p["muted"], relief="flat", padding=(8, 4))
    style.map("Treeview.Heading", background=[("active", "#e3e7ee")])
    style.configure("TScrollbar", background=p["border"],
                     troughcolor=p["bg"], bordercolor=p["bg"],
                     arrowcolor=p["muted"], relief="flat")
    style.map("TScrollbar", background=[("active", "#c4cad3")])
