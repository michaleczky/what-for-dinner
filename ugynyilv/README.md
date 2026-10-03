# Ügynyilvántartó – ügyvédi iroda

Egyszerű asztali alkalmazás ügyvédi irodák ügyeinek nyilvántartására.
Csak Python standard könyvtárakat használ (tkinter + sqlite3), külső csomag
nem szükséges hozzá.

## Telepítés és futtatás

Követelmény: **Python 3.8+** tkinterrel. Külső Python-csomagot nem kell
telepíteni – az alkalmazás csak a standard könyvtárat használja
(tkinter + sqlite3).

### Linux

A legtöbb disztribúcióban a Python alapból van, de a tkinter gyakran külön
csomag. Telepítse disztribúciója szerint:

```bash
# Debian / Ubuntu / Linux Mint
sudo apt install python3 python3-tk

# Fedora
sudo dnf install python3 python3-tkinter

# Arch Linux
sudo pacman -S python tk
```

Majd futtassa:

```bash
cd ugynyilv
python3 ugynyilvantarto.py
```

Megjegyzés: ha a `python3` a Homebrew/Linuxbrew-féle Pythonra mutat, és
hibát dob a `_tkinter` modullal, használja a rendszer Pythont:

```bash
/usr/bin/python3 ugynyilvantarto.py
```

vagy telepítse a Tk-ot: `brew install python-tk@3.14`

### macOS

A python.org-ról letöltött hivatalos telepítő tartalmazza a Tk-ot, külön
telepítés nem szükséges. Futtatás a Terminálból:

```bash
cd ugynyilv
python3 ugynyilvantarto.py
```

Ha a Pythont Homebrew-val telepítette (`brew install python`), a Tk-ot
külön kell hozzátenni:

```bash
brew install python-tk@3.14   # a Homebrew Python főverziójának megfelelően
python3 ugynyilvantarto.py
```

### Windows

