import dataclasses
import json
import sys
import unicodedata

from azvedi.library import catalogue, scan

HULL = {"title": "Options Futures and Other Derivatives", "authors": ["John C. Hull"], "year": 2014}


def accept(library):
    library.edit('state = "proposed"', 'state = "accepted"')


def files(root):
    return {p: p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file() and "cache" not in p.parts}


def test_moved_file_keeps_key(library):
    library.book("study/in/hull.pdf", **HULL)
    library.book("study/stays.pdf", title="Another book that stays")
    library.update()
    accept(library)
    before = library.listed()
    library.move("study/in/hull.pdf", "disk/Options/Hull 2014.pdf")
    assert "moved      study:in/hull.pdf -> disk:Options/Hull 2014.pdf" in library.update()
    after = library.listed()
    assert after.works == before.works
    moved = next(f for f in before.files if f.at == ("study:in/hull.pdf",))
    assert set(after.files) ^ set(before.files) == {
        moved,
        dataclasses.replace(moved, at=("disk:Options/Hull 2014.pdf",)),
    }


def test_new_file_is_proposed(library):
    library.book("study/hull.pdf", **HULL, pages=892, text="ok", toc=[[1, 1, "Intro\tduction"]], sketch=[3, 4])
    library.book("disk/copy of other/hull.pdf", **HULL)
    library.book("disk/x/Иванов_Основы_2001.djvu")
    output = library.update()
    listed = library.listed()
    assert [(w.key, w.state, w.kind, w.year) for w in listed.works] == [
        ("hull-options-futures-and-other-derivatives-2014", "proposed", "book", 2014),
        ("hull-options-futures-and-other-derivatives-2014-2", "proposed", "book", 2014),
        ("ivanov-osnovy-2001-2001", "proposed", "book", 2001),
    ]
    assert listed.works[2].title == "Иванов Основы 2001"
    assert "new 3" in output
    toc = [p.read_text(encoding="utf-8") for p in (library.folder / "library" / "toc").iterdir()]
    assert toc == ["page\tlevel\theading\n1\t1\tIntro duction\n"]
    assert list(json.loads((library.cache / "library-sketch.json").read_text()).values()) == [[3, 4]]


def test_formats_of_one_stem_are_one_work(library):
    library.book("study/a/hull.pdf", title="untitled")
    library.book("study/a/hull.epub", **HULL, isbn=["0-306-40615-2"])
    library.book("study/b/hull.doc")
    library.update()
    listed = library.listed()
    book, other = sorted(listed.works, key=lambda work: work.kind)
    assert (book.kind, book.isbn, other.kind) == ("book", ("9780306406157",), "other")
    assert [f.work for f in listed.files].count(book.key) == 2


def test_preview_writes_nothing(library):
    library.book("study/hull.pdf", **HULL, toc=[[1, 1, "Intro"]])
    library.book("study/gone.pdf")
    library.update()
    library.book("study/new.pdf", toc=[[1, 1, "New"]])
    library.move("study/hull.pdf", "study/moved.pdf")
    (library.study / "gone.pdf").unlink()
    before = files(library.root)
    code, output = library.run("update")
    assert code == 0
    assert "preview, nothing written" in output
    assert all(kind in output for kind in ("new ", "moved ", "removed "))
    after = files(library.root)
    after.pop(library.root / "fake_book_info.py.log")
    before.pop(library.root / "fake_book_info.py.log")
    assert after == before


def test_absent_place_keeps_rows(library):
    library.book("disk/a/hull.pdf", **HULL)
    library.update()
    before = (library.folder / "library.toml").read_bytes()
    library.disk.rename(library.root / "elsewhere")
    output = library.update()
    assert "note       place disk:" in output
    assert (library.folder / "library.toml").read_bytes() == before
    library.disk.mkdir()
    (library.disk / "notes.txt").write_text("no book here")
    output = library.update()
    assert "place disk:" in output
    assert "holds no book" in output
    assert (library.folder / "library.toml").read_bytes() == before


def test_replaced_file_reopens_work(library):
    library.book("study/hull.pdf", **HULL)
    library.update()
    accept(library)
    old = library.listed().files[0]
    library.book("study/hull.pdf", title="Another text", version=2)
    assert "replaced   study:hull.pdf" in library.update()
    listed = library.listed()
    assert [(w.key, w.state, w.title) for w in listed.works] == [(old.work, "proposed", HULL["title"])]
    assert sorted((f.work, f.at) for f in listed.files) == [(old.work, ()), (old.work, ("study:hull.pdf",))]
    assert library.run("check")[0] == 1


def test_general_survives_update(library):
    library.book("study/hull.pdf", **HULL)
    library.update()
    accept(library)
    library.edit('state = "accepted"', 'state = "accepted"\ngeneral = true')
    library.move("study/hull.pdf", "study/sub/hull.pdf")
    assert "moved      study:hull.pdf -> study:sub/hull.pdf" in library.update()
    assert library.listed().works[0].general is True
    library.book("study/sub/hull.pdf", **HULL, version=2)
    assert "replaced   study:sub/hull.pdf" in library.update()
    listed = library.listed()
    assert (listed.works[0].general, listed.works[0].state) == (True, "proposed")
    assert "general = true" in (library.folder / "library.toml").read_text(encoding="utf-8")


def test_accepted_fields_kept(library):
    library.book("study/hull.pdf", **HULL)
    library.update()
    accept(library)
    library.edit('title = "Options Futures and Other Derivatives"', 'title = "Мой заголовок"')
    library.edit('kind = "book"', 'kind = "paper"\nedition = "9"')
    before = library.listed().works
    library.move("study/hull.pdf", "study/sub/hull.pdf")
    library.book("disk/other.pdf", **HULL)
    library.update()
    assert set(before) <= set(library.listed().works)


