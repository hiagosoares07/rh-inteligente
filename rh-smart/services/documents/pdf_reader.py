from pypdf import PdfReader


def read_pdf(file_obj):
    reader = PdfReader(file_obj)
    return "\n".join((page.extract_text() or "") for page in reader.pages)