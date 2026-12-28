"""The managed block of `AGENTS.md`, the entry file, the record and `verify`, driven through the commands."""

import hashlib
import tomllib

import pytest

from azvedi import cli
from azvedi.attach import agents
from azvedi.contract import schema, study

BEGIN, END = study.BLOCK_MARKS
CONTRACT = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
RULES = """
[attach]
run = "uv run --no-sync azvedi"

[attach.rules]
author = ["_rules/authoring.md", "_rules/charts.md"]
"""


def run(project, capsys, *words):
    code = cli.main([*words, "--root", str(project.root)])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def read(project, name="AGENTS.md"):
    return (project.root / name).read_bytes()


def tree(root):
    """Every file and link of a project with what it holds."""
    return {
        path.relative_to(root).as_posix(): str(path.readlink()) if path.is_symlink() else path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_symlink() or path.is_file()
    }


@pytest.fixture
def attached(project, capsys):
    assert run(project, capsys, "init")[0] == 0
    return project


def test_block_names_the_files_of_the_project(project, capsys):
    project.write("study.toml", CONTRACT + RULES)
    project.write("_rules/authoring.md", "how\n")
    assert run(project, capsys, "init")[0] == 0
    text = read(project).decode()
    row = (
        "| planning or writing a unit, its code or charts | `content.md`, `author.md`, "
        "[authoring.md](_rules/authoring.md), [charts.md](_rules/charts.md) |"
    )
    assert row in text.split("\n")
    assert "`uv run --no-sync azvedi path method` prints" in text
    assert "`uv run --no-sync azvedi review` gives the reviewer its files |" in text
    assert "any work on the material" not in text  # `every` is empty
    assert "| `delegate.md`, `revise.md`, `section.md`, `questions.md` |" in text  # no file of the project
    code, printed = run(project, capsys, "verify")
    assert (code, printed) == (1, "missing _rules/charts.md: [attach.rules].author names it\n")


def test_a_path_with_a_space_or_a_parenthesis_stays_one_link(project):
    project.write("study.toml", f'{CONTRACT}\n[attach.rules]\nevery = ["my rules/how (new).md"]\n')
    assert "[how (new).md](<my rules/how (new).md>)" in agents.render(study.load(project.root / "study.toml"))


def test_block_text(project):
    project.write("study.toml", f'{CONTRACT}\n[attach.rules]\nevery = ["_rules/README.md"]\n')
    assert (
        agents.render(study.load(project.root / "study.toml"))
        == """<!-- azvedi:begin -->
<!-- Written by `azvedi sync`; do not edit between the marks. The project's files come from [attach.rules] in study.toml. -->
## Study material: what to open

The pages of the method are in the folder that `azvedi path method` prints. Before the work open the files of your row. A brief names them.

| Work | Open |
|---|---|
| any work on the material | [README.md](_rules/README.md) |
| planning or writing a unit, its code or charts | `content.md`, `author.md` |
| finding, opening or checking a source | `author.md` step 3, `library.md`, the skill `azvedi-sources` |
| the session that talks to the learner: briefs, acceptance, findings | `delegate.md`, `revise.md`, `section.md`, `questions.md` |
| reviewing a unit | nothing more: `azvedi review` gives the reviewer its files |
| exact edits, commands and checks | only what the brief names |
<!-- azvedi:end -->"""  # noqa: E501 -- the block's lines as they are written
    )


@pytest.mark.parametrize(
    "value", ["/etc/rules.md", "../rules.md", "a\\nb.md", "a|b.md", "a`b.md", "<!-- azvedi:end -->"]
)
def test_rule_path_refused(value):
    raw = tomllib.loads(f'{CONTRACT}\n[attach.rules]\nsession = ["{value}"]\n')
    with pytest.raises(schema.RecordError, match=r"study\.toml: attach\.rules\.session"):
        study.parse(raw)


