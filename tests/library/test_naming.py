import unicodedata

import pytest

from azvedi.library import naming


def test_cyrillic_slug():
    assert naming.slug("Йод и Ёж: щётка, объём") == "yod-i-ezh-schetka-obem"
    assert naming.slug(unicodedata.normalize("NFD", "Майкл")) == "maykl"
    assert naming.slug("Café O'Neil") == "cafe-oneil"
    assert naming.key("Основы теории", ["Иванов И. И."], 1999, set()) == "ivanov-osnovy-teorii-1999"


@pytest.mark.parametrize(
    ("author", "expected"),
    [("John C. Hull", "Hull"), ("Hull, John C.", "Hull"), ("Alan White Jr.", "White"), ("Иванов И.И.", "Иванов")],
)
def test_surname(author, expected):
    assert naming.surname(author) == expected


def test_key_is_cut_at_a_word_and_made_unique():
    title = "a very long title " * 8
    first = naming.key(title, ["John Hull"], 2014, set())
    assert len(first) <= 60
    assert first.startswith("hull-a-very-long-title")
    assert first.endswith("-2014")
    assert set(first.split("-")) <= {"hull", "a", "very", "long", "title", "2014"}
    second = naming.key(title, ["John Hull"], 2014, {first})
    assert second.endswith("-2014-2")
    assert len(second) <= 60
    assert naming.key("漢字", [], None, {"work"}) == "work-2"


@pytest.mark.parametrize("junk", ["", "abc", "Untitled-1", "Microsoft Word - ch1", "book_final", "paper.dvi"])
def test_junk_title_gives_the_file_name(junk):
    assert naming.title(junk, "20240101_Good__name") == "Good name"


def test_year_from_name():
    assert naming.year_in_name("Hull 9e (2014)", 2027) == 2014
    assert naming.year_in_name("scan 20240101 p1850", 2027) is None


def test_isbn_10_and_13_are_equal():
    assert naming.isbn13("0-306-40615-2") == naming.isbn13("ISBN: 978-0-306-40615-7") == "9780306406157"
    assert naming.isbn13("0-306-40615-3") == naming.isbn13("9780306406158") == ""
