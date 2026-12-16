from pathlib import Path
import pymupdf
from docx import Document as DocxDocument
from pptx import Presentation
from openpyxl import load_workbook
from bs4 import BeautifulSoup


def extract_text(file_path):
    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".pdf":
        with pymupdf.open(file_path) as pdf:
            return "\n".join(page.get_text() for page in pdf)

    elif extension == ".docx":
        document = DocxDocument(file_path)
        return "\n".join(paragraph.text for paragraph in document.paragraphs)

    elif extension == ".pptx":
        presentation = Presentation(file_path)
        return "\n".join(
            shape.text
            for slide in presentation.slides
            for shape in slide.shapes
            if shape.has_text_frame
        )

    elif extension == ".xlsx":
        workbook = load_workbook(file_path, data_only=True)
        text = []

        for sheet in workbook.worksheets:
            for row in sheet.iter_rows(values_only=True):
                values = [str(value) for value in row if value is not None]
                if values:
                    text.append(" | ".join(values))

        workbook.close()
        return "\n".join(text)

    elif extension in [".html", ".htm"]:
        html = file_path.read_text(encoding="utf-8")
        soup = BeautifulSoup(html, "html.parser")
        return soup.get_text(separator="\n", strip=True)

    elif extension == ".txt":
        return file_path.read_text(encoding="utf-8")

    else:
        raise ValueError(f"Unsupported file format: {extension}")