import datetime
import hashlib
import json

from azvedi import cli
from azvedi.sources import access

MANIFEST = "sources/manifest.json"


def run(project, *words):
    return cli.main(["sources", *words, "--root", str(project.root)])


def cite(project, *keys, path="units/bowline/README.md"):
    """Cite the keys on a new prose line of an article; return its number."""
    article = project.root / path
    article.parent.mkdir(parents=True, exist_ok=True)
    text = article.read_text(encoding="utf-8") if article.is_file() else "# T\n\n"
    number = len(text.split("\n"))
    article.write_text(text + "Sources: " + " ".join(f"`{key}`" for key in keys) + ".\n", encoding="utf-8")
    return number


def book(project, name, content=b"the copy", suffix=".pdf"):
    path = project.root / "inbox" / f"{name}{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def rows_of(project):
    return json.loads((project.root / MANIFEST).read_text(encoding="utf-8"))


def access_of(project):
    return access.load(access.path_of(project.root / MANIFEST))


def test_add_writes_the_row(project, capsys):
    file = book(project, "paper", b"the copy")
    assert run(project, "add", "web:example.com/paper", str(file)) == 0
    out = capsys.readouterr().out
    sha8 = hashlib.sha1(b"web:example.com/paper", usedforsecurity=False).hexdigest()[:8]
    [row] = rows_of(project)
    assert row == {
        "key": "web:example.com/paper",
        "origin": "original",
        "url": "https://example.com/paper",
        "source": None,
        "availability": "unknown",
        "path": f"web/example.com_paper-{sha8}.pdf",
        "bytes": len(b"the copy"),
        "sha256": hashlib.sha256(b"the copy").hexdigest(),
        "retrieved": datetime.datetime.now().astimezone().date().isoformat(),
        "via": "user",
    }
    assert (project.root / "sources" / row["path"]).read_bytes() == b"the copy"
    assert file.read_bytes() == b"the copy", "the source file is copied, never moved"
    assert "added" in out and row["path"] in out and "summary: 1 row(s)" in out


def test_add_via_and_partial(project, capsys):
    file = book(project, "frag", b"fragment")
    assert run(project, "add", "web:a", str(file), "--via", "excerpt") == 2
    assert "excerpt needs --partial" in capsys.readouterr().err
    assert run(project, "add", "web:a", str(file), "--via", "browser", "--partial", "the table on p. 3") == 0
    [row] = rows_of(project)
    assert row["via"] == "browser"
    assert row["partial"] == "the table on p. 3"
    assert run(project, "add", "web:b", str(book(project, "whole", b"whole")), "--via", "download") == 0
    assert [row["via"] for row in rows_of(project)] == ["browser", "download"]


def test_add_refusals(project, capsys):
    file = book(project, "paper", b"copy")
    empty = book(project, "empty", b"")
    html = book(project, "page", b"<!DOCTYPE html><html><head>check</head></html>")
    for bad in ("nonsense", "web:", "doi:", "lib:book", "wiki:Knots", "git:abc"):
        assert run(project, "add", bad, str(file)) == 2
    assert run(project, "add", "web:a", str(project.root / "nope.pdf")) == 2
    assert run(project, "add", "web:a", str(empty)) == 2
    assert run(project, "add", "web:a", str(html)) == 2
    err = capsys.readouterr().err
    assert "is not a file" in err and "is empty" in err and "likely a check page" in err
    assert run(project, "add", "web:a", str(file)) == 0
    assert run(project, "add", "web:a", str(file)) == 2
    assert "already has a row" in capsys.readouterr().err


