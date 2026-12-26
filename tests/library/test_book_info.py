"""The pure functions of the adapter and its readers that need no pypdf."""

import importlib.util
import json
import subprocess
import sys
import zipfile
from importlib import resources

import pytest

ADAPTER = resources.files("azvedi") / "templates" / "adapters" / "book_info.py"
SPEC = importlib.util.spec_from_file_location("book_info", str(ADAPTER))
book_info = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(book_info)

WORDS = " ".join(f"word{chr(97 + i % 26)}{chr(97 + i // 26)}" for i in range(300))
CONTAINER = '<container><rootfiles><rootfile full-path="O/content.opf"/></rootfiles></container>'
OPF = """<package><metadata><dc:title>A &amp; B</dc:title><dc:creator opf:role="aut">Ann Lee</dc:creator>
<dc:date>2003-01-02</dc:date><dc:identifier>urn:isbn:978-0-306-40615-7</dc:identifier></metadata>
<manifest><item id="c" href="text%201.xhtml"/></manifest><spine><itemref idref="c"/></spine></package>"""


def epub(path, body=WORDS):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("META-INF/container.xml", CONTAINER)
        archive.writestr("O/content.opf", OPF)
        archive.writestr("O/text 1.xhtml", f"<html><body><p>{body}</p><script>x()</script></body></html>")
    return path


def test_isbns_need_a_checksum():
    text = "ISBN-10: 0-306-40615-2\nISBN 978-0-306-40615-7 (hbk) 9780306406158 and 1234567890"
    assert book_info.isbns(text) == ["0306406152", "9780306406157"]
    assert book_info.valid_isbn("080442957X") == "080442957X"


def test_sketch_is_stable_and_bounded():
    assert book_info.sketch("one two three four") == []
    first = book_info.sketch(WORDS)
    assert first == book_info.sketch(WORDS.upper())
    assert first == sorted(first)
    assert len(book_info.sketch(" ".join([WORDS, WORDS[::-1]]))) == 200
    assert all(0 <= value < 2**48 for value in first)


def test_authors_split_without_commas():
    assert book_info.split_authors("Hull, John; Ann Lee and Bo & Cy") == ["Hull, John", "Ann Lee", "Bo", "Cy"]


def test_epub(tmp_path):
    found = book_info.record(str(epub(tmp_path / "a.epub")))
    assert (found["title"], found["authors"], found["year"]) == ("A & B", ["Ann Lee"], 2003)
    assert found["isbn"] == ["9780306406157"]
    assert found["text"] == "ok"
    assert found["sketch"]


def test_epub_read_is_capped(tmp_path, monkeypatch):
    path = epub(tmp_path / "a.epub", "x " * 100_000)
    monkeypatch.setattr(book_info, "BYTE_CAP", 2000)
    assert len(book_info.read_epub(path)["sketch"]) <= 200
    monkeypatch.setattr(book_info, "BYTE_CAP", 10)
    assert book_info.record(str(path))["error"]


def test_fb2_without_entity_expansion(tmp_path):
    path = tmp_path / "a.fb2"
    text = f"""<?xml version="1.0" encoding="windows-1251"?><!DOCTYPE x [<!ENTITY boom "BOOMBOOM">]>
<FictionBook><description><title-info><author><first-name>Иван</first-name><last-name>Петров</last-name></author>
<book-title>Книга &boom;</book-title></title-info><publish-info><year>1998</year></publish-info></description>
<body><p>{WORDS}</p></body><binary>zzz</binary></FictionBook>"""
    path.write_bytes(text.encode("cp1251"))
    found = book_info.record(str(path))
    assert (found["title"], found["authors"], found["year"]) == ("Книга &boom;", ["Иван Петров"], 1998)
    assert found["text"] == "ok"


@pytest.mark.parametrize("name", ["a.djvu", "a.docx"])
def test_other_formats_are_unknown(name):
    assert book_info.record(name) == {"path": name, "text": "unknown"}


def test_run_as_a_command_survives_a_broken_file(tmp_path):
    good = epub(tmp_path / "a.epub")
    broken = tmp_path / "b.epub"
    broken.write_bytes(b"not a zip")
    done = subprocess.run(
        [sys.executable, "-I", str(ADAPTER)],
        input=json.dumps([str(good), str(broken), "c.mobi"]),
        capture_output=True,
        text=True,
        check=True,
    )
    records = [json.loads(line) for line in done.stdout.splitlines()]
    assert [r["path"] for r in records] == [str(good), str(broken), "c.mobi"]
    assert "BadZipFile" in records[1]["error"]
