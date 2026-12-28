import argparse
import datetime
import hashlib
import json
import sys

import pytest

from azvedi import cli
from azvedi.contract import schema
from azvedi.sources import access, commands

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
    line = cite(project, "web:done", "lib:hull", "lib:nothere", "web:else")
    assert run(project, "add", "web:done", str(book(project, "done"))) == 0
    run(project, "mark", "web:done", "--read", "p. 105-110")
    capsys.readouterr()
    assert run(project, "todo") == 0
    # lib:hull has a file here and is left out; lib:nothere has none, and no address is invented for it
    assert capsys.readouterr().out == (
        f"untried     lib:nothere    units/bowline:{line}\n"
        f"untried     web:else  https://else  units/bowline:{line}\n"
        "summary: untried 2\n"
    )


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
    project.edit("units/bowline/README.toml", 'planned_evidence = "E1"', 'planned_evidence = "E1"\nsources = ["web:a"]')
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert f"untried     web:a  https://a  units/bowline:{line}  claims: units/bowline#holds\n" in out


def test_todo_ignores_a_broken_plan(project, capsys):
    cite(project, "web:a")
    project.write("units/bowline/README.toml", "schema = 99\n[plan\n")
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


def test_todo_lists_recorded_keys_no_article_cites(project, capsys):
    """R43.5: with no UNIT, every recorded key that no article cites is listed as not cited, in the same state
    column as the others; with a UNIT, only that unit's cited keys are listed."""
    run(project, "mark", "web:x", "--state", "needs-human")
    assert run(project, "add", "web:z", str(book(project, "z"))) == 0
    line = cite(project, "web:a")
    capsys.readouterr()
    assert run(project, "todo") == 0
    out = capsys.readouterr().out
    assert "needs-human web:x  https://x  not cited\n" in out
    assert "received    web:z  https://z  not cited\n" in out
    assert f"untried     web:a  https://a  units/bowline:{line}\n" in out
    assert "summary: needs-human 1, untried 1, received 1\n" in out
    run(project, "mark", "web:z", "--read", "p. 1")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert "web:z" not in capsys.readouterr().out  # read: nothing waits for it
    capsys.readouterr()
    assert run(project, "todo", "units/bowline") == 0
    assert "not cited" not in capsys.readouterr().out


