from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextBox
import argparse
import re
import sys


def clean_text(text):
    # 1. Elválasztójel a sor végén → ***
    text = re.sub(r'(\w-)(\s*$)', r'\1***', text, flags=re.MULTILINE)

    # 2. Bekezdések írásjelek + kettőspont alapján
    lines = text.split('\n')
    paragraphs = []
    current_para = []

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if current_para:
            last_line = current_para[-1]
            # Írásjel vagy kettőspont a sor végén → bekezdés vége
            if re.search(r'[.…!?:]\s*$', last_line):
                paragraphs.append('\n'.join(current_para))  # Eredeti sortörések
                current_para = [line]
                continue

        current_para.append(line)

    if current_para:
        paragraphs.append('\n'.join(current_para))

    text = '\n\n'.join(paragraphs)  # Bekezdések: 1 üres sor

    # 3. Szóközők tisztítása
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\|\s*\d+\s*\|?', '', text)

    return text.strip()


def process_pdf(pdf_path, output_path, start_page=None, end_page=None):
    page_numbers = None
    if start_page is not None or end_page is not None:
        start_0 = start_page - 1  # 1-alapú → 0-alapú
        end_0 = end_page if end_page is not None else start_page
        page_numbers = list(range(start_0, end_0))
    
    text = ""
    for page in extract_pages(pdf_path, page_numbers=page_numbers):
        # Legkisebb x0 az oldal elemei közül (behúzott szöveg detektálása)
        textboxes = [e for e in page if isinstance(e, LTTextBox)]
        if not textboxes:
            continue
        min_x0 = min(tb.x0 for tb in textboxes)
        print(f"DEBUG: Oldal - min_x0 = {min_x0}")
        
        for tb in textboxes:
            tb_text = tb.get_text()  # Eredeti sortörések megőrzése
            print(f"DEBUG: x0={tb.x0}, diff={tb.x0 - min_x0}, text='{tb_text.strip()}'")
            if tb.x0 > min_x0 + 10:  # Behúzott bekezdés
                text += "\n\n"
            else:
                text += " "
            text += tb_text  # Eredeti sortörések maradnak
        text += "\n"  # Új oldal után sortörés
    
    cleaned = clean_text(text)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(cleaned)
    print(f"Kész: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description='PDF szöveg tisztítása (bekezdések, sortörések)'
    )
    parser.add_argument('input_pdf', help='Bemeneti PDF fájl')
    parser.add_argument('output_txt', help='Kimeneti TXT fájl')
    parser.add_argument('start_page', type=int, nargs='?', default=None,
                        help='Kezdő oldal (opcionális)')
    parser.add_argument('end_page', type=int, nargs='?', default=None,
                        help='Végső oldal (opcionális)')
    
    args = parser.parse_args()
    process_pdf(args.input_pdf, args.output_txt, args.start_page, args.end_page)
