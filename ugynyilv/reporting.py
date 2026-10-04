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
import shlex
import shutil
import subprocess
import tempfile
import webbrowser

from style import PALETTE

# Ismert böngészők, ha a rendszertársítás nem mondja meg az
# alapértelmezettet (ebben a sorrendben keresve).
ISMERT_BONGESZOK = ("librewolf", "firefox", "chromium",
                    "chromium-browser", "google-chrome", "epiphany")

# Üres cella jelölése a nyomtatványon.
URES_CELLA = "–"


# A jelentés listasorának oszlopai; az ügy többi adata a sor
# alatti részletblokkban jelenik meg.
OSZLOPOK = ("Ügyszám", "Ügyfelek", "Ügytípus", "Megbízás")


def case_list_html(ugyek, cim="Ügyek listája", alcim=""):
    """Ügylista-jelentés HTML-ként, soronkénti részletblokkal.

    ugyek: az ügyek adatai a képernyő sorrendjében (így a nyomtatvány
    a felhasználó által választott rendezést is követi),
    ügy-szótáranként:

        {"ugyszam": ..., "ugyfelek": ..., "ugytipus": ...,
         "datum": ..., "reszletek": ((cimke, ertek), ...)}

    A reszletek a listasor alatti, kisebb betűs blokkban jelennek
    meg; az üres értékek kimaradnak, az egészen üres blokk és az
    üres cellák helyén „–” áll. alcim: a szűrési feltételek és a
    keltezés. Minden szöveg HTML-re escape-elve kerül a lapra.
    """
    fejlec = "".join(f"<th>{html.escape(cimke)}</th>"
                    for cimke in OSZLOPOK)
    blokkok = []
    for i, ugy in enumerate(ugyek):
        sav = " paros" if i % 2 else ""
        sor = "".join(
            f"<td>{html.escape(ertek if ertek else URES_CELLA)}</td>"
            for ertek in (ugy["ugyszam"], ugy["ugyfelek"],
                          ugy["ugytipus"], ugy["datum"]))
        reszlet = _reszletek_html(ugy["reszletek"])
        blokkok.append(
            f'<tr class="sor{sav}">{sor}</tr>\n'
            f'<tr class="reszlet{sav}">'
            f'<td colspan="{len(OSZLOPOK)}">{reszlet}</td></tr>')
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
td {{ padding: 1.6mm 2.5mm; vertical-align: top; }}
tr.sor td {{ border-bottom: none; }}
tr.reszlet td {{ font-size: 8.5pt; color: {p["muted"]};
                padding: 0.8mm 2.5mm 2.2mm;
                border-bottom: 0.2mm solid {p["border"]}; }}
tr.paros td {{ background: {p["stripe"]}; }}
.lablec {{ color: {p["muted"]}; font-size: 8.5pt; margin-top: 4mm; }}
</style>
</head>
<body>
<h1>{html.escape(cim)}</h1>
<div class="alcim">{html.escape(alcim)}</div>
<table>
<thead><tr>{fejlec}</tr></thead>
<tbody>
{os.linesep.join(blokkok)}
</tbody>
</table>
<div class="lablec">Összesen: {len(ugyek)} ügy</div>
</body>
</html>
"""


def _reszletek_html(reszletek):
    """A soronkénti részletblokk HTML-töredéke.

    A címke–érték párok „·”-val elválasztva sorakoznak; az üres
    értékek kimaradnak, az egészen üres blokk helyén „–” áll. A
    többsoros értékek (pl. Megjegyzés) sortörései megmaradnak.
    """
    elemek = []
    for cimke, ertek in reszletek:
        if not ertek:
            continue
        szoveg = html.escape(ertek).replace("\n", "<br>")
        elemek.append(f"<strong>{html.escape(cimke)}:</strong> {szoveg}")
    return " · ".join(elemek) if elemek else URES_CELLA


def open_report(html_szoveg, fajlnev="jelentes.html"):
    """A jelentés fájlba írása és megnyitása a böngészőben.

    A böngészőt explicit módon indítjuk: a text/html fájl-
    társítást más program (pl. e-book szerkesztő) is elnyelheti,
    ezért először a rendszer böngészője (x-scheme-handler/http
    társítás) indul, majd egy ismert böngésző, legvégül marad a
    webbrowser (xdg-open). A fájl a rendszer ideiglenes
    könyvtárába kerül, mindig ugyanarra a névre (felülírással),
    így nem gyűlnek fel ideiglenes fájlok. Visszaadja a fájl
    elérési útját.
    """
    path = os.path.join(tempfile.gettempdir(), "ugynyilv-" + fajlnev)
    with open(path, "w", encoding="utf-8") as fajl:
        fajl.write(html_szoveg)
    url = "file://" + path
    parancs = _default_browser_command() or _known_browser()
    if parancs:
        try:
            # A böngésző kimenete ne a mi stdoutunkra menjen
            # (terminálból indítva ne zavarja a konzolkimenetet).
            subprocess.Popen(parancs + [url],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return path
        except OSError:
            pass
    webbrowser.open(url)
    return path


def _default_browser_command():
    """A rendszer alapértelmezett böngészőjének indítási parancsa.

    Az x-scheme-handler/http társítás adja a valódi böngészőt (a
    text/html társítást más program is elnyelheti); a hozzá
    tartozó .desktop fájl Exec= sorából állítjuk elő a parancsot.
    Nem található böngésző esetén None.
    """
    try:
        eredmeny = subprocess.run(
            ["xdg-mime", "query", "default", "x-scheme-handler/http"],
            capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    desktop = (eredmeny.stdout or "").strip()
    if not desktop:
        return None
    for konyvtar in ("/usr/share/applications",
                     "/usr/local/share/applications",
                     os.path.expanduser("~/.local/share/applications")):
        fajl = os.path.join(konyvtar, desktop)
        if os.path.isfile(fajl):
            return _desktop_exec(fajl)
    return None


def _desktop_exec(desktop_fajl):
    """A .desktop fájl első Exec= sorából származó parancs.

    A %u/%f mezőkódok kikerülnek, így a böngésző megbízhatóan
    indul; hibás vagy hiányzó bejegyzés esetén None.
    """
    try:
        with open(desktop_fajl, encoding="utf-8") as fajl:
            for sor in fajl:
                if not sor.startswith("Exec="):
                    continue
                reszek = shlex.split(sor[len("Exec="):].strip())
                reszek = [resz for resz in reszek
                          if not resz.startswith("%")]
                if reszek:
                    return reszek
    except OSError:
        pass
    return None


def _known_browser():
    """Ismert böngésző futtatható fájlja, ha telepítve van."""
    for nev in ISMERT_BONGESZOK:
        eleres = shutil.which(nev)
        if eleres:
            return [eleres]
    return None
