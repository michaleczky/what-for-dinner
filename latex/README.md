# Antológia betördelése (A5 formátum)

---

## Bevezetés
Ez az útmutató segít abban, hogyan tördelj irodalmi antológiát A5 méretű könyv formátumban LaTeX-ben. A sablon **pdflatex**-cel működik, **T1 font encoding**-ot, **lmodern** betűtípusokat és **magyar babel** csomagot használ.

---

## Előfeltételek

### 1. LaTeX telepítése (Debian/Ubuntu)

```bash
# Alap LaTeX rendszer
sudo apt-get update
sudo apt-get install texlive texlive-latex-extra texlive-lang-european

# A sablon által használt csomagok
sudo apt-get install texlive-fonts-recommended texlive-fonts-extra
```

**MiKTeX** (Windows): Nem ajánlott Linux-on. Linux-on **TeX Live** a standard.

### 2. Python kötelező csomagok

```bash
pip install pdfminer.six
```

---

## LaTeX sablon beállításai

| Beállítás | Érték |
|-----------|-------|
| Fordító | `pdflatex` |
| Papírméret | A5 |
| Betűméret | 12pt |
| Margók | 1,5 cm oldalszél, 2 cm felül/alul, 5 mm kötésoffset |
| Betűtípus (szöveg) | Latin Modern (T1 encoding) |
| Betűtípus (cím/oldalszám) | Latin Modern Sans |
| Nyelv | Magyar (babel) |

### Alapvető csomagok a sablonban
```latex
\usepackage[T1]{fontenc}        % T1 font encoding
\usepackage[utf8]{inputenc}     % UTF-8 input
\usepackage{lmodern}            % Latin Modern betűtípusok
\usepackage[magyar]{babel}     % Magyar nyelv, elválasztás
\usepackage{microtype}          % Finom szóközkezelés
\usepackage{geometry}           % Margó beállítás
\usepackage{fancyhdr}           % Oldalszámozás
\usepackage{crop}               % Vágási jelek
```

---

## Használat

### 1. PDF-ből szöveg kinyerése

```bash
python3 pdf_to_clean_text.py <bemenet.pdf> <kimenet.txt> [start_page] [end_page]
```

**Példa:**
```bash
python3 pdf_to_clean_text.py "Új Galaxis/UG20.pdf" novella.txt 158 164
```

**Kimenet:**
- Eredeti sortörések megőrzve
- Bekezdések 1 üres sorral elválasztva
- Elválasztott szavak `***`-tal jelölve

### 2. Szöveg tisztítása

1. Nyisd meg a kimeneti fájlt (pl. `novella.txt`)
2. Keress `***`-ra és javítsd ki:
   - `szó-***` → `szó` (ha hibás sortörés)
   - `szó-***` → `szó-szó` (ha valóságos kötőjel)

### 3. LaTeX sablon módosítása

A `anthology_template.tex` fájlban:

```latex
% Novella hozzáadása
\storytitle{Novella címe}{Szerző Neve}

% Szöveg beillesztése
A szöveg itt következik...

% Következő novella
\storytitle{Következő cím}{Következő szerző}
...
```

A cím és szerző a `\null\vspace*{2cm}` parancsnak köszönhetően 2 cm-re kezdődik az oldal tetejétől.

### 4. Fordítás

```bash
# Első fordítás
pdflatex anthology_template.tex

# Második fordítás (hivatkozások, tartalomjegyzék)
pdflatex anthology_template.tex
```

---

## Tartalomjegyzék

A sablon készen áll tartalomjegyzék generálására. A `\addcontentsline{toc}{chapter}{...}` parancs automatikusan hozzáadja a címeket a tartalomjegyzékhez.

Tartalomjegyzék hozzáadása:

```latex
\begin{document}
\tableofcontents
\clearpage

% Novellák kezdete
\storytitle{Első novella}{Szerző}
...
```

---

## Beállítások módosítása

### Margók
```latex
\geometry{
    paper=a5paper,
    margin=1.5cm,
    top=2cm,
    bottom=2cm,
    bindingoffset=5mm
}
```

### Cím formázása
```latex
\newcommand{\storytitle}[2]{%
    \addcontentsline{toc}{chapter}{#1}
    \null\vspace*{2cm}
    \begin{center}
        {\sffamily\large #2} \\[0.3cm]
        {\sffamily\Huge\bfseries #1}
    \end{center}
    \vspace{1em}
}
```

### Oldalszámozás
```latex
\pagestyle{fancy}
\fancyhf{}
\fancyfoot[LE]{\sffamily\bfseries\Large\thepage}  % Páros oldalak balra
\fancyfoot[RO]{\sffamily\bfseries\Large\thepage}  % Páratlan oldalak jobbra
\renewcommand{\headrulewidth}{0pt}
```

---

## Gyakori problémák és megoldások

| Probléma | Megoldás |
|----------|----------|
| `Overfull \hbox` | Adj hozzá a nehezen elválasztható szavakat a `\hyphenation{...}`-be |
| `Missing character: ű/ő` | Ellenőrizd, hogy `\usepackage[T1]{fontenc}` és `\usepackage{lmodern}` van-e |
| Rossz karakterek | Ellenőrizd, hogy a szövegfájl UTF-8 kódolású |
| `Undefined control sequence` | Hiányzik a `\usepackage[magyar]{babel}` |

---

## Fájlok

| Fájl | Leírás |
|-------|---------|
| `anthology_template.tex` | LaTeX sablon |
| `pdf_to_clean_text.py` | PDF → TXT konverter |
| `requirements.txt` | Python függőségek |
| `README.md` | Ez a dokumentum |

---

## Teljes workflow példa

```bash
# 1. Szöveg kinyerése PDF-ből
python3 pdf_to_clean_text.py novella.pdf novella_clean.txt 158 164

# 2. Manuális tisztítás (opcionális)
nano novella_clean.txt

# 3. Szöveg beillesztése a sablonba
# Másold a novella_clean.txt tartalmát a anthology_template.tex-be

# 4. Fordítás
pdflatex anthology_template.tex
pdflatex anthology_template.tex

# 5. PDF megnyitása
xdg-open anthology_template.pdf
```

---

*Utolsó frissítés: 2026-05-31*