def test_run_that_breaks_the_table_is_refused():
    with pytest.raises(schema.RecordError, match=r"study\.toml: attach\.run"):
        study.parse(tomllib.loads(f'{CONTRACT}\n[attach]\nrun = "a | b"\n'))


def test_hand_text_preserved(project, capsys):
    before, after = "# Mine\n\nkeep  \n", "\n## More of mine\nno newline at the end"
    project.write("AGENTS.md", f"{before}{BEGIN}\nold\n{END}{after}")
    code, printed = run(project, capsys, "sync")
    assert code == 0, printed
    assert "written AGENTS.md" in printed
    block = agents.render(study.load(project.root / "study.toml"))
    assert read(project) == f"{before}{block}{after}".encode()


def test_crlf_and_missing_final_newline_are_kept(project, capsys):
    project.write("AGENTS.md", "")
    (project.root / "AGENTS.md").write_bytes(f"\ufeffmine\r\n{BEGIN}\r\nold\r\n{END}".encode())
    assert run(project, capsys, "sync")[0] == 0
    block = agents.render(study.load(project.root / "study.toml")).replace("\n", "\r\n")
    assert read(project) == f"\ufeffmine\r\n{block}".encode()
    assert run(project, capsys, "sync", "--check")[0] == 0


@pytest.mark.parametrize(
    ("text", "gap"),
    [("# Mine\n", "\n"), ("# Mine", "\n\n"), ("# Mine\r\n", "\r\n"), ("# Mine\r\nlast", "\r\n\r\n"), ("", "")],
)
def test_block_appended_keeps_every_byte(project, capsys, text, gap):
    (project.root / "AGENTS.md").write_bytes(text.encode())
    assert run(project, capsys, "init")[0] == 0
    eol = "\r\n" if "\r\n" in text else "\n"
    block = agents.render(study.load(project.root / "study.toml")).replace("\n", eol)
    assert read(project) == f"{text}{gap}{block}{eol}".encode()


def test_first_attach(project, capsys):
    code, printed = run(project, capsys, "sync")
    assert code == 0, printed
    assert "note  AGENTS.md has no azvedi block: run azvedi init\n" in printed
    assert not (project.root / "AGENTS.md").exists()
    assert not (project.root / "CLAUDE.md").exists()

    code, printed = run(project, capsys, "init")
    assert code == 0, printed
    assert "written AGENTS.md\n" in printed and "written CLAUDE.md\n" in printed
    block = agents.render(study.load(project.root / "study.toml"))
    assert read(project) == f"# Instructions for AI agents\n\n{block}\n".encode()
    assert read(project, "CLAUDE.md") == b"@AGENTS.md\n"
    assert run(project, capsys, "verify") == (0, "summary: attached, no problems\n")


@pytest.mark.parametrize(
    ("entry", "leads"),
    [
        ("# mine\n", False),
        ("```\n@AGENTS.md\n```\n", False),
        ("see @AGENTS.md\n", False),
        ("# mine\n\n@AGENTS.md\n", True),
        ("@./AGENTS.md\r\n", True),
    ],
)
def test_existing_entry_left_alone_and_reported(project, capsys, entry, leads):
    (project.root / "CLAUDE.md").write_bytes(entry.encode())
    assert run(project, capsys, "init")[0] == 0
    assert read(project, "CLAUDE.md") == entry.encode()
    code, printed = run(project, capsys, "verify")
    if leads:
        assert (code, printed) == (0, "summary: attached, no problems\n")
    else:
        assert (code, printed) == (1, "CLAUDE.md does not import AGENTS.md: add the line @AGENTS.md\n")