def test_add_replace_keeps_the_old_file_and_clears_read(project, capsys):
    first = book(project, "paper", b"first")
    assert run(project, "add", "web:a", str(first)) == 0
    second = book(project, "paper2", b"second", suffix=".epub")
    assert run(project, "add", "web:a", str(second), "--replace") == 0
    out = capsys.readouterr().out
    [row] = rows_of(project)
    assert row["sha256"] == hashlib.sha256(b"second").hexdigest()
    assert row["path"].endswith(".epub")
    assert "old file kept" in out and row["path"].replace(".epub", ".pdf") in out
    assert (project.root / "sources" / row["path"].replace(".epub", ".pdf")).read_bytes() == b"first"
    run(project, "mark", "web:a", "--read", "p. 1")
    capsys.readouterr()
    assert run(project, "add", "web:a", str(second), "--replace") == 0
    assert access_of(project).get("web:a", access.Record()).read == ()


def test_add_clears_the_obstacle_and_keeps_note_and_read(project, capsys):
    run(project, "mark", "web:a", "--state", "needs-human", "--note", "a sign-in stands before it")
    file = book(project, "paper", b"copy")
    assert run(project, "add", "web:a", str(file)) == 0
    record = access_of(project)["web:a"]
    assert (record.state, record.note) == ("", "a sign-in stands before it")
    [row] = rows_of(project)
    assert row["availability"] == "bot-filtered"
    run(project, "mark", "web:a", "--read", "p. 1")
    assert run(project, "add", "web:a", str(file), "--replace") == 0
    record = access_of(project)["web:a"]
    assert (record.state, record.read, record.note) == ("", (), "a sign-in stands before it")


def test_todo_states_and_order(project, capsys):
    line = cite(
        project,
        "web:human",
        "doi:10.1/x",
        "arxiv:received",
        "ssrn:paywall",
        "web:dead",
        "arxiv:gone",
        "web:changed",
        "wiki:Knots",
    )
    run(project, "mark", "web:human", "--state", "needs-human")
    run(project, "mark", "ssrn:paywall", "--state", "paywalled", "--note", "paid only")
    run(project, "mark", "web:dead", "--state", "dead")
    for key in ("arxiv:received", "arxiv:gone", "web:changed"):
        assert run(project, "add", key, str(book(project, key.split(":")[1].replace(".", "_")))) == 0
    (project.root / "sources" / rows_of(project)[1]["path"]).unlink()
    (project.root / "sources" / rows_of(project)[2]["path"]).write_bytes(b"tampered")
    capsys.readouterr()
    assert run(project, "todo") == 0
    places = f"units/bowline:{line}"
    assert capsys.readouterr().out == (
        f"needs-human web:human  https://human  {places}\n"
        f"untried     doi:10.1/x  https://doi.org/10.1/x  {places}\n"
        f"received    arxiv:received  https://arxiv.org/abs/received  {places}\n"
        f"missing     arxiv:gone  https://arxiv.org/abs/gone  {places}\n"
        f"differs     web:changed  https://changed  {places}\n"
        f"paywalled   ssrn:paywall  https://ssrn.com/abstract=paywall  {places}  (paid only)\n"
        f"dead        web:dead  https://dead  {places}\n"
        "summary: needs-human 1, untried 1, received 1, missing 1, differs 1, paywalled 1, dead 1\n"
    )


def test_todo_leaves_out_read_and_present_library_books(project, bookshelf, capsys):
    bookshelf.add("hull", ["one"])
    line = cite(project, "web:done", "lib:hull", "web:else")
    assert run(project, "add", "web:done", str(book(project, "done"))) == 0
    run(project, "mark", "web:done", "--read", "p. 105-110")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out == f"untried     web:else  https://else  units/bowline:{line}\nsummary: untried 1\n"


def test_todo_lists_units_lines_and_notes(project, capsys):
    line = cite(project, "web:a")
    other = cite(project, "web:a", "web:b", path="units/other/README.md")
    run(project, "mark", "web:b", "--state", "paywalled", "--note", "paid\x07 only")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out == (
        f"untried     web:a  https://a  units/bowline:{line}, units/other:{other}\n"
        f"paywalled   web:b  https://b  units/other:{other}  (paid only)\n"
        "summary: untried 1, paywalled 1\n"
    )


