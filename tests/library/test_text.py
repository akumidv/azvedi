import dataclasses
import hashlib
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

from azvedi.contract import schema
from azvedi.library import places, text


@pytest.fixture
def indexable(library, page_text):
    """The catalogue fixture with a fake `page_text` adapter as well."""
    machine = places.load(library.config)
    places.save(dataclasses.replace(machine, page_text=page_text.command), library.config)
    library.extracted = page_text.read_count
    return library


def add(library, name, *content, **metadata):
    metadata.setdefault("title", name.rsplit(".", 1)[0].title())
    metadata.setdefault("text", "ok")
    path = library.book(f"study/{name}", content=list(content), **metadata)
    library.update()
    return path


def key_of(library, title):
    return next(work.key for work in library.listed().works if work.title == title)


def test_index_is_incremental(indexable, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    add(indexable, "one.pdf", "alpha")
    assert indexable.run("index")[1].splitlines()[-1] == (
        "summary: indexed 1, already there 0, without text 0, failed 0"
    )
    add(indexable, "two.pdf", "beta")
    add(indexable, "bad.pdf", "gamma", broken=True)
    add(indexable, "scan.pdf", "", text="scan")
    add(indexable, "empty.pdf", "   ")
    add(indexable, "old.djvu", "delta", text="unknown")
    code, output = indexable.run("index")
    assert code == 1
    assert "failed    bad  pdf: page_text failed with exit code 1: the book is broken" in output
    assert "no text   empty  pdf" in output
    assert output.splitlines()[-1] == "summary: indexed 1, already there 1, without text 3, failed 1"
    assert indexable.extracted() == 4
    assert indexable.run("find", "beta")[0] == 0
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}")
    assert "indexed   old  djvu" in indexable.run("index")[1]


def test_find_names_page(indexable):
    path = add(indexable, "options.pdf", "Preface.", "A covered\ncall writes calls against stock.", "The end of calls.")
    add(indexable, "cooking.pdf", "A call to the kitchen.")
    assert "2 listed file(s) with text not indexed yet" in indexable.run("find", "call")[1]
    assert indexable.run("index")[0] == 0
    code, output = indexable.run("find", "covered", "calls")
    key = key_of(indexable, "Options")
    assert code == 0
    assert output == (
        f"text:\n{key}  Options  [proposed]\n  {path}\n"
        "    p. 2  A covered call writes calls against stock.\n"
        "summary: 0 work(s), 1 with pages in the text; p. is the page number in the PDF file, not the printed one\n"
    )
    assert indexable.run("find", "kitch*")[0] == 0
    assert indexable.run("find", "kitch")[0] == 1
    # Query syntax of the index is only words to a user.
    assert indexable.run("find", "covered", "OR", "kitchen")[0] == 1
    for odd in ('"', "NEAR(", "text:call", "-", "*", "a^b"):
        assert indexable.run("find", odd)[0] in (0, 1)


def test_find_limits_and_scope(indexable):
    add(indexable, "many.pdf", *["spread"] * 5)
    add(indexable, "other.pdf", "spread spread and much more text that ranks lower than the short pages")
    assert indexable.run("index")[0] == 0
    output = indexable.run("find", "spread")[1]
    assert output.count("    p. ") == 4
    assert "2 with pages in the text" in output
    assert "1 with pages in the text" in indexable.run("find", "spread", "--limit", "1")[1]
    output = indexable.run("find", "spread", "--work", key_of(indexable, "Other"))[1]
    assert "other.pdf" in output
    assert "many.pdf" not in output
    indexable.edit('title = "Many"', 'title = "Many"\ntopics = ["t"]')
    indexable.edit("[topics]", '[topics]\nt = "T"')
    assert "other.pdf" not in indexable.run("find", "spread", "--topic", "t")[1]
    assert indexable.run("find", "spread", "--topic", "none")[0] == 2
    assert indexable.run("find", "spread", "--limit", "0")[0] == 2


def test_read_pages(indexable):
    path = add(indexable, "book.pdf", "one", "two ﬁne soft­ware \x1b[2J", "three", "four")
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    key = key_of(indexable, "Book")
    code, output = indexable.run("read", f"lib:{key}@pdf", "--pages", "2-3")
    assert code == 0
    assert output == (
        f"lib:{key}  pdf  sha256 {sha256}\n{path}\n"
        "=== page 2 ===\ntwo fine software  [2J\n=== page 3 ===\nthree\nsummary: 2 page(s)\n"
    )
    assert indexable.run("read", key, "--pages", "4-9")[1].endswith("summary: 1 page(s); the file ends at page 4\n")
    assert indexable.extracted() == 1
    for wrong in ("0", "3-2", "x", "1-41", "5"):
        assert indexable.run("read", key, "--pages", wrong)[0] == 2
    assert indexable.run("read", "nothing", "--pages", "1")[0] == 2
    path.write_text("changed", encoding="utf-8")
    code, output = indexable.run("read", key, "--pages", "1")
    assert code == 2
    assert "differs from the catalogue" in output


def test_interrupted_file_leaves_nothing(tmp_path):
    database = tmp_path / "text.sqlite"
    book = tmp_path / "book.pdf"
    book.write_text("x", encoding="utf-8")
    adapter = tmp_path / "half.py"
    adapter.write_text('print(\'{"page": 1, "text": "half"}\')\nprint("not json")\n', encoding="utf-8")
    job = text.Job("book", hashlib.sha256(b"x").hexdigest(), (book,))
    [outcome] = text.index(database, [job], (sys.executable, str(adapter)))
    assert outcome.error
    assert text.indexed(database) == {}
    assert text.pages(database, job.sha256) == []


