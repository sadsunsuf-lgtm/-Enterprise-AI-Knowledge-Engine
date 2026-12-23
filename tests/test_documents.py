import io

import pytest
from docx import Document
from pypdf import PdfWriter

from documents import CHUNK_SIZE, FileError, read_file, split_text


def word_file():
    document = Document()
    document.add_paragraph("Before")
    table = document.add_table(1, 2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Salary", "5000"
    document.add_paragraph("After")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def pdf_file(password=None):
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    if password:
        writer.encrypt(password)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_word_tables_are_read_in_order():
    assert read_file("a.docx", word_file())[0][1] == "Before\nSalary | 5000\nAfter"


def test_text_files_from_windows_are_read():
    assert read_file("a.TXT", "Café".encode("cp1252")) == [(None, "Café")]
    assert read_file("a.txt", "Café".encode("utf-8-sig")) == [(None, "Café")]


@pytest.mark.parametrize("name, data, message", [
    ("a.exe", b"x", "Only PDF"),
    ("a.txt", b" \n", "No text"),
    ("a.txt", b"\x81\x8d", "could not be read"),
    ("a.pdf", pdf_file(), "Scanned"),
    ("a.pdf", pdf_file("secret"), "password"),
    ("a.pdf", b"broken", "damaged"),
    ("a.docx", b"broken", "damaged"),
])
def test_files_that_cannot_be_used_are_explained(name, data, message):
    with pytest.raises(FileError, match=message):
        read_file(name, data)


def test_no_word_is_lost_when_text_is_split():
    words = [f"word{number}" for number in range(1000)]
    parts = split_text(" ".join(words))
    assert all(len(part) <= CHUNK_SIZE for part in parts)
    assert set(" ".join(parts).split()) == set(words)
    # Each part starts with words from the end of the part before
    assert all(set(a.split()) & set(b.split()) for a, b in zip(parts, parts[1:]))


@pytest.mark.parametrize("length", [1, CHUNK_SIZE - 1, CHUNK_SIZE, CHUNK_SIZE + 1, 10_000])
def test_text_without_spaces_can_be_split(length):
    parts = split_text("x" * length)
    assert parts and all(len(part) <= CHUNK_SIZE for part in parts)
    assert sum(map(len, parts)) >= length