def test_todo_without_units_covers_all_of_them(project, capsys):
    cite(project, "web:a")
    deep = cite(project, "web:b", path="units/deep/deeper/README.md")
    assert run(project, "todo", "units/deep") == 0
    out = capsys.readouterr().out
    assert "units/deep/deeper:" in out and "units/bowline:" not in out
    assert run(project, "todo", "nope") == 2
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert "units/bowline:" in out and f"units/deep/deeper:{deep}" in out
    assert "summary: untried 2" in out


def test_todo_names_the_claims_waiting_for_a_key(project, capsys):
    line = cite(project, "web:a")
    project.edit("units/bowline/brief.md", 'planned_evidence = "E1"', 'planned_evidence = "E1"\nsources = ["web:a"]')
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert f"untried     web:a  https://a  units/bowline:{line}  claims: units/bowline#holds\n" in out


def test_todo_ignores_a_broken_brief(project, capsys):
    cite(project, "web:a")
    project.write("units/bowline/brief.md", "```toml\nschema = 99\n```\n")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert "claims:" not in capsys.readouterr().out


def test_mark_read_needs_a_copy(project, capsys):
    assert run(project, "mark", "web:a", "--read", "p. 1") == 2
    assert "no registered copy" in capsys.readouterr().err
    assert run(project, "add", "web:a", str(book(project, "paper"))) == 0
    assert run(project, "mark", "web:a", "--read", "p. 1") == 0
    assert run(project, "mark", "web:a", "--read", "p. 1") == 2
    assert "already marked read" in capsys.readouterr().err
    assert access_of(project)["web:a"].read == ("p. 1",)


def test_access_file_is_sorted_and_unescaped(project, capsys):
    run(project, "mark", "web:пример.рф", "--state", "dead", "--note", "gone")
    run(project, "mark", "web:a", "--state", "paywalled")
    text = (project.root / "sources" / "access.json").read_text(encoding="utf-8")
    assert text.index('"web:a"') < text.index('"web:пример.рф"')
    assert "пример" in text
    assert access_of(project)["web:пример.рф"].state == "dead"


def test_broken_access_file_is_refused(project, capsys):
    path = project.root / "sources" / "access.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"schema": 1, "sources": {"web:a": {"state": "bogus"}}}', encoding="utf-8")
    assert run(project, "todo") == 2
    assert "access.json" in capsys.readouterr().err


def test_unknown_manifest_fields_survive_add(project, capsys):
    manifest = project.root / MANIFEST
    manifest.parent.mkdir(parents=True)
    rows = [
        {
            "key": "web:old",
            "origin": "original",
            "url": "https://old",
            "source": None,
            "availability": "open",
            "path": "web/old.pdf",
            "bytes": 3,
            "sha256": "0" * 64,
            "retrieved": "2026-12-03",
            "via": "fetch",
            "identity": "the same paper",
        },
        {"key": "doi:x", "custom": True},
    ]
    manifest.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert run(project, "add", "web:new", str(book(project, "n"))) == 0
    back = rows_of(project)
    assert back[0]["identity"] == "the same paper" and back[0]["availability"] == "open"
    assert back[1] == {"key": "doi:x", "custom": True}
    assert [row["key"] for row in back] == ["web:old", "doi:x", "web:new"]


def test_long_key_names_a_short_file(project, capsys):
    key = "web:" + "x" * 400 + ".example.com"
    assert run(project, "add", key, str(book(project, "p"))) == 0
    [row] = rows_of(project)
    name = row["path"].rsplit("/", 1)[1]
    assert len(name) < 200
    assert name.endswith("-" + hashlib.sha1(key.encode(), usedforsecurity=False).hexdigest()[:8] + ".pdf")