def test_entry_that_is_a_link(project, capsys):
    (project.root / "CLAUDE.md").symlink_to("AGENTS.md")  # dangling until `init` writes AGENTS.md
    assert run(project, capsys, "init")[0] == 0
    assert (project.root / "CLAUDE.md").is_symlink()
    assert run(project, capsys, "verify") == (0, "summary: attached, no problems\n")
    (project.root / "CLAUDE.md").unlink()
    (project.root / "CLAUDE.md").symlink_to("nowhere.md")
    assert run(project, capsys, "init")[0] == 0
    assert not (project.root / "nowhere.md").exists()
    code, printed = run(project, capsys, "verify")
    assert code == 1 and printed.startswith("missing CLAUDE.md")


def test_agents_linked_to_the_entry_is_not_overwritten(project, capsys):
    (project.root / "AGENTS.md").symlink_to("CLAUDE.md")
    assert run(project, capsys, "init")[0] == 0
    assert BEGIN.encode() in read(project, "CLAUDE.md")
    assert run(project, capsys, "verify") == (0, "summary: attached, no problems\n")


def test_no_entry_without_claude(project, capsys):
    project.write("study.toml", f'{CONTRACT}\n[attach]\nproviders = ["agents"]\n')
    assert run(project, capsys, "init")[0] == 0
    assert not (project.root / "CLAUDE.md").exists()
    assert run(project, capsys, "verify") == (0, "summary: attached, no problems\n")


@pytest.mark.parametrize(
    ("text", "lines"),
    [
        (f"a\n{BEGIN}\n", ("at line 2", "at line (none)")),
        (f"{END}\n", ("at line (none)", "at line 1")),
        (f"{END}\n{BEGIN}\n", ("at line 2", "at line 1")),
        (f"{BEGIN}\n{END}\n{BEGIN}\n{END}\n", ("at line 1, 3", "at line 2, 4")),
    ],
)
@pytest.mark.parametrize("verb", ["init", "sync"])
def test_broken_marks_refused_before_any_write(project, capsys, verb, text, lines):
    project.write("AGENTS.md", text)
    before = tree(project.root)
    code, printed = run(project, capsys, verb)
    assert code == 2, printed
    assert f"`{BEGIN}` {lines[0]}" in printed and f"`{END}` {lines[1]}" in printed
    assert tree(project.root) == before
    for check in (("sync", "--check"), ("verify",)):
        code, printed = run(project, capsys, *check)
        assert code == 1 and "broken  AGENTS.md: " in printed
    assert tree(project.root) == before


def test_marks_that_do_not_count(project, capsys):
    text = f"```\n{BEGIN}\n```\ninline {END}\n\n    {END}\n"
    project.write("AGENTS.md", text)
    assert run(project, capsys, "init")[0] == 0
    assert read(project).startswith(f"{text}\n{BEGIN}\n".encode())
    assert run(project, capsys, "sync", "--check")[0] == 0


def test_open_fence_refuses_the_append(project, capsys):
    project.write("AGENTS.md", "```\nnever closed\n")
    before = tree(project.root)
    code, printed = run(project, capsys, "init")
    assert code == 2 and "code fence" in printed
    assert tree(project.root) == before
    assert run(project, capsys, "sync")[0] == 0  # writes nothing into AGENTS.md anyway


@pytest.mark.parametrize("verb", ["init", "sync"])
def test_unreadable_agents_refused(project, capsys, tmp_path_factory, verb):
    (project.root / "AGENTS.md").write_bytes(b"\xff\xfe")
    before = tree(project.root)
    code, printed = run(project, capsys, verb)
    assert code == 2 and "not UTF-8" in printed
    assert tree(project.root) == before

    outside = tmp_path_factory.mktemp("outside") / "AGENTS.md"
    outside.write_text("theirs\n", encoding="utf-8")
    (project.root / "AGENTS.md").unlink()
    (project.root / "AGENTS.md").symlink_to(outside)
    code, printed = run(project, capsys, verb)
    assert code == 2 and "leaves the project" in printed
    assert outside.read_text(encoding="utf-8") == "theirs\n"
    assert not (project.root / ".claude").exists()


