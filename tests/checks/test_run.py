"""The summary's second line counts what the check looked at (R13.17)."""

from azvedi import cli

BRIEF = "units/bowline/brief.md"
ARTICLE = "units/bowline/README.md"


def test_summary_counts_what_was_checked(project, bookshelf, capsys):
    bookshelf.add("bowline-book", ["text"])
    project.edit(ARTICLE, "It holds.", "It holds. [the brief](brief.md) `lib:bowline-book`")
    block = '\n[[execution]]\nid = "table"\ncommand = "print 1"\nexpect = [{ label = "total =", value = 1.0 }]\n'
    project.edit(BRIEF, 'section = "explanation"\n', f'section = "explanation"\n{block}')
    assert cli.main(["check", "--root", str(project.root)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[-2] == "checked 1, errors 0, units without brief.md 0"
    assert lines[-1] == "looked at: claims 1, links 1, lib: keys 1, executions run 0 of 1 (--run starts them)"
    assert cli.main(["check", "--run", "units/bowline", "--root", str(project.root)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1] == "looked at: claims 1, links 1, lib: keys 1, executions run 1 of 1"
