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
python3 ugynyilvantarto.pyw
```

Megjegyzés: ha a `python3` a Homebrew/Linuxbrew-féle Pythonra mutat, és
hibát dob a `_tkinter` modullal, használja a rendszer Pythont:

```bash
/usr/bin/python3 ugynyilvantarto.pyw
```

vagy telepítse a Tk-ot: `brew install python-tk@3.14`

### macOS

A python.org-ról letöltött hivatalos telepítő tartalmazza a Tk-ot, külön
telepítés nem szükséges. Futtatás a Terminálból:

```bash
cd ugynyilv
python3 ugynyilvantarto.pyw
```

Ha a Pythont Homebrew-val telepítette (`brew install python`), a Tk-ot
külön kell hozzátenni:

```bash
brew install python-tk@3.14   # a Homebrew Python főverziójának megfelelően
python3 ugynyilvantarto.pyw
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
python ugynyilvantarto.pyw
```

(A `py` indító is használható: `py ugynyilvantarto.pyw`. Ha a `python`
parancsot nem találja, a PATH-ba vételét elmulasztotta – leg egyszerűbb
újrafuttatni a telepítőt a jelöléssel, vagy a `py` parancsot használni.)

A `.pyw` kiterjesztés Windowson azt jelenti, hogy az alkalmazás
parancssor (konzolablak) nélkül indul: a fájlon duplán kattintva is
közvetlenül a grafikus ablak nyílik meg.

### Az adatok tárolása

Az adatok a szkript melletti `ugyek.db` SQLite-adatbázisban tárolódnak –
a mappát másolva az adatbázis is átköltözik. Régebbi verziójú adatbázis
induláskor automatikusan migrálódik (a hiányzó oszlopok pótlódnak, az
Irattár hely mező üresen jön létre), a meglévő ügyek adatai nem
változnak.

## Nyilvántartott adatok

| Mező | Típus | Megjegyzés |
|---|---|---|
| Ügyszám | automatikus | `<év>/<sorszám>` (2025/1, 2025/2, ...), évenként nulláról indul |
| Ügyfelek | névlista | ügyenként tetszőleges számú ügyfél |
| Megbízás dátuma | dátum | elfogadott formátumok: `2025-03-15`, `2025.03.15`, `2025.03.15.`, `20250315` |
| Ügytípus | szabad szöveg | javaslatokkal: a rögzített típusokat ajánlja gépelés közben |
| Kockázat | legördülő | üres, alacsony, normál, fokozott |
| Eljárás száma | szabad szöveg | adatbázis-mező: `perszam` |
| Megjegyzés | szabad szöveg | |
| JÜB | jelölőnégyzet | adatbázis-mező: `jogugylet_biztonsag_ell` |
| Irattár hely | opcionális szabad szöveg | |
| Tényleges tulajdonos | szabad szöveg | alapértelmezett érték: `ugyanaz` |
| Kiemelt közszereplő v. hozzátartozója | legördülő | igen, nem; alapértelmezett érték: `nem`; adatbázis-mező: `kkozszereplo` |

A Kockázat és a JÜB mező az adatlap alján, egy sorban szerepel (a
Megjegyzés alatt), mert kevésbé gyakran használt adatok; alattuk szintén
egy sorban helyezkedik el a Tényleges tulajdonos és a Kiemelt közszereplő
v. hozzátartozója mező. Az ügyek listájában a JÜB oszlop **x** jelzi a
bejelölt ügyeket, a lista végén pedig az Irattár hely látható. A lista
alatti Módosít, Új ügy, Törlés gombok, valamint a szerkesztő ablak
Mentés és Bezár gombjai ikonokkal szerepelnek ([WooFunction ikoncsomag](https://www.iconarchive.com/show/woofunction-icons-by-wefunction.html),
Liam McKay, GPL; a Lomtár ikon a [Koloria ikoncsomagból](https://www.iconarchive.com/show/koloria-icons-by-graphicrating.2.html),
GraphicRating; a Módosít ceruzaikonja a [Small-n-Flat ikoncsomagból](https://www.iconarchive.com/show/small-n-flat-icons-by-paomedia.html),
Paomedia, CC0). Régebbi adatbázis induláskor
automatikusan kiegészül a JÜB és az Ügytípus mezővel, a meglévő
ügyek jelöletlenként, illetve üres ügytípussal jelennek meg; a Tényleges
tulajdonos (`ugyanaz`) és a Kiemelt közszereplő v. hozzátartozója
(`nem`) oszlopok ugyanígy pótlódnak az alapértelmezett értékekkel.

### Ügyszámozás szabályai

- A sorszámot az **első mentéskor** osztja ki a program, a megbízás
  dátumának éve alapján, utána nem változik.
- Egyetlen kivétel van: **korábbi években** a sorszám a Szervíz menü
  **Ügyszám javítása…** pontjával utólag módosítható (lásd alább).
- Évenként nulláról indul újra (2026-ban újra 2026/1-től).
- Egy törölt ügy sorszámát **nem** hasznosítja fel újra; a következő ügy a
  soron következő számot kapja.
- A Lomtárból visszaállított ügy visszakapja az eredeti ügyszámát.

## Használat

A főablakban felül a szűrőpanel és az ügyek listája látszik, a lista
alatt egyetlen gombsor: balról a **Módosít**, **Új ügy** és **Törlés**
gombok, jobbra a **Lomtár** gomb. A lista és a gombsor közötti
**előnézeti panel** a kijelölt ügy listában nem látszó adatait
mutatja: bal oldalt az eljárás számát, a tényleges tulajdonost és a
kiemelt közszereplő minősítést, jobb oldalt külön oszlopban a
megjegyzést; a hosszú szövegek a panelek szélességéhez tördelődnek. A szerkesztés külön
dialógusablakban történik: a kijelölt ügyre a **Módosít** gombbal
(vagy a listán dupla kattintással), új ügy felvételére az **Új ügy**
gombbal nyílik meg az adatlap.

### Menü és gyorsbillentyűk

| Menü | Parancs | Gyorsbillentyű |
|---|---|---|
| Ügy | Új ügy | Ctrl+N |
| Ügy | Módosít | Ctrl+M |
| Ügy | Mentés | Ctrl+S |
| Ügy | Törlés | Ctrl+D |
| Ügy | Nyomtatás | Ctrl+P |
| Ügy | Lomtár | |
| Szervíz | Adatmentés… | Ctrl+B |
| Szervíz | Ügyszám javítása… | |
| Szervíz | Kilépés | Ctrl+Q |

A kilépés (menüből vagy az ablak bezárásával) el nem mentett módosítás
esetén figyelmeztet.

### Nyomtatás

Az **Ügy → Nyomtatás** (Ctrl+P) az ügylista HTML-jelentését nyitja meg az
alapértelmezett böngészőben. A jelentés a képernyőn látható ügyeket
tartalmazza – vagyis a szűrést (év, keresés) és a választott rendezést is
követi –, és minden listasor (ügyszám, ügyfelek, ügytípus, megbízás
dátuma) alatt részletblokkban az ügy többi adata is megjelenik: kockázat,
JÜB, irattár helye, eljárás száma, tényleges tulajdonos, kiemelt
közszereplő és a megjegyzés. A böngésző nyomtatási előnézetéből nyomtatható
vagy menthető PDF-be. Üres listánál a program figyelmeztet. A böngészőt a
program explicit módon indítja (a `text/html` fájltársítás helyett a
rendszer böngészője szerint), így a jelentést nem nyithatja meg más, a
`.html` kiterjesztést is kezelő program.

### Adatmentés

A **Szervíz → Adatmentés…** (Ctrl+B) az adatbázis teljes, konzisztens
másolatát menti a megadott fájlba (alapértelmezett név:
`ugyek-backup-<dátum>.db`). A mentés a Lomtárban lévő törölt ügyeket is
tartalmazza. A másolat bármelyikor visszatölthető: nevezze át `ugyek.db`-re
az alkalmazás könyvtárában (a futó programot előtte zárja be).

### Ügyszám javítása

A **Szervíz → Ügyszám javítása…** a kijelölt ügy sorszámát javítja,
*korábbi években* – a menüpont csak akkor aktív, ha a kijelölt ügy éve
korábbi a mostani évnél (jelenlegi évi ügynél tiltott). A javító ablakban
az év csak olvasható, kizárólag a sorszám mező szerkeszthető. Mentéskor a
program ellenőrzi, hogy az új szám szabad-e az adott évben: a foglalt
számot elutasítja (az aktív ügyek mellett a Lomtárban lévő ügyek
sorszámait is foglaltnak tekinti, mert a visszaállításuk ütközne).
Sikeres javítás után a program újraszámítja az évre a soron következő
kiadható ügyszámot: az évben ténylegesen lévő legnagyobb sorszám után
folytatódik (a Lomtárban lévőket is beszámítva).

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

### Műveletek
- **Módosít** (a lista alatti gomb): a kijelölt ügyet megnyitja a
  szerkesztő ablakban; a listán dupla kattintás is ugyanezt teszi.
- **Új ügy**: a szerkesztő ablakban üres adatlapot ad, az ügyszám
  mentéskor kerül kiosztásra.
- **Mentés** (a szerkesztő ablakban): a gomb az el nem mentett
  módosításokig tiltva; ellenőrzi a
  dátumot (kötelező) és az ügyféllistát (legalább egy név kötelező), majd
  elmenti az ügyet. Meglévő ügy dátuma csak ugyanazon éven belül
  módosítható – az ügyszám éve mentéssel nem változik; másik évbe az ügy
  csak a `move_case.py` szkripttel helyezhető át.
- **Bezár** (a szerkesztő ablakban): bezárja a szerkesztőt; el nem mentett
  módosítás esetén figyelmeztet.
- **Törlés**: a kijelölt ügyet megerősítés után **a Lomtárba küldi**
  (logikai
  törlés) az ügyfeleivel együtt; az ügyszámát megtartja. Ha a törölt
  ügy épp nyitva van a szerkesztőben, az ablak bezáródik.
- **Lomtár** (a főablak gombsorában jobbra): a törölt ügyek listája,
  ahonnan egy ügy
  **visszaállítható**
  az eredeti ügyszámával. Törölt ügy véglegesen nem törölhető, és az
  adatbázis sem ürül automatikusan.
- Az ügyek listájából kattintással lehet ügyet kijelölni; a kijelölés
  engedélyezi a Módosít és Törlés gombokat.
- El nem mentett módosítás esetén a váltás (másik ügy szerkesztése, Új
  ügy vagy a szerkesztő bezárása) figyelmeztet:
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

Minden teszt (felfedezés a `test_*.py` fájlokból):

```bash
/usr/bin/python3 -m unittest discover -p "test_*.py" -v
```

Csak egy réteg/ablak tesztjei:

```bash
/usr/bin/python3 -m unittest test_adatbazis -v        # adatréteg
/usr/bin/python3 -m unittest test_karbantarto -v     # renumber.py, move_case.py
/usr/bin/python3 -m unittest test_foablak -v         # főablak: lista, szűrés, rendezés, menü
/usr/bin/python3 -m unittest test_szerkeszto -v       # Ügy szerkesztése ablak
/usr/bin/python3 -m unittest test_ugyfelszerkeszto -v # Ügyfelek mező, névjavaslatok
/usr/bin/python3 -m unittest test_lomtar -v           # Lomtár ablak
```

Az adatbázis-tesztek mindig lefutnak; a GUI-tesztekhez kell kijelző
(DISPLAY). Kijelző nélkül a GUI-tesztek automatikusan átugródnak. A
tesztek ideiglenes adatbázist használnak, a valós `ugyek.db`-t nem érintik.
A közteszt-infrastruktúra (ősosztályok, segédek) a `testcommon.py`-ban van.

## Fájlszerkezet

```
ugynyilvantarto.pyw       – belépési pont (main)
app.py                   – CaseManagerApp: főablak, eseménykezelés
gui.py                   – GUI-osztályok: ügylista, adatlap, ügyfélszerkesztő
style.py                 – megjelenés: ttk stílusok, színpaletta
reporting.py             – nyomtatható jelentések (HTML → böngésző)
database.py              – adatréteg: séma + CaseRepository (minden SQL itt)
testcommon.py            – közös teszt-ősosztályok és segédek
test_adatbazis.py        – adatréteg-tesztek
test_karbantarto.py      – karbantartó szkriptek tesztjei
test_foablak.py          – főablak-tesztek
test_szerkeszto.py       – Ügy szerkesztése ablak tesztjei
test_ugyfelszerkeszto.py – Ügyfelek mező és névjavaslatok tesztjei
test_lomtar.py           – Lomtár ablak tesztjei
ugyek.db                 – adatbázis (futás közben jön létre, git-ignorált)
```

A rétegek elválasztása: a GUI-osztályok nem ismernek SQL-t, az adatokat
kizárólag a `database.CaseRepository` metódusain keresztül érik el.
