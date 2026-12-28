"""`[check].max_words`: a note for a long article, never an error."""

import pytest

from azvedi.checks import run
from azvedi.contract import study


def notes(project, limit: str) -> list[str]:
    text = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
    project.write("study.toml", text + limit)
    report = run.run(project.root, study.load(project.root / "study.toml"))
    assert report.errors == 0, [str(finding) for finding in report.findings]
    return [str(finding) for finding in report.findings if "max_words" in finding.message]


def words(project) -> int:
    return len((project.root / "units/bowline/README.md").read_text(encoding="utf-8").split())


def test_an_article_over_the_limit_gets_one_note(project):
    count = words(project)
    (found,) = notes(project, f"[check]\nmax_words = {count - 1}\n")
    assert found == (
        f"note  units/bowline/README.md: {count} words, more than check.max_words = {count - 1}: "
        "look whether the section should be cut differently"
    )


@pytest.mark.parametrize("over", [0, 100])
def test_an_article_within_the_limit_gets_none(project, over):
    assert notes(project, f"[check]\nmax_words = {words(project) + over}\n") == []


def test_there_is_no_limit_by_default_and_only_units_are_measured(project):
    assert notes(project, "") == []
    project.write("units/README.md", "# Section\n\n**Status:** draft\n\n" + "word " * 50)
    groups = (
        '[check]\nmax_words = 10\n[[units]]\nkind = "section"\narticles = ["units/README.md"]\n'
        '[[units]]\nkind = "unit"\narticles = ["units/*/README.md"]\n'
    )
    assert [note for note in notes(project, groups) if "units/README.md" in note] == []