1. Töltse le a Pythont a [python.org](https://www.python.org/downloads/)-ról
   és futtassa a telepítőt. A telepítés elején a
   **„Add python.exe to PATH”** opciót érdemes bejelölni; a
   **„tcl/tk and IDLE”** komponens alapból be van jelölve (ez tartalmazza
   a tkinter-t), ne kapcsolja ki.
2. Nyisson egy parancssort (cmd vagy PowerShell), lépjen a könyvtárba és
   indítsa:

```bat
cd ugynyilv
python ugynyilvantarto.py
```

(A `py` indító is használható: `py ugynyilvantarto.py`. Ha a `python`
parancsot nem találja, a PATH-ba vételét elmulasztotta – leg egyszerűbb
újrafuttatni a telepítőt a jelöléssel, vagy a `py` parancsot használni.)

### Az adatok tárolása

Az adatok a szkript melletti `ugyek.db` SQLite-adatbázisban tárolódnak –
a mappát másolva az adatbázis is átköltözik. Régebbi verziójú adatbázis
induláskor automatikusan migrálódik (a logikai törlés oszlopai
pótlódnak), a meglévő ügyek adatai nem változnak.

## Nyilvántartott adatok

| Mező | Típus | Megjegyzés |
|---|---|---|
| Ügyszám | automatikus | `<év>/<sorszám>` (2025/1, 2025/2, ...), évenként nulláról indul |
| Ügyfelek | névlista | ügyenként tetszőleges számú ügyfél |
| Megbízás dátuma | dátum | elfogadott formátumok: `2025-03-15`, `2025.03.15`, `2025/03.15` |
| Ügytípus | szabad szöveg | javaslatokkal: a rögzített típusokat ajánlja gépelés közben |
| Kockázat | legördülő | üres, alacsony, normál, fokozott |
| Eljárás száma | szabad szöveg | adatbázis-mező: `perszam` |
| Megjegyzés | szabad szöveg | |
| JÜB | jelölőnégyzet | adatbázis-mező: `jogugylet_biztonsag_ell` |
| Tényleges tulajdonos | szabad szöveg | alapértelmezett érték: `ugyanaz` |
| Kiemelt közszereplő v. hozzátartozója | legördülő | igen, nem; alapértelmezett érték: `nem`; adatbázis-mező: `kkozszereplo` |

A Kockázat és a JÜB mező az adatlap alján, egy sorban szerepel (a
Megjegyzés alatt), mert kevésbé gyakran használt adatok; alattuk szintén
egy sorban helyezkedik el a Tényleges tulajdonos és a Kiemelt közszereplő
v. hozzátartozója mező. Az ügyek
listájában az ügyfelek neve után az Ügytípus oszlop látszik, és a JÜB
oszlop **x** jelzi a bejelölt ügyeket. A műveleti gombok az adatlap
alján ikonokkal szerepelnek ([WooFunction ikoncsomag](https://www.iconarchive.com/show/woofunction-icons-by-wefunction.html),
Liam McKay, GPL; a Lomtár ikon a [Koloria ikoncsomagból](https://www.iconarchive.com/show/koloria-icons-by-graphicrating.2.html),
GraphicRating). Régebbi adatbázis induláskor
automatikusan kiegészül a JÜB és az Ügytípus mezővel, a meglévő
ügyek jelöletlenként, illetve üres ügytípussal jelennek meg; a Tényleges
tulajdonos (`ugyanaz`) és a Kiemelt közszereplő v. hozzátartozója
(`nem`) oszlopok ugyanígy pótlódnak az alapértelmezett értékekkel.

### Ügyszámozás szabályai

- A sorszámot az **első mentéskor** osztja ki a program, a megbízás
  dátumának éve alapján, utána nem változik.
- Évenként nulláról indul újra (2026-ban újra 2026/1-től).
- Egy törölt ügy sorszámát **nem** hasznosítja fel újra; a következő ügy a
  soron következő számot kapja.
- A Lomtárból visszaállított ügy visszakapja az eredeti ügyszámát.

## Használat

A főablak két, vízszintesen elosztott sávra tagolódik: felül a szűrőpanel
és az ügyek listája, alatta – az ablak alsó kétharmadában – a kiválasztott
ügy adatlapja. A két sáv közötti elválasztó egérrel mozgatható.

### Menü és gyorsbillentyűk

| Menü | Parancs | Gyorsbillentyű |
|---|---|---|
| Ügy | Új ügy | Ctrl+N |
| Ügy | Mentés | Ctrl+S |
| Ügy | Törlés | Ctrl+D |
| Ügy | Lomtár | |
| Szervíz | Adatmentés… | Ctrl+B |
| Szervíz | Kilépés | Ctrl+Q |

A kilépés (menüből vagy az ablak bezárásával) el nem mentett módosítás
esetén figyelmeztet.

### Adatmentés

A **Szervíz → Adatmentés…** (Ctrl+B) az adatbázis teljes, konzisztens
másolatát menti a megadott fájlba (alapértelmezett név:
`ugyek-backup-<dátum>.db`). A mentés a Lomtárban lévő törölt ügyeket is
tartalmazza. A másolat bármelyikor visszatölthető: nevezze át `ugyek.db`-re
az alkalmazás könyvtárában (a futó programot előtte zárja be).

### Karbantartás (parancssori szkriptek)

A karbantartó szkriptek nem részei a grafikus felületnek; az `ugynyilv`
könyvtárból futtathatók, és a futtatás előtt zárja be az alkalmazást.

**Ügyszámok újrászámozása** – ha egy ügy megbízás dátumát utólag
javították, az ügyszámok sorrendje elcsúszhat a dátumokhoz képest.
A szkript egy megadott év ügyeit a megbízás dátuma szerint számozza
újra (1-től folyamatosan); más éveket nem érint. A Lomtárban lévő
ügyek a dátum szerinti helyükre számozódnak be, az ügyszám év
komponense nem változik, és a sorszámozás a legnagyobb új sorszám
után folytatódik:

```bash
python3 renumber.py 2025        # előnézet: csak kilistázza a változásokat
python3 renumber.py 2025 --yes  # végrehajtás, előtte automatikus mentés
```

**Ügy áthelyezése másik évbe** – a megbízás dátuma mentéssel nem
módosítható másik évre (az ügyszám éve nem változhat). A szkript az
ügy dátumát az új évre teszi át, és az ügyszámát a céltév következő
szabad számára váltja; a régi sorszám többé nem kerül kiosztásra.
Az éven belüli sorrendet utána a `renumber.py` rendezheti:

```bash
python3 move_case.py 2025/3 2026-01-15           # előnézet
python3 move_case.py 2025/3 2026-01-15 --yes     # végrehajtás, előtte automatikus mentés
```

Mindkét szkript `--db` kapcsolóval másik adatbázisfájlon (pl. mentett
másolaton) is futtatható.

### Szűrés és keresés

Az ügyek listája fölötti panelben:

- **Év**: legördülő, az adatbázisban szereplő évekkel (alap: minden év).
- **Keresés**: beíráskor élő szűrés; az ügyfelek nevében, a megjegyzésben
  és az eljárás számában keres. Az **Esc** törli a keresőmezőt.

A két szűrő együtt is működik. A keresés kis-/nagybetű- és ékezet-érzéketlen:
a „kovacs” megtalálja a „Kovács” nevet is.

### Műveletek az adatlapon
- **Új ügy**: üres adatlapot ad, az ügyszám mentéskor kerül kiosztásra.
- **Mentés**: a gomb az el nem mentett módosításokig tiltva; ellenőrzi a
  dátumot (kötelező) és az ügyféllistát (legalább egy név kötelező), majd
  elmenti az ügyet. Meglévő ügy dátuma csak ugyanazon éven belül
  módosítható – az ügyszám éve mentéssel nem változik; másik évbe az ügy
  csak a `move_case.py` szkripttel helyezhető át.
- **Törlés**: megerősítés után az ügy **a Lomtárba kerül** (logikai
  törlés) az ügyfeleivel együtt; az ügyszámát megtartja.
- **Lomtár**: a törölt ügyek listája, ahonnan egy ügy **visszaállítható**
  az eredeti ügyszámával. Törölt ügy véglegesen nem törölhető, és az
  adatbázis sem ürül automatikusan.
- Az ügyek listájából kattintással lehet ügyet kiválasztva szerkeszteni.
- El nem mentett módosítás esetén az ügyváltás (vagy Új ügy) figyelmeztet:
  *Igen* = ment és vált, *Nem* = eldobja a módosításokat és vált,
  *Mégse* = marad az ügyön.

### Ügyfélnevek és ügytípusok ajánlása

Az ügyfélnevek és az Ügytípus mező alatt gépelés közben élő
javaslatlista jelenik meg: felajánlja a már rögzített nevek/típusok
közül a beírt töredékhez illeszkedőket (a legfeljebb 20 találatot).
Az illeszkedés kis-/nagybetű- és ékezet-érzéketlen – a „kov” töredék
a „Kovács Anna” nevet is megtalálja. A javaslatok a Lomtárban lévő
ügyek adatait is tartalmazzák. A lista nem vesz el fókuszt a
mezőtől, a gépelés folyamatos.

Kezelése:

- **le/fel nyíl**: léptetés a javaslatok között (üres mezőnél a le
  nyíl megnyitja a teljes listát);
- **Enter**: a kijelölt javaslat a mezőbe kerül (kiegészítés); ha a
  beírt név maga a kijelölt javaslat, az Enter rögtön felveszi az
  ügyféllistába;
- **kattintás** a javaslatra: a név a mezőbe kerül;
- **Esc**: a javaslatlista bezárása;
- az ügyfélnevek melletti **Nevek** gomb a teljes névlistát nyitja
  meg/állítja be (hasznos üres mezőnél).

A mezők továbbra is szabadon írhatók: a javaslatokat nem kötelező
elfogadni, ismeretlen ügyfél vagy ügytípus minden további nélkül
rögzíthető (az ügyfélnevet egy **Enter** vagy a **Hozzáad** gomb
teszi az ügyféllistába).

## Tesztek

```bash
/usr/bin/python3 -m unittest test_ugynyilvantarto -v
```

Az adatbázis-tesztek mindig lefutnak; a GUI-tesztekhez kell kijelző
(DISPLAY). Kijelző nélkül a GUI-tesztek automatikusan átugródnak. A
tesztek ideiglenes adatbázist használnak, a valós `ugyek.db`-t nem érintik.

## Fájlszerkezet

```
ugynyilvantarto.py       – belépési pont (main)
app.py                   – CaseManagerApp: főablak, eseménykezelés
gui.py                   – GUI-osztályok: ügylista, adatlap, ügyfélszerkesztő
database.py              – adatréteg: séma + CaseRepository (minden SQL itt)
test_ugynyilvantarto.py  – unittest tesztek
ugyek.db                 – adatbázis (futás közben jön létre, git-ignorált)
```

A rétegek elválasztása: a GUI-osztályok nem ismernek SQL-t, az adatokat
kizárólag a `database.CaseRepository` metódusain keresztül érik el.
