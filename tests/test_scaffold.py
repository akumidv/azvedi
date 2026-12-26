import tomllib

from azvedi import cli
from azvedi.checks import run
from azvedi.contract import schema, study

UNIT = "tea/questions/01_brewing/02_steep"


def test_new_unit_fails_until_filled(consumer, capsys):
    assert cli.main(["new", UNIT, "--title", "01.02 Настаивание", "--root", str(consumer)]) == 0
    article = (consumer / UNIT / "README.md").read_text(encoding="utf-8")
    assert article.startswith("# 01.02 Настаивание\n\n**Статус:** черновик\n\n**Результат:**")
    messages = " ".join(str(f) for f in run.run(consumer, study.load(consumer / "study.toml"), [UNIT]).findings)
    for part in ("outcome", "prerequisites", "explanation", "example", "self-check"):
        assert f"(marker.{part}) is empty" in messages
    assert "outcome: must not be empty" in messages


def test_new_never_overwrites(consumer, capsys):
    path = "tea/questions/01_brewing/01_time"
    before = (consumer / path / "README.md").read_bytes()
    assert cli.main(["new", path, "--title", "x", "--root", str(consumer)]) == 2
    assert (consumer / path / "README.md").read_bytes() == before
    assert not (consumer / path / "brief.md").exists()


def test_new_outside_the_layout_is_reported(consumer, capsys):
    assert cli.main(["new", "notes/x", "--title", "x", "--root", str(consumer)]) == 1
    assert "matches no `unit` pattern" in capsys.readouterr().out


def test_brief_template_is_valid_toml(consumer, capsys):
    cli.main(["new", UNIT, "--title", "x", "--root", str(consumer)])
    text = (consumer / UNIT / "brief.md").read_text(encoding="utf-8")
    assert tomllib.loads(text.split("```toml\n")[1].split("```")[0])["schema"] == 1


def test_brief_lists_the_allowed_values(consumer, capsys):
    cli.main(["new", UNIT, "--title", "x", "--root", str(consumer)])
    text = (consumer / UNIT / "brief.md").read_text(encoding="utf-8")
    claim = schema.load_schema("skeleton")["properties"]["claim"]["items"]["properties"]
    for name in ("kind", "planned_evidence", "section"):
        assert " | ".join(claim[name]["enum"]) in text


def test_brief_is_headed_by_the_unit_title(consumer, capsys):
    assert cli.main(["new", UNIT, "--title", "03.01 Новая подтема", "--root", str(consumer)]) == 0
    assert (consumer / UNIT / "brief.md").read_text(encoding="utf-8").startswith("# 03.01 Новая подтема: brief\n")