def test_without_fts5(tmp_path, monkeypatch):
    monkeypatch.setattr(text, "_TABLES", ("CREATE VIRTUAL TABLE words USING fts5_absent (text)",))
    with pytest.raises(schema.RecordError, match="no FTS5"):
        text.pages(tmp_path / "text.sqlite", "0")


def test_machine_file_without_page_text(library):
    assert "page_text =" not in library.config.read_text(encoding="utf-8")
    assert places.load(library.config).page_text == places.PAGE_TEXT
    assert places.PAGE_TEXT[-1] == "{adapters}/page_text.py"
    assert places.PAGE_TEXT[:-1] == places.BOOK_INFO[:-1]


def test_index_again_replaces_the_text(indexable):
    add(indexable, "book.pdf", "alpha", "beta")
    key = key_of(indexable, "Book")
    assert indexable.run("index")[0] == 0
    assert indexable.run("find", "alpha")[0] == 0
    adapter = indexable.root / "gamma.py"
    adapter.write_text(
        "import json, sys\n"
        'with open(sys.argv[1], encoding="utf-8") as handle:\n'
        "    json.load(handle)\n"
        'print(json.dumps({"page": 1, "text": "gamma", "extractor": "fake"}))\n',
        encoding="utf-8",
    )
    machine = places.load(indexable.config)
    places.save(dataclasses.replace(machine, page_text=(sys.executable, str(adapter))), indexable.config)
    code, output = indexable.run("index", "--again", "--work", key)
    assert code == 0 and "indexed" in output
    assert indexable.run("find", "alpha")[0] == 1
    assert indexable.run("find", "gamma")[0] == 0
    assert "=== page 1 ===\ngamma" in indexable.run("read", key, "--pages", "1")[1]
    with sqlite3.connect(indexable.cache / text.DATABASE) as connection:
        connection.execute("INSERT INTO words(words, rank) VALUES('integrity-check', 1)")


def test_index_again_failure_keeps_the_old_pages(indexable):
    add(indexable, "book.pdf", "alpha")
    key = key_of(indexable, "Book")
    assert indexable.run("index")[0] == 0
    adapter = indexable.root / "broken.py"
    adapter.write_text("import sys\nsys.exit('the book is broken')\n", encoding="utf-8")
    machine = places.load(indexable.config)
    places.save(dataclasses.replace(machine, page_text=(sys.executable, str(adapter))), indexable.config)
    code, output = indexable.run("index", "--again", "--work", key)
    assert code == 1 and "failed" in output
    assert indexable.run("find", "alpha")[0] == 0
    assert "=== page 1 ===\nalpha" in indexable.run("read", key, "--pages", "1")[1]


def test_index_again_needs_a_scope(indexable):
    code, output = indexable.run("index", "--again")
    assert code == 2
    assert "--work" in output and "--topic" in output


def copies_of(library, name):
    """One file listed with a copy in each place, as paths in the catalogue's order."""
    path = add(library, name, "alpha")
    shutil.copyfile(path, library.disk / name)
    library.update()
    machine = places.load(library.config)
    [file] = library.listed().files
    assert len(file.at) == 2
    return [Path(places.locate(at, machine)) for at in file.at]


def test_index_tries_the_next_copy(indexable, page_text):
    first, second = copies_of(indexable, "twin.pdf")
    first.write_text("altered", encoding="utf-8")
    assert indexable.run("index")[0] == 0
    log = page_text.adapter.with_name(page_text.adapter.name + ".log")
    assert log.read_text(encoding="utf-8").splitlines() == [str(second)]
    assert indexable.run("find", "alpha")[0] == 0
    code, output = indexable.run("read", key_of(indexable, "Twin"), "--pages", "1")
    assert code == 0 and str(second) in output


def test_index_fails_when_every_copy_differs(indexable):
    first, second = copies_of(indexable, "twin.pdf")
    for number, path in enumerate((first, second), 1):
        path.write_text(f"altered {number}", encoding="utf-8")
    code, output = indexable.run("index")
    assert code == 1 and "failed" in output
    assert str(first) in output and str(second) in output
    assert "differs from the catalogue" in output
    assert "run `azvedi library update`" in output


def test_find_puts_general_last(indexable):
    add(indexable, "plain.pdf", "alpha word", title="Alpha plain")
    add(indexable, "wide.pdf", "alpha word", title="Alpha wide")
    indexable.edit('title = "Alpha wide"', 'title = "Alpha wide"\ngeneral = true')
    plain, wide = key_of(indexable, "Alpha plain"), key_of(indexable, "Alpha wide")
    assert indexable.run("index")[0] == 0
    code, output = indexable.run("find", "alpha")
    assert code == 0
    works, text = output.split("text:\n")
    assert works.index(plain) < works.index(wide)
    assert "[proposed, general]" in works
    assert text.index(plain) < text.index(wide)
    code, output = indexable.run("find", "alpha", "--limit", "1")
    assert code == 0
    text = output.split("text:\n")[1]
    assert text.startswith(plain)
    assert wide not in text
