# Ügynyilvántartó – ügyvédi iroda

Egyszerű asztali alkalmazás ügyvédi irodák ügyeinek nyilvántartására.
Csak Python standard könyvtárakat használ (tkinter + sqlite3), külső csomag
nem szükséges hozzá.

## Követelmények

- Python 3.8+
- tkinter (Linuxon gyakran külön csomag, pl. `python3-tk`)

Megjegzés: ha a `python3` a Linuxbrew-féle Pythonra mutat, és hibát dob a
`_tkinter` modullal, használja a rendszer Pythont:

```bash
/usr/bin/python3 ugynyilvantarto.py
```

vagy telepítse a Tk-ot: `brew install python-tk@3.14`

## Futtatás

```bash
cd ugynyilv
/usr/bin/python3 ugynyilvantarto.py
```

Az adatok a szkript melletti `ugyek.db` SQLite-adatbázisban tárolódnak.

## Nyilvántartott adatok

| Mező | Típus | Megjegyzés |
|---|---|---|
| Ügyszám | automatikus | `<év>/<sorszám>` (2025/1, 2025/2, ...), évenként nulláról indul |
| Ügyfelek | névlista | ügyenként tetszőleges számú ügyfél |
| Megbízás dátuma | dátum | elfogadott formátumok: `2025-03-15`, `2025.03.15`, `2025/03.15` |
| Kockázat | legördülő | üres, alacsony, közepes, magas |
| Perszámok | szabad szöveg | |
| Megjegyzés | szabad szöveg | |

### Ügyszámozás szabályai

- A sorszámot az **első mentéskor** osztja ki a program, a megbízás
  dátumának éve alapján, utána nem változik.
- Évenként nulláról indul újra (2026-ban újra 2026/1-től).
- Egy törölt ügy sorszámát **nem** hasznosítja fel újra; a következő ügy a
  soron következő számot kapja.

## Használat

- **Új ügy**: üres adatlapot ad, az ügyszám mentéskor kerül kiosztásra.
- **Mentés**: ellenőrzi a dátumot (kötelező) és az ügyféllistát (legalább
  egy név kötelező), majd elmenti az ügyet.
- **Törlés**: megerősítés után törli az ügyet az ügyfeleivel együtt.
- Az ügyek listájából kattintással lehet ügyet kiválasztva szerkeszteni.
- El nem mentett módosítás esetén az ügyváltás (vagy Új ügy) figyelmeztet:
  *Igen* = ment és vált, *Nem* = eldobja a módosításokat és vált,
  *Mégse* = marad az ügyön.

## Tesztek

```bash
/usr/bin/python3 -m unittest test_ugynyilvantarto -v
```

Az adatbázis-tesztek mindig lefutnak; a GUI-tesztekhez kell kijelző
(DISPLAY). Kijelző nélkül a GUI-tesztek automatikusan átugródnak. A
tesztek ideiglenes adatbázist használnak, a valós `ugyek.db`-t nem érintik.

## Fájlok

```
ugynyilvantarto.py       – alkalmazás (GUI + adatbázis)
test_ugynyilvantarto.py  – unittest tesztek
ugyek.db                 – adatbázis (futás közben jön létre, git-ignorált)
```
