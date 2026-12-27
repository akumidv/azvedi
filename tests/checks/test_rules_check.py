"""The project's rule files `[review].rules` lists: checked once per check, not once per unit (R45.2)."""

import pytest

from azvedi import cli


def with_rules(project, *rules: str) -> None:
    """Declare the rule files in the contract."""
    listed = ", ".join(f'"{rule}"' for rule in rules)
    text = (project.root / "study.toml").read_text(encoding="utf-8")
    project.write("study.toml", f"{text}\n[review]\nrules = [{listed}]\n")


def test_a_missing_rule_file_fails_check(project, capsys):
    """R45.2: a listed path without {theme} that does not exist fails the check, naming it."""
    with_rules(project, "_rules/review.md")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    assert "ERROR _rules/review.md: no rule file at _rules/review.md" in capsys.readouterr().out
    project.write("_rules/review.md", "Keep every term plain.\n")
    assert cli.main(["check", "--root", str(project.root)]) == 0


def test_a_theme_rule_without_a_file_is_no_error(project, capsys):
    """R45.2: a {theme} path without a file for some theme is no error; a file that stands passes."""
    with_rules(project, "_rules/{theme}.md")
    assert cli.main(["check", "--root", str(project.root)]) == 0
    assert "rule" not in capsys.readouterr().out
    project.write("_rules/units.md", "One rule for the units theme.\n")
    assert cli.main(["check", "--root", str(project.root)]) == 0


def test_an_unknown_placeholder_is_an_error(project, capsys):
    """{theme} is the only placeholder a rule path may hold."""
    with_rules(project, "_rules/{name}.md")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    out = capsys.readouterr().out
    assert "unknown placeholder {name}" in out and "only {theme} is allowed" in out


@pytest.mark.parametrize(
    "rule",
    ["../outside.md", "_rules/../../outside.md", "/etc/hosts"],
)
def test_a_path_that_leaves_the_project_is_refused(project, capsys, rule):
    with_rules(project, rule)
    assert cli.main(["check", "--root", str(project.root)]) == 1
    assert "leaves the project" in capsys.readouterr().out


def test_a_symlink_out_of_the_project_is_refused(project, tmp_path, capsys):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.md"
    outside.write_text("outside\n", encoding="utf-8")
    (project.root / "_rules").mkdir()
    (project.root / "_rules/link.md").symlink_to(outside)
    with_rules(project, "_rules/link.md")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    assert "leaves the project" in capsys.readouterr().out
    outside.unlink()


def test_a_rule_file_in_a_unit_folder_is_refused(project, capsys):
    """A rule that lies in a unit folder could reveal the answer of the unit it stands in."""
    project.write("units/bowline/extra.md", "a rule inside the unit\n")
    with_rules(project, "units/bowline/extra.md")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    assert "lies in a unit folder" in capsys.readouterr().out


def test_a_rule_file_that_is_no_text_is_refused(project, capsys):
    (project.root / "_rules").mkdir()
    (project.root / "_rules/binary.md").write_bytes(b"\xff\xfe\x00")
    with_rules(project, "_rules/binary.md")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    assert "is no UTF-8 text" in capsys.readouterr().out
