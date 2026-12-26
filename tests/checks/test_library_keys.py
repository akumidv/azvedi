from azvedi import cli


def check(project, capsys):
    code = cli.main(["check", "--root", str(project.root)])
    return code, capsys.readouterr().out.splitlines()


def cite(project, keys):
    project.edit("units/bowline/README.md", "It holds.", f"It holds {keys}.")
    lines = (project.root / "units/bowline/README.md").read_text(encoding="utf-8").splitlines()
    return next(number for number, line in enumerate(lines, 1) if "It holds" in line)


NOTE = "note  units/bowline/brief.md: claims 'holds' planned at E1-E3 or E6 name no sources"


def test_unknown_key_reported(project, bookshelf, capsys):
    bookshelf.add("known", ["text"], old_keys=("old-name",))
    line = cite(project, "`lib:known` `lib:old-name` `lib:known@pdf` `lib:absent` `lib:known@epub`")
    code, output = check(project, capsys)
    assert code == 1
    assert output[:-2] == [
        f"ERROR units/bowline/README.md:{line}: the library catalogue has no key `lib:absent`",
        f"ERROR units/bowline/README.md:{line}: the library catalogue has no key `lib:known@epub`",
        NOTE,
    ]


def test_skipped_without_catalogue(project, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "nowhere"))
    cite(project, "`lib:one` `lib:two` `lib:one`")
    code, output = check(project, capsys)
    assert code == 0
    assert output[:-2] == [
        "note  library: 2 `lib:` key(s) skipped: no library on this machine",
        NOTE,
    ]


def test_proposed_key_noted(project, bookshelf, capsys):
    bookshelf.add("draft-book", ["text"], state="proposed")
    line = cite(project, "`lib:draft-book`")
    code, output = check(project, capsys)
    assert code == 0
    note = "`lib:draft-book` cites a work that is still proposed: its key may change"
    assert output[:-2] == [f"note  units/bowline/README.md:{line}: {note}", NOTE]