def test_todo_prints_the_key_and_at_most_three_places(project, capsys):
    first = cite(project, "web:a")
    for _ in range(3):
        cite(project, "web:a")
    capsys.readouterr()
    assert run(project, "todo") == 0
    shown = ", ".join(f"units/bowline:{number}" for number in range(first, first + 3)) + " +1 more"
    assert capsys.readouterr().out == f"untried     web:a  https://a  {shown}\nsummary: untried 1\n"


def test_add_never_overwrites_a_file_with_other_bytes(project, capsys):
    first = book(project, "paper", b"first bytes")
    assert run(project, "add", "web:a", str(first)) == 0
    [row] = rows_of(project)
    kept = row["path"]
    second = book(project, "other", b"second bytes")
    assert run(project, "add", "web:a", str(second), "--replace") == 0
    [row] = rows_of(project)
    assert row["path"] != kept and row["path"].endswith(".pdf")
    assert hashlib.sha256(b"second bytes").hexdigest()[:8] in row["path"]
    assert (project.root / "sources" / kept).read_bytes() == b"first bytes"
    assert (project.root / "sources" / row["path"]).read_bytes() == b"second bytes"
    (project.root / MANIFEST).write_text("[]\n", encoding="utf-8")
    third = book(project, "third", b"third bytes")
    assert run(project, "add", "web:a", str(third)) == 0
    [row] = rows_of(project)
    assert row["path"] != kept
    assert (project.root / "sources" / kept).read_bytes() == b"first bytes"
    assert (project.root / "sources" / row["path"]).read_bytes() == b"third bytes"


def test_case_insensitive_keys(project, capsys):
    cite(project, "web:Foo", "web:foo")
    run(project, "mark", "web:Foo", "--state", "needs-human")
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert len([line for line in out.splitlines() if line and not line.startswith("summary")]) == 1
    assert out.startswith("needs-human web:Foo  https://Foo  ")
    run(project, "mark", "web:foo", "--state", "paywalled")
    records = access_of(project)
    assert list(records) == ["web:Foo"] and records["web:Foo"].state == "paywalled"
    file = book(project, "paper", b"copy")
    assert run(project, "add", "web:Foo", str(file)) == 0
    assert run(project, "add", "web:foo", str(file)) == 2
    assert "already has a row" in capsys.readouterr().err


def test_mark_read_requires_a_received_copy(project, capsys):
    assert run(project, "add", "web:a", str(book(project, "paper", b"copy"))) == 0
    path = project.root / "sources" / rows_of(project)[0]["path"]
    path.write_bytes(b"tampered")
    assert run(project, "mark", "web:a", "--read", "p. 1") == 2
    assert "differs" in capsys.readouterr().err
    path.unlink()
    assert run(project, "mark", "web:a", "--read", "p. 1") == 2
    assert "missing" in capsys.readouterr().err
    path.write_bytes(b"copy")
    assert run(project, "mark", "web:a", "--read", "p. 1") == 0


def test_todo_shows_a_read_key_whose_copy_broke(project, capsys):
    line = cite(project, "web:a")
    assert run(project, "add", "web:a", str(book(project, "paper"))) == 0
    run(project, "mark", "web:a", "--read", "p. 1")
    (project.root / "sources" / rows_of(project)[0]["path"]).unlink()
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert out == f"missing     web:a  https://a  units/bowline:{line}\nsummary: missing 1\n"


def test_todo_git_address_without_the_commit(project, capsys):
    cite(project, "git:akumidv/azvedi@abc123def")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out.startswith(
        "untried     git:akumidv/azvedi@abc123def  https://github.com/akumidv/azvedi  "
    )


def test_plain_drops_format_characters(project, capsys):
    run(project, "mark", "web:a", "--state", "paywalled", "--note", "paid\u202eonly\u2028line")
    capsys.readouterr()
    cite(project, "web:a")
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert "paidonly" in out and "\u202e" not in out and "\u2028" not in out