def test_foreign_stub_stops_sync_before_the_settings(project, capsys):
    project.write("study.toml", f'{CONTRACT}\n[delegation]\nmode = "remind"\n')
    project.write(".claude/skills/azvedi-library/SKILL.md", "mine\n")
    before = tree(project.root)
    assert run(project, capsys, "sync")[0] == 2
    assert tree(project.root) == before


def test_drift_reported(attached, capsys):
    attached.edit("AGENTS.md", "| Work | Open |", "| Work | Read |")
    code, printed = run(attached, capsys, "sync", "--check")
    assert code == 1 and "changed AGENTS.md\n" in printed
    assert run(attached, capsys, "sync")[0] == 0
    attached.write("study.toml", CONTRACT + RULES)
    code, printed = run(attached, capsys, "sync", "--check")
    assert code == 1 and "changed AGENTS.md\n" in printed and "changed .azvedi.toml\n" in printed
    assert "differing 2\n" in printed
    assert run(attached, capsys, "sync")[0] == 0
    assert run(attached, capsys, "sync", "--check")[0] == 0


def test_check_verbs_write_nothing(attached, capsys):
    attached.edit("AGENTS.md", "| Work | Open |", "| Work | Read |")
    (attached.root / ".azvedi.toml").unlink()
    before = tree(attached.root)
    for verb in (("verify",), ("sync", "--check")):
        code, printed = run(attached, capsys, *verb)
        assert code == 1
        assert "changed AGENTS.md\n" in printed and "missing .azvedi.toml\n" in printed
    assert tree(attached.root) == before


def test_record(attached, capsys):
    text = read(attached, ".azvedi.toml")
    assert text.startswith(b"# Written by `azvedi`; do not edit")
    assert str(attached.root).encode() not in text
    record = schema.validated(tomllib.loads(text.decode()), "record", ".azvedi.toml")
    assert (record["schema"], record["version"], record["mount"]) == (1, "0.0.0", "path")
    paths = [row["path"] for row in record["file"]]
    assert paths == sorted(paths)
    assert "AGENTS.md" in paths and "CLAUDE.md" not in paths
    for row in record["file"]:
        content = (attached.root / row["path"]).read_text(encoding="utf-8")
        if row["path"] == "AGENTS.md":
            content = content[content.index(BEGIN) : content.index(END) + len(END)]
        assert row["sha256"] == hashlib.sha256(content.encode()).hexdigest()

    stamped = (attached.root / ".azvedi.toml").stat().st_mtime_ns
    assert run(attached, capsys, "sync")[0] == 0
    assert (attached.root / ".azvedi.toml").stat().st_mtime_ns == stamped


def test_record_ignores_the_line_endings_of_the_block(attached, capsys):
    record = read(attached, ".azvedi.toml")
    (attached.root / "AGENTS.md").write_bytes(read(attached).replace(b"\n", b"\r\n"))
    assert run(attached, capsys, "sync", "--check")[0] == 0
    assert read(attached, ".azvedi.toml") == record


@pytest.mark.parametrize("broken", [b"not = = toml", b"\xff\xfe", b"schema = 2\n"])
def test_broken_record_reported_and_rewritten(attached, capsys, broken):
    good = read(attached, ".azvedi.toml")
    (attached.root / ".azvedi.toml").write_bytes(broken)
    assert run(attached, capsys, "verify") == (1, "changed .azvedi.toml\n")
    code, printed = run(attached, capsys, "sync")
    assert code == 0 and "written .azvedi.toml\n" in printed
    assert read(attached, ".azvedi.toml") == good


def test_review_rule_that_is_not_there(attached, capsys):
    attached.write("study.toml", f'{CONTRACT}\n[review]\nrules = ["_rules/review.md", "_rules/{{theme}}.md"]\n')
    code, printed = run(attached, capsys, "verify")
    assert code == 1
    assert printed == "ERROR _rules/review.md: no rule file at _rules/review.md\n"
