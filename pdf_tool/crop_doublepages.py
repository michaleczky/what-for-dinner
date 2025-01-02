from PyPDF2 import PdfReader, PdfWriter

def split_double_pages(input_file, output_file):
    reader = PdfReader(input_file)
    writer = PdfWriter()

    for page in reader.pages:
        # Get media box (dimensions of the page)
        media_box = page.mediabox
        width = media_box.width
        height = media_box.height

        # Left half
        left_page = page.copy()
        left_page.mediabox.lower_right = (width / 2, 0)
        writer.add_page(left_page)

        # Right half
        right_page = page.copy()
        right_page.mediabox.lower_left = (width / 2, 0)
        writer.add_page(right_page)

    with open(output_file, "wb") as output:
        writer.write(output)

split_double_pages("input.pdf", "output_letter.pdf")
