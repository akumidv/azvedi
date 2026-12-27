import tomllib

import pytest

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


OLD = "tea/questions/01_brewing/01_time"


def files_of(root):
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


def test_a_plan_beside_an_article(consumer, capsys):
    """R48.1: the data file appears, nothing else changes, and no title is asked for."""
    before = files_of(consumer)
    assert cli.main(["new", OLD, "--plan", "--root", str(consumer)]) == 0
    printed = capsys.readouterr().out
    assert f"created {OLD}/README.toml\n" in printed
    assert "has not read the article" in printed and "author.md" in printed
    after = files_of(consumer)
    assert {path for path in after if after[path] != before.get(path)} == {consumer / OLD / "README.toml"}
    assert set(before) <= set(after)
    text = (consumer / OLD / "README.toml").read_text(encoding="utf-8")
    assert tomllib.loads(text)["plan"]["outcome"] == "" and "$" not in text


@pytest.mark.parametrize(
    ("path", "title", "reason"),
    [
        (UNIT, [], "no article of a unit"),
        (OLD, ["--title", "x"], "--title is refused with --plan"),
        (OLD, ["--title", ""], "--title is refused with --plan"),
        ("tea/questions/01_brewing/01_time", [], "already has README.toml"),
    ],
)
def test_a_plan_is_refused(consumer, capsys, path, title, reason):
    """R48.2: no article, a data file already there, or a title: nothing is written and the reason is named."""
    if reason.startswith("already"):
        (consumer / path / "README.toml").write_text("schema = 1\n", encoding="utf-8")
    before = files_of(consumer)
    assert cli.main(["new", path, "--plan", *title, "--root", str(consumer)]) != 0
    assert reason in capsys.readouterr().err
    assert files_of(consumer) == before


def test_new_needs_a_title_without_a_plan(consumer, capsys):
    assert cli.main(["new", UNIT, "--root", str(consumer)]) == 2
    assert "--title is required" in capsys.readouterr().err
    assert not (consumer / UNIT).exists()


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
    topic = schema.load_schema("skeleton")["properties"]["topic"]["items"]["properties"]
    assert " | ".join(topic["treat"]["enum"]) in text


def test_plan_template_topic_block_is_valid_once_uncommented(consumer, capsys):
    cli.main(["new", UNIT, "--title", "x", "--root", str(consumer)])
    text = (consumer / UNIT / "README.toml").read_text(encoding="utf-8")
    start = text.index("# [[plan.topic]]")
    block = text[start : text.index("\n\n", start)]
    uncommented = text.replace(block, "\n".join(line.removeprefix("# ") for line in block.splitlines()))
    plan = tomllib.loads(uncommented)["plan"]
    assert plan["topic"][0]["treat"] == "required"
    assert plan["self_check"] == ""  # the scalar keys above stay in [plan]
    assert "theses" not in plan
