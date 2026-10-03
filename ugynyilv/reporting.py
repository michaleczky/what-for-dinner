#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Nyomtatható jelentések: a listák HTML-ben, a böngészőben.

A jelentések egyszerű, önstílusozott HTML-oldalak: az alkalmazás
ideiglenes fájlba írja őket, és megnyitja az alapértelmezett
böngészőben. A nyomtatási előnézet, lapszámozás, margók és a
„Mentés PDF-ként” a böngésző feladata – ezeket nem érdemes (és
stdlib-eszközökkel nem is lehet érdemben) újraimplementálni.

A színek a style.PALETTE-ből jönnek, így a nyomtatvány az app
megjelenéséhez igazodik.
"""

import html
import os
import tempfile
import webbrowser

from style import PALETTE

# Üres cella jelölése a nyomtatványon.
URES_CELLA = "–"


def case_list_html(oszlopok, sorok, cim="Ügyek listája", alcim=""):
    """Ügylista-jelentés HTML-ként.

    oszlopok: az oszlopok címkéi a lista sorrendjében; sorok: a
    képernyőn látható sorok értékei, ugyanabban a sorrendben (így a
    nyomtatvány a felhasználó által választott rendezést is
    követi); alcim: a szűrési feltételek és a keltezés. Az üres
    cellák helyén „–” áll, minden szöveg HTML-re escape-elve kerül
    a lapra.
    """
    fejlec = "".join(f"<th>{html.escape(str(cimke))}</th>"
                    for cimke in oszlopok)
    sorok_html = os.linesep.join(
        "<tr>" + "".join(
            f"<td>{html.escape(ertek if ertek else URES_CELLA)}</td>"
            for ertek in sor) + "</tr>"
        for sor in sorok)
    p = PALETTE
    return f"""<!DOCTYPE html>
<html lang="hu">
<head>
<meta charset="utf-8">
<title>{html.escape(cim)}</title>
<style>
@page {{ size: A4 landscape; margin: 12mm; }}
body {{ font-family: "Segoe UI", Ubuntu, "DejaVu Sans", sans-serif;
       color: {p["text"]}; }}
h1 {{ font-size: 15pt; margin: 0; }}
.alcim {{ color: {p["muted"]}; font-size: 9.5pt; margin: 1mm 0 5mm; }}
table {{ border-collapse: collapse; width: 100%; font-size: 9.5pt; }}
th {{ text-align: left; padding: 2mm 2.5mm; background: {p["heading"]};
     color: {p["muted"]}; border-bottom: 0.5mm solid {p["border"]}; }}
td {{ padding: 1.6mm 2.5mm; vertical-align: top;
     border-bottom: 0.2mm solid {p["border"]}; }}
tbody tr:nth-child(even) {{ background: {p["stripe"]}; }}
.lablec {{ color: {p["muted"]}; font-size: 8.5pt; margin-top: 4mm; }}
</style>
</head>
<body>
<h1>{html.escape(cim)}</h1>
<div class="alcim">{html.escape(alcim)}</div>
<table>
<thead><tr>{fejlec}</tr></thead>
<tbody>
{sorok_html}
</tbody>
</table>
<div class="lablec">Összesen: {len(sorok)} ügy</div>
</body>
</html>
"""


def open_report(html_szoveg, fajlnev="jelentes.html"):
    """A jelentés fájlba írása és megnyitása a böngészőben.

    A fájl a rendszer ideiglenes könyvtárába kerül, mindig ugyanarra
    a névre (felülírással), így nem gyűlnek fel ideiglenes
    fájlok. Visszaadja a fájl elérési útját.
    """
    path = os.path.join(tempfile.gettempdir(), "ugynyilv-" + fajlnev)
    with open(path, "w", encoding="utf-8") as fajl:
        fajl.write(html_szoveg)
    webbrowser.open("file://" + path)
    return path
