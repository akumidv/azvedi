"""The summary's second line counts what the check looked at (R13.17)."""

from azvedi import cli

PLAN = "units/bowline/README.toml"
ARTICLE = "units/bowline/README.md"


def test_summary_counts_what_was_checked(project, bookshelf, capsys):
    bookshelf.add("bowline-book", ["text"])
    project.edit(ARTICLE, "It holds.", "It holds. [the plan](README.toml) `lib:bowline-book`")
    block = '\n[[plan.execution]]\nid = "table"\ncommand = "print 1"\nexpect = [{ label = "total =", value = 1.0 }]\n'
    project.edit(PLAN, 'section = "explanation"\n', f'section = "explanation"\n{block}')
    assert cli.main(["check", "--root", str(project.root)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2] == "checked 1, errors 0, units without a plan 0"
    assert lines[-1] == "looked at: claims 1, links 1, lib: keys 1, executions run 0 of 1 (--run starts them)"
    assert cli.main(["check", "--run", "units/bowline", "--root", str(project.root)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == "looked at: claims 1, links 1, lib: keys 1, executions run 1 of 1"


def test_plan_is_read_from_the_data_file(project, capsys):
    """R41.12: check reads the plan from [plan] of the data file; a leftover brief.md is noted or refused."""
    assert cli.main(["check", "units/bowline", "--root", str(project.root)]) == 0
    assert "claims 1" in capsys.readouterr().out  # the plan's claim was looked at
    project.write("units/bowline/brief.md", "# the old file\n")
    assert cli.main(["check", "units/bowline", "--root", str(project.root)]) == 0
    out = capsys.readouterr().out
    note = "brief.md is no longer read: the plan stands in [plan] of units/bowline/README.toml"
    assert f"note  units/bowline/brief.md: {note}" in out
    (project.root / "units/bowline/README.toml").write_text("schema = 1\n", encoding="utf-8")
    assert cli.main(["check", "units/bowline", "--root", str(project.root)]) == 1
    out = capsys.readouterr().out
    refused = "brief.md is no longer read: move its plan into [plan] of units/bowline/README.toml"
    assert f"ERROR units/bowline/brief.md: {refused}" in out


def test_a_broken_data_file_is_a_check_error(project, capsys):
    """R41.12: a data file that is not valid TOML is an error of check, also when it holds no [review]."""
    project.write("units/bowline/README.toml", "schema = [unclosed\n")
    assert cli.main(["check", "--root", str(project.root)]) == 1
    out = capsys.readouterr().out
    assert "ERROR units/bowline/README.toml: " in out and "is not valid TOML" in out
