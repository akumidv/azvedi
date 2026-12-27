import tomllib

from azvedi import cli
from azvedi.checks import run
from azvedi.contract import schema, study

UNIT = "tea/questions/01_brewing/02_steep"


def test_new_unit_waits_for_its_plan(consumer, capsys):
    assert cli.main(["new", UNIT, "--title", "01.02 Настаивание", "--root", str(consumer)]) == 0
    article = (consumer / UNIT / "README.md").read_text(encoding="utf-8")
    assert article.startswith("# 01.02 Настаивание\n\n**Статус:** черновик\n\n**Результат:**")
    messages = " ".join(str(f) for f in run.run(consumer, study.load(consumer / "study.toml"), [UNIT]).findings)
    assert "README.toml" in messages and "outcome" in messages  # an empty plan is an error, not an old unit


def test_new_never_overwrites(consumer, capsys):
    path = "tea/questions/01_brewing/01_time"
    before = (consumer / path / "README.md").read_bytes()
    assert cli.main(["new", path, "--title", "x", "--root", str(consumer)]) == 2
    assert (consumer / path / "README.md").read_bytes() == before
    assert not (consumer / path / "README.toml").exists()


def test_new_outside_the_layout_is_reported(consumer, capsys):
    assert cli.main(["new", "notes/x", "--title", "x", "--root", str(consumer)]) == 1
    assert "matches no `unit` pattern" in capsys.readouterr().out


def test_data_file_carries_the_heading_and_an_empty_plan(consumer, capsys):
    cli.main(["new", UNIT, "--title", "x", "--root", str(consumer)])
    text = (consumer / UNIT / "README.toml").read_text(encoding="utf-8")
    assert text.startswith("# Technical data of the article.")
    assert "\nschema = 1\n" in text  # the data file's own field, active
    assert tomllib.loads(text)["plan"]["outcome"] == ""  # the file is valid TOML with a plan to fill in


def test_plan_template_lists_the_allowed_values(consumer, capsys):
    cli.main(["new", UNIT, "--title", "x", "--root", str(consumer)])
    text = (consumer / UNIT / "README.toml").read_text(encoding="utf-8")
    claim = schema.load_schema("skeleton")["properties"]["claim"]["items"]["properties"]
    for name in ("kind", "planned_evidence", "section"):
        assert " | ".join(claim[name]["enum"]) in text