def test_todo_names_the_browser_window_when_a_source_waits(project, capsys):
    """R43.6: `sources todo` ends with the window's name when a source needs the learner and the contract names
    one; it ends with the summary when nothing waits or no window is named."""
    project.edit(
        "study.toml", 'language = { texts = "en" }\n', 'language = { texts = "en" }\n[sources]\nbrowser = "chrome"\n'
    )
    run(project, "mark", "web:x", "--state", "needs-human")
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out.endswith("browser: chrome\n")
    run(project, "mark", "web:x", "--state", "dead")  # a dead source needs no learner
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out.endswith("summary: dead 1\n")
    project.write("study.toml", 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n')
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert capsys.readouterr().out.endswith("summary: dead 1\n")


def test_open_prints_and_opens_the_copy(project, capsys):
    """R44.2: `sources open KEY` prints the copy's file:// address and asks the system to open it; --print only
    prints, and a copy that differs from its record is an error, never opened."""
    assert run(project, "add", "web:a", str(book(project, "paper", b"the copy"))) == 0
    capsys.readouterr()
    opened: list[str] = []

    def opener(url):
        opened.append(url)
        return True

    args = argparse.Namespace(root=project.root, key="web:a", print=False)
    assert commands._open(args, opener=opener) == 0
    (uri,) = opened
    assert uri == (project.root / "sources" / rows_of(project)[0]["path"]).resolve().as_uri()
    assert capsys.readouterr().out.strip() == uri
    capsys.readouterr()
    assert commands._open(argparse.Namespace(root=project.root, key="web:a", print=True), opener=opener) == 0
    assert capsys.readouterr().out.strip() == uri
    assert len(opened) == 1  # --print opened nothing
    with pytest.raises(ValueError, match="nothing to open it with"):
        commands._open(args, opener=lambda url: False)
    (project.root / "sources" / rows_of(project)[0]["path"]).write_bytes(b"tampered")
    with pytest.raises(schema.RecordError):
        commands._open(args, opener=opened.append)
    assert len(opened) == 1  # the differing copy was never opened


def test_open_without_a_copy_names_the_address(project, capsys):
    """R44.3: a key without a copy opens nothing; the refusal names the address when the key gives one, and the
    command exits non-zero. A `lib:` key has no address of its own."""
    opened: list[str] = []
    args = argparse.Namespace(root=project.root, key="web:x", print=False)
    with pytest.raises(ValueError, match="no local copy for web:x; its address: https://x"):
        commands._open(args, opener=opened.append)
    assert opened == []
    assert run(project, "open", "web:x") == 2
    assert "its address: https://x" in capsys.readouterr().err
    with pytest.raises(ValueError, match=r"no local copy for lib:book$"):
        commands._open(argparse.Namespace(root=project.root, key="lib:book", print=False), opener=opened.append)


def test_links_list_the_entries_of_a_unit(project, capsys):
    """R44.4: `sources links UNIT --json` gives each entry's number, key, title, address and the copy's path or
    null; a copy that differs from its record gives null and a reason."""
    (project.root / "units/bowline/README.md").write_text(
        "# Bowline\n\n## Sources\n\n"
        "1. [Knot guide](https://knots.example/guide) `web:knots`.\n"
        "2. Locked page `lib:locked`.\n"
        "3. **Not verified** — Broken copy `doi:10.1000/bow`.\n",
        encoding="utf-8",
    )
    assert run(project, "add", "web:knots", str(book(project, "knots", b"the copy"))) == 0
    assert run(project, "add", "doi:10.1000/bow", str(book(project, "bow", b"old"))) == 0
    (project.root / "sources" / rows_of(project)[1]["path"]).write_bytes(b"tampered")
    capsys.readouterr()
    assert run(project, "links", "units/bowline", "--json") == 0
    document = json.loads(capsys.readouterr().out)
    assert document["unit"] == "units/bowline"
    knots, locked, broken = document["sources"]
    assert knots == {
        "number": 1,
        "key": "web:knots",
        "title": "Knot guide",
        "address": "https://knots",  # the address follows from the key, as the method says
        "path": str((project.root / "sources" / rows_of(project)[0]["path"]).resolve()),
    }
    assert locked["number"] == 2 and locked["title"] == "Locked page"
    assert locked["address"] is None and locked["path"] is None  # `lib:` has no page and no copy here
    assert broken["number"] == 3 and broken["title"] == "Broken copy"
    assert broken["path"] is None and "differs" in broken["reason"]


GIT = "git:org/knots@0123abc"


def test_add_a_git_file_at_its_commit(project, capsys):
    file = book(project, "knot", b"def tie(): ...\n", suffix=".py")
    assert run(project, "add", GIT, str(file)) == 2
    assert "name its path in the repository by --partial" in capsys.readouterr().err
    assert not (project.root / MANIFEST).exists()
    cite(project, GIT)
    assert run(project, "add", GIT, str(file), "--partial", "src/knot.py") == 0
    assert "note " not in capsys.readouterr().out  # one file of a repository is no thin copy
    [row] = rows_of(project)
    assert (row["url"], row["partial"]) == ("https://github.com/org/knots", "src/knot.py")
    assert row["path"].startswith("git/") and row["path"].endswith(".py")
    assert (project.root / "sources" / row["path"]).read_bytes() == b"def tie(): ...\n"


def test_a_git_copy_is_served_like_any_other(project, capsys):
    cite(project, GIT)
    file = book(project, "knot", b"def tie(): ...\n", suffix=".py")
    assert run(project, "add", GIT, str(file), "--partial", "src/knot.py") == 0
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert f"received    {GIT}" in capsys.readouterr().out
    assert run(project, "open", GIT, "--print") == 0
    assert capsys.readouterr().out.strip().endswith(".py")
    assert run(project, "mark", GIT, "--read", "tie") == 0
    capsys.readouterr()
    assert run(project, "todo") == 0
    assert GIT not in capsys.readouterr().out
    project.write("units/bowline/README.md", f"# T\n\n## Sources\n\n1. Knots `{GIT}`\n")
    assert run(project, "links", "units/bowline", "--json") == 0
    [entry] = json.loads(capsys.readouterr().out)["sources"]
    assert entry["path"].endswith(".py")


def test_add_a_mirror_keeps_the_address_of_the_source(project):
    file = book(project, "paper")
    mirror = "https://mirror.example.org/paper.pdf"
    assert run(project, "add", "web:example.com/paper", str(file), "--mirror", mirror) == 0
    [row] = rows_of(project)
    assert (row["origin"], row["source"], row["url"]) == ("mirror", mirror, "https://example.com/paper")


@pytest.mark.parametrize(
    ("mirror", "reason"),
    [
        ("https://www.Example.com/other.pdf", "has the host of the source's own address"),
        ("mirror.example.org/paper.pdf", "is not an address with a host"),
        ("", "is not an address with a host"),
    ],
)
def test_add_refuses_a_mirror_that_is_none(project, capsys, mirror, reason):
    file = book(project, "paper")
    assert run(project, "add", "web:example.com/paper", str(file), "--mirror", mirror) == 2
    assert reason in capsys.readouterr().err
    assert not (project.root / MANIFEST).exists()


def page(words):
    return f"<html><head><title>t</title><style>{'s ' * 2000}</style></head><body><p>{'w ' * words}</p></body></html>"


@pytest.mark.parametrize(
    ("suffix", "text", "count"),
    [(".html", page(12), 12), (".xml", "<doc><abs>one two</abs></doc>", 2), (".md", "one two three", 3)],
)
def test_add_notes_a_thin_text_copy(project, capsys, suffix, text, count):
    file = book(project, "paper", text.encode(), suffix=suffix)
    assert run(project, "add", "web:a", str(file)) == 0
    assert (
        f"note      web:a: the copy holds {count} words of readable text, under 1500; "
        "it may be an announcement or an abstract, not the work"
    ) in capsys.readouterr().out
    assert len(rows_of(project)) == 1


@pytest.mark.parametrize(
    ("command", "reason"),
    [
        ([sys.executable, "-c", "pass"], "no text from the PDF of web:a"),
        (["/no/such/program"], "/no/such/program"),
        ([sys.executable, "-c", "print('words')"], None),
        ([], None),
    ],
)
def test_add_notes_a_pdf_that_gives_no_text(project, capsys, command, reason):
    project.write(
        "study.toml",
        "schema = 1\ngoal = { kind = 'learn' }\nlanguage = { texts = 'en' }\n"
        f"[sources]\npdf_text = {json.dumps(command)}\n",
    )
    assert run(project, "add", "web:a", str(book(project, "scan", b"%PDF a scan"))) == 0
    notes = [line for line in capsys.readouterr().out.splitlines() if line.startswith("note")]
    assert len(notes) == (reason is not None) and all(reason in note for note in notes)
    assert len(rows_of(project)) == 1  # the row is written either way


@pytest.mark.parametrize(
    ("suffix", "text", "options"),
    [
        (".html", page(commands.THIN_WORDS), []),
        (".txt", "short", ["--partial", "one paragraph"]),
        (".pdf", "%PDF short", []),
        (".py", "short", []),
    ],
)
def test_add_says_nothing_of_other_copies(project, capsys, suffix, text, options):
    file = book(project, "paper", text.encode(), suffix=suffix)
    assert run(project, "add", "web:a", str(file), *options) == 0
    assert "readable text" not in capsys.readouterr().out
