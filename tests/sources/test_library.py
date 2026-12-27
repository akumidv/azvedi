import hashlib
import json

import pytest

from azvedi.contract import schema, study
from azvedi.library import keys
from azvedi.sources import library

PAGE = "<html><head><title>T</title></head><body><p>A knot</p><script>x()</script><p>holds.</p></body></html>"


@pytest.fixture
def shelf(project):
    project.write("sources/web/knots.html", PAGE)
    row = {"key": "web:Knots", "path": "web/knots.html", "sha256": hashlib.sha256(PAGE.encode()).hexdigest()}
    project.write("sources/manifest.json", json.dumps([row]))
    return project


def copies(project, *keys):
    return library.copies(keys, project.root, study.load(project.root / "study.toml"))


def test_cited_keys_once_outside_code():
    text = "See `web:a` and `doi:10.1/x`, again `web:a`.\n\n```\n`web:hidden`\n```\n"
    assert library.cited(text) == ["web:a", "doi:10.1/x"]


def test_copy_found_by_key(shelf):
    found = copies(shelf, "web:knots", "web:other")
    assert list(found) == ["web:knots"]
    assert library.text_of(found["web:knots"], ()).split() == ["A", "knot", "holds."]


def test_changed_copy_refused(shelf):
    shelf.write("sources/web/knots.html", "other")
    with pytest.raises(schema.RecordError, match="differs from the manifest"):
        copies(shelf, "web:knots")


def test_pdf_needs_command(shelf, tmp_path):
    file = tmp_path / "a.pdf"
    file.write_bytes(b"%PDF-1.4")
    with pytest.raises(schema.RecordError, match="pdf_text"):
        library.text_of(library.Copy("web:a", file, ""), ())


def book_copies(project, bookshelf, *cited):
    contract = study.load(project.root / "study.toml")
    return library.copies(cited, project.root, contract, keys.shelf(bookshelf.environ))


def test_old_library_key_resolves(project, bookshelf):
    path = bookshelf.add("hull-options-2014", ["one", "two"], old_keys=("books-hull@v2",))
    found = book_copies(project, bookshelf, "lib:books-hull@v2")["lib:books-hull@v2"]
    assert (found.path, found.sha256) == (path, hashlib.sha256(path.read_bytes()).hexdigest())
    assert library.text_of(found, ()) == "=== page 1 ===\none\n=== page 2 ===\ntwo\n"


def test_format_suffix_and_order(project, bookshelf):
    epub = bookshelf.add("two-forms", ["part"], form="epub")
    pdf = bookshelf.add("two-forms", ["page"])
    found = book_copies(project, bookshelf, "lib:two-forms", "lib:two-forms@epub", "lib:two-forms@fb2", "lib:none")
    assert [(key, copy.path) for key, copy in found.items()] == [("lib:two-forms", pdf), ("lib:two-forms@epub", epub)]
    assert library.text_of(found["lib:two-forms@epub"], ()) == "=== part 1 ===\npart\n"
    pdf.unlink()
    assert book_copies(project, bookshelf, "lib:two-forms")["lib:two-forms"].path == epub


def test_library_keys_and_manifest_together(shelf, bookshelf):
    bookshelf.add("book", ["text"])
    assert list(book_copies(shelf, bookshelf, "web:knots", "lib:book")) == ["web:knots", "lib:book"]
    assert list(copies(shelf, "web:knots", "lib:book")) == ["web:knots"]


def test_changed_library_file_refused(project, bookshelf):
    bookshelf.add("book", ["text"]).write_text("other bytes", encoding="utf-8")
    with pytest.raises(schema.RecordError, match=r"lib:book.*differs from the catalogue"):
        book_copies(project, bookshelf, "lib:book")


def test_a_git_file_is_given_as_it_is(tmp_path):
    file = tmp_path / "a.py"
    file.write_text('PAGE = "<div>x</div>"\n', encoding="utf-8")
    assert library.text_of(library.Copy("git:org/repo@0123abc", file, ""), ()) == 'PAGE = "<div>x</div>"\n'


def test_visible_text_drops_tags_scripts_and_styles():
    page = "<article><style>a{}</style><sec>One<script>x()</script></sec> two</article> three"
    assert library.visible(page).split() == ["One", "two", "three"]
