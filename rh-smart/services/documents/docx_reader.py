from docx import Document


def read_docx(file_obj):
    document = Document(file_obj)
    return "\n".join(paragraph.text for paragraph in document.paragraphs)