def test_copies_and_removal(library):
    library.book("study/hull.pdf", **HULL)
    library.update()
    (library.disk / "hull.pdf").write_bytes((library.study / "hull.pdf").read_bytes())
    library.book("disk/kept.pdf")
    assert "copy       disk:hull.pdf" in library.update()
    (library.disk / "hull.pdf").unlink()
    assert "gone       disk:hull.pdf" in library.update()
    (library.study / "hull.pdf").unlink()
    library.book("study/kept.pdf")
    assert "removed    study:hull.pdf" in library.update()
    assert () in [f.at for f in library.listed().files]


def test_unreadable_file_is_reported_and_its_row_kept(library, monkeypatch):
    library.book("study/hull.pdf", **HULL)
    library.update()
    before = library.listed()
    library.book("study/hull.pdf", version=2)
    original = scan.sha256_of

    def refuse(path):
        if path.name == "hull.pdf":
            raise PermissionError(13, "Permission denied")
        return original(path)

    monkeypatch.setattr(scan, "sha256_of", refuse)
    assert "unreadable study:hull.pdf: Permission denied" in library.update()
    assert library.listed() == before


def test_unreadable_folder_keeps_rows(library, monkeypatch):
    library.book("study/closed/hull.pdf", **HULL)
    library.book("study/open.pdf")
    library.update()
    before = library.listed()
    original = scan.os.scandir

    def refuse(path):
        if str(path).endswith("closed"):
            raise PermissionError(13, "Permission denied", str(path))
        return original(path)

    monkeypatch.setattr(scan.os, "scandir", refuse)
    assert "unreadable study:closed: Permission denied" in library.update()
    assert library.listed() == before


def test_hidden_skipped_and_links_not_followed(library):
    for path in ("study/.git/a.pdf", "study/.venv/a.pdf", "study/node_modules/a.pdf", "study/.hidden.pdf"):
        library.book(path)
    outside = library.book("outside/a.pdf")
    (library.study / "link.pdf").symlink_to(outside)
    (library.study / "linked").symlink_to(outside.parent)
    library.book("study/UPPER.PDF")
    library.update()
    assert [f.at for f in library.listed().files] == [("study:UPPER.PDF",)]


def test_names_are_nfc_and_the_real_file_opens(library):
    name = unicodedata.normalize("NFD", "Йод.pdf")
    library.book(f"study/{name}", title="A title from the file")
    library.update()
    listed = library.listed()
    assert listed.files[0].at == ("study:" + unicodedata.normalize("NFC", name),)
    assert listed.works[0].title == "A title from the file"
    assert library.update().endswith("; nothing to write\n")


def test_unchanged_files_are_not_hashed_again(library, monkeypatch):
    library.book("study/hull.pdf", **HULL)
    library.update()
    monkeypatch.setattr(scan, "sha256_of", lambda path: 1 / 0)
    library.update()


def test_adapter_reads_new_files_only(library):
    library.book("study/a.pdf")
    library.update()
    library.book("study/b.pdf")
    library.update()
    log = (library.root / "fake_book_info.py.log").read_text().splitlines()
    assert [line.rsplit("/", 1)[1] for line in log] == ["a.pdf", "b.pdf"]


def test_failed_adapter_writes_nothing(library):
    library.book("study/a.pdf")
    before = (library.folder / "library.toml").read_bytes()
    library.use_adapter(sys.executable, "-c", "raise SystemExit('boom')")
    code, output = library.run("update", "--write")
    assert code == 2
    assert "boom" in output
    library.use_adapter("no-such-command-azvedi")
    assert library.run("update", "--write")[0] == 2
    assert (library.folder / "library.toml").read_bytes() == before


def test_old_keys_imported_by_hash(library, tmp_path):
    book = library.book("study/hull.pdf", **HULL)
    registry = tmp_path / "MATERIALS.jsonl"
    rows = [
        {"key": "lib:options-books-hull", "sha256_16": scan.sha256_of(book)[:16]},
        {"key": "lib:lost", "sha256_16": "0" * 16},
    ]
    registry.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    output = library.update("--old-registry", str(registry))
    assert "old-key    options-books-hull" in output
    assert "old key lost: no listed file" in output
    assert library.listed().files[0].old_keys == ("options-books-hull",)
    library.edit("old_keys = [", "old_keys = [] # ")
    library.update("--old-registry", str(registry))
    assert library.listed().files[0].old_keys == ("options-books-hull",)
    assert catalogue.problems(library.listed()) == []


def test_nested_places_refused(library):
    inner = library.study / "inner"
    inner.mkdir()
    code, output = library.run("place", "inner", str(inner))
    assert code == 2
    assert "nested places" in output
    assert library.run("place", "outer", str(library.root))[0] == 2
    assert library.run("place", "same", str(library.study))[0] == 2
    text = library.config.read_text(encoding="utf-8")
    library.config.write_text(text + f'inner = "{inner}"\n', encoding="utf-8")
    assert library.run("update")[0] == 2


def test_last_book_moved_out_of_a_place_keeps_its_old_name(library):
    """A place without a single book may be unmounted, so the design leaves its rows: the move reads as a copy."""
    library.book("study/hull.pdf", **HULL)
    library.update()
    library.move("study/hull.pdf", "disk/hull.pdf")
    assert "holds no book" in library.update()
    assert library.listed().files[0].at == ("disk:hull.pdf", "study:hull.pdf")
