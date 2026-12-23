"""Reads uploaded files and cuts their text into parts."""
import io
import os

from docx import Document as WordDocument
from docx.table import Table
from pypdf import PdfReader

# The search model reads about 256 tokens, so longer parts would be cut off
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


class FileError(Exception):
    """The file can't be used. The text is safe to show to users."""


def read_pdf(data: bytes):
    reader = PdfReader(io.BytesIO(data))
    return [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, 1)]


def read_docx(data: bytes):
    lines = []
    for block in WordDocument(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                # A merged cell appears once for each column that it covers
                cells = dict.fromkeys(cell.text.strip() for cell in row.cells)
                lines.append(" | ".join(cell for cell in cells if cell))
        else:
            lines.append(block.text)
    return [(None, "\n".join(lines))]


def read_txt(data: bytes):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return [(None, data.decode(encoding))]
        except UnicodeDecodeError:
            continue
    raise FileError("The text in this file could not be read. Please save it as UTF-8.")


READERS = {".pdf": read_pdf, ".docx": read_docx, ".txt": read_txt}


def read_file(name: str, data: bytes) -> list[tuple[int | None, str]]:
    """Returns the text as a list of (page number, text). Only PDFs have page numbers."""
    reader = READERS.get(os.path.splitext(name)[1].lower())
    if not reader:
        raise FileError("Only PDF, Word (.docx) and text (.txt) files can be used.")
    try:
        pages = reader(data)
    except FileError:
        raise
    except Exception as error:  # Damaged files make the readers fail in many ways
        print(f"Could not read a file: {type(error).__name__}")
        raise FileError("This file could not be read. It may be damaged or protected with a password.")
    pages = [(number, text.replace("\x00", "").strip()) for number, text in pages]
    pages = [(number, text) for number, text in pages if text]
    if not pages:
        raise FileError("No text was found in this file. Scanned pages need text recognition (OCR) first.")
    return pages


def split_text(text: str) -> list[str]:
    """Cuts text into overlapping parts, between words where possible."""
    parts, start = [], 0
    while True:
        end = start + CHUNK_SIZE
        if end >= len(text):
            parts.append(text[start:].strip())
            break
        space = max(text.rfind(" ", start + CHUNK_SIZE // 2, end), text.rfind("\n", start + CHUNK_SIZE // 2, end))
        if space > 0:
            end = space
        parts.append(text[start:end].strip())
        start = end - CHUNK_OVERLAP
        # Start the next part at a word as well
        space = text.find(" ", start, end)
        if space > 0:
            start = space + 1
    return [part for part in parts if part]


def make_chunks(name: str, data: bytes) -> list[tuple[int | None, str]]:
    return [(page, part) for page, text in read_file(name, data) for part in split_text(text)]
