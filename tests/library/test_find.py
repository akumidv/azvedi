import unicodedata

from azvedi.library import catalogue, places

TOC = [[3, 1, "Introduction"], [12, 2, "The Covered  Call strategy"]]


def shelf(library, **metadata):
    library.book("study/a.pdf", **{"title": "Option strategies", "authors": ["Ann Lee"], "year": 2001, **metadata})
    library.book("disk/b.pdf", title="Cooking")
    library.update()


def test_title_and_heading(library):
    shelf(library, toc=TOC)
    path = library.study / "a.pdf"
    code, output = library.run("find", "OPTION", "lee")
    assert code == 0
    assert output == (
        f"lee-option-strategies-2001  Option strategies  (Ann Lee, 2001)  [proposed]\n  {path}\n"
        "summary: 1 work(s); p. is the page number in the PDF file, not the printed one\n"
    )
    code, output = library.run("find", "call", "covered")
    assert code == 0
    assert f"  {path}\n    p. 12  The Covered Call strategy\n" in output
    assert "Cooking" not in output


def test_words_split_between_title_and_heading_do_not_match(library):
    shelf(library, toc=TOC)
    code, output = library.run("find", "strategies", "introduction")
    assert code == 1
    assert output.startswith("summary: 0 work(s)")


def test_topic_label_and_many_headings(library):
    shelf(library, toc=[[page, 1, f"Spread {page}"] for page in range(1, 14)])
    library.edit('title = "Option strategies"', 'title = "Option strategies"\ntopics = ["options"]')
    library.edit("[topics]", '[topics]\noptions = "Опционы"')
    assert library.run("find", "опцион")[0] == 0
    output = library.run("find", "spread")[1]
    assert "    p. 10  Spread 10\n    ... 3 more\n" in output
    assert "Spread 11" not in output


def test_list_by_topic(library):
    shelf(library)
    library.edit('title = "Cooking"', 'title = "Cooking"\ntopics = ["food"]')
    library.edit("[topics]", '[topics]\nfood = "Food"')
    code, output = library.run("list", "--topic", "food")
    assert code == 0
    assert "Cooking" in output
    assert f"  {library.disk / 'b.pdf'}\n" in output
    assert "Option" not in output
    code, output = library.run("list", "--topic", "nothing")
    assert code == 2
    assert "food" in output


def test_place_not_on_this_machine_keeps_its_name(library):
    shelf(library)
    (library.study / "a.pdf").unlink()
    assert "  study:a.pdf\n" in library.run("find", "option")[1]


def test_locate_stays_inside_the_place(library):
    machine = places.load(library.config)
    (library.root / "outside.pdf").write_text("x", encoding="utf-8")
    for at in ("study:../outside.pdf", f"study:{library.root / 'outside.pdf'}", "nowhere:a.pdf"):
        assert places.locate(at, machine) == at


def test_locate_other_unicode_form(library):
    name = unicodedata.normalize("NFD", "йод.pdf")
    (library.study / name).write_text("x", encoding="utf-8")
    at = "study:" + unicodedata.normalize("NFC", name)
    assert places.locate(at, places.load(library.config)) == str(library.study / name)


def test_missing_table_of_contents_is_empty(tmp_path):
    assert catalogue.load_toc("0" * 64, tmp_path) == []
