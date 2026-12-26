import pytest

from azvedi.contract import schema
from azvedi.library import catalogue

SHA = "a" * 64


def sample():
    works = [
        catalogue.Work("b-book", "accepted", "book", 'Say "no"', ("Автор",), 2001, "2", ("9780306406157",), ("o",))
    ]
    works.append(catalogue.Work("a-paper", "proposed", "paper", "T"))
    files = [catalogue.File("b-book", SHA, 3, "pdf", 10, "ok", ("disk:Опционы/a b.pdf", "study:a.pdf"), ("old",))]
    return catalogue.build(works, files, {"o": "Опционы"}, {"disk:Опционы": ["o"]})


def test_round_trip_in_a_fixed_order(tmp_path):
    catalogue.save(sample(), tmp_path)
    assert catalogue.load(tmp_path) == sample()
    assert [w.key for w in catalogue.load(tmp_path).works] == ["a-paper", "b-book"]
    assert (tmp_path / "library.toml").read_text(encoding="utf-8").startswith("# The azvedi library")
    assert "Comments are not kept" in (tmp_path / "library.toml").read_text(encoding="utf-8")
    assert [p.name for p in tmp_path.iterdir()] == ["library.toml"]


def test_empty_catalogue_round_trip(tmp_path):
    catalogue.save(catalogue.Catalogue(), tmp_path)
    assert catalogue.load(tmp_path) == catalogue.Catalogue()


def test_check_reports_inconsistencies(library):
    work = '[[work]]\nkey = "one"\nstate = "accepted"\nkind = "book"\ntitle = "T"\ntopics = ["nope"]\n'
    other = '[[work]]\nkey = "two"\nstate = "accepted"\nkind = "book"\ntitle = "T"\n'
    file = '[[file]]\nwork = "{}"\nsha256 = "{}"\nbytes = 1\nformat = "pdf"\nat = [{}]\nold_keys = [{}]\n'
    text = 'schema = 1\n[folders]\n"disk:x" = ["gone"]\n' + work + work + other
    text += file.format("one", "a" * 64, '"disk:a.pdf"', '"k", "two"')
    text += file.format("missing", "b" * 64, "", '"k"')
    (library.folder / "library.toml").write_text(text, encoding="utf-8")
    code, output = library.run("check")
    assert code == 1
    for expected in (
        "duplicate key: one",
        "duplicate old key: k",
        "old key two is the key of another work",
        "unknown work missing",
        "of missing: no copy left",
        "work one: undeclared topic nope",
        "folder disk:x: undeclared topic gone",
    ):
        assert f"{expected}" in output


def test_clean_catalogue_passes(library):
    assert library.run("check") == (0, "summary: works 0, files 0, errors 0\n")


@pytest.mark.parametrize(
    "text",
    [
        'schema = 1\nbook_info = ["rm"]\n',
        'schema = 1\n[[work]]\nkey = "a"\nstate = "accepted"\nkind = "book"\ntitle = "T"\ncommand = ["rm"]\n',
        f'schema = 1\n[[file]]\nwork = "a"\nsha256 = "{SHA}"\nbytes = 1\nformat = "pdf"\ncommand = "rm"\n',
    ],
)
def test_command_in_catalogue_refused(tmp_path, text):
    (tmp_path / "library.toml").write_text(text, encoding="utf-8")
    with pytest.raises(schema.RecordError, match="unknown field"):
        catalogue.load(tmp_path)


def test_no_absolute_path_in_the_catalogue(library):
    library.book("study/a.pdf")
    library.update()
    assert str(library.root) not in (library.folder / "library.toml").read_text(encoding="utf-8")


def test_topic_order_survives_save_and_load(tmp_path):
    work = catalogue.Work("k", "proposed", "book", "T", topics=("risk", "options", "python"))
    names = {"options": "o", "python": "p", "risk": "r"}
    catalogue.save(catalogue.build([work], [], names, {}), tmp_path)
    assert catalogue.load(tmp_path).works[0].topics == ("risk", "options", "python")


def test_general_round_trips(tmp_path):
    listed = catalogue.build(
        [
            catalogue.Work("a-marked", "accepted", "book", "M", general=True),
            catalogue.Work("b-plain", "accepted", "book", "P"),
            catalogue.Work("c-false", "accepted", "book", "F", general=False),
        ],
        [],
        {},
        {},
    )
    catalogue.save(listed, tmp_path)
    saved = (tmp_path / catalogue.FILE_NAME).read_text(encoding="utf-8")
    assert saved.count("general") == 1
    assert "general = true" in saved
    assert [work.general for work in catalogue.load(tmp_path).works] == [True, False, False]


def test_general_false_is_valid_input(tmp_path):
    (tmp_path / "library.toml").write_text(
        'schema = 1\n[[work]]\nkey = "k"\nstate = "accepted"\nkind = "book"\ntitle = "T"\ngeneral = false\n',
        encoding="utf-8",
    )
    assert catalogue.load(tmp_path).works[0].general is False


def test_general_must_be_boolean(tmp_path):
    (tmp_path / "library.toml").write_text(
        'schema = 1\n[[work]]\nkey = "k"\nstate = "accepted"\nkind = "book"\ntitle = "T"\ngeneral = "yes"\n',
        encoding="utf-8",
    )
    with pytest.raises(schema.RecordError, match="expected boolean"):
        catalogue.load(tmp_path)
