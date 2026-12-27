"""The delegation hook's decisions, driven through `azvedi hook delegation` in a scratch project."""

import io
import json
import stat
import sys
import tempfile
from pathlib import Path

import pytest

from azvedi import cli
from azvedi.attach import delegation, hooks
from azvedi.contract import study, units

CONTRACT = """schema = 1
goal = { kind = "learn" }
language = { texts = "en" }

[delegation]
mode = "enforce"
worker = "cheap-reader"
author = "mid-writer"
"""

ARTICLE = "# Bowline\none\ntwo\nthree\nfive\nsix\n"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "units" / "bowline").mkdir(parents=True)
    (tmp_path / "units" / "bowline" / "README.md").write_text(ARTICLE, encoding="utf-8")
    (tmp_path / "study.toml").write_text(CONTRACT, encoding="utf-8")
    return tmp_path


@pytest.fixture(autouse=True)
def tempdir(tmp_path, monkeypatch):
    folder = tmp_path / "tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(folder))


def call(root, monkeypatch, capsys, session="s", event="PreToolUse", **payload):
    """Run one `azvedi hook delegation` call; the hook must stay silent on stderr."""
    body = {"hook_event_name": event, "session_id": session, "cwd": str(root), **payload}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(body)))
    assert cli.main(["hook", "delegation"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    return json.loads(captured.out)["hookSpecificOutput"] if captured.out.strip() else {}


def outcome(answer):
    return answer.get("permissionDecision") or ("context" if answer else "pass")


def test_unit_edit(root, monkeypatch, capsys):
    article = str(root / "units/bowline/README.md")
    old = ARTICLE.rstrip("\n")
    edit = {"file_path": article, "old_string": old, "new_string": "\n".join(f"line {n}" for n in range(11))}
    answer = call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit)
    assert outcome(answer) == "deny"
    assert "up to 10 lines" in answer["permissionDecisionReason"]
    assert "author level" in answer["permissionDecisionReason"]
    assert "mid-writer" in answer["permissionDecisionReason"]
    ten = {"file_path": article, "old_string": old, "new_string": "\n".join(f"line {n}" for n in range(10))}
    answer = call(root, monkeypatch, capsys, session="small", tool_name="Edit", tool_input=ten)
    assert answer == {}
    assert hooks._load("small").lines == 10


def test_unit_edit_remind(root, monkeypatch, capsys):
    article = str(root / "units/bowline/README.md")
    edit = {
        "file_path": article,
        "old_string": ARTICLE.rstrip("\n"),
        "new_string": "\n".join(f"line {n}" for n in range(11)),
    }
    strict = call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit)
    assert outcome(strict) == "deny"
    (root / "study.toml").write_text(CONTRACT.replace('"enforce"', '"remind"'), encoding="utf-8")
    soft = call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit)
    assert outcome(soft) == "context"
    assert soft["additionalContext"] == strict["permissionDecisionReason"]


def test_small_edits_add_up(root, monkeypatch, capsys):
    edit = {"file_path": str(root / "units/bowline/README.md"), "old_string": "five\nsix", "new_string": "cinco\nseis"}
    for _ in range(15):  # two lines each, thirty in sum
        assert call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit) == {}
    assert hooks._load("s").lines == 30
    assert outcome(call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit)) == "deny"
    assert hooks._load("s").lines == 30  # the denied edit is not added
    call(root, monkeypatch, capsys, tool_name="Agent", tool_input={"model": "cheap-reader", "description": "read"})
    assert hooks._load("s") == delegation.Counters()
    assert call(root, monkeypatch, capsys, tool_name="Edit", tool_input=edit) == {}  # after the delegation it passes


def test_shell_write(root, monkeypatch, capsys):
    for command in (
        "echo x > units/bowline/README.md",
        "echo x >> units/bowline/notes.txt",
        "cat notes.txt | tee units/bowline/README.md",
        "sed -i s/one/uno/ units/bowline/README.md",
        "perl -i -pe s/one/uno/ units/bowline/README.md",
        "cp notes.txt units/bowline/README.md",
        "mv notes.txt units/bowline/README.md",
        "python3 -c \"Path('units/bowline/README.md').write_text('x')\"",
        "cat > units/bowline/README.md <<'EOF'\ndone\nEOF",
    ):
        answer = call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": command})
        assert outcome(answer) == "deny", command
    for command in (
        "cat units/bowline/README.md",
        "sed -n 1,3p units/bowline/README.md",
        "python3 units/bowline/code.py > /tmp/out",
        "grep one units/bowline/README.md 2>/dev/null",
        "sed -i s/one/uno/ notes.txt",
        "cp units/bowline/README.md /tmp/out",
        "echo a > /dev/null",
        'echo "unclosed',
    ):
        assert call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": command}) == {}, command


def test_shell_split_and_cd(root, monkeypatch, capsys):
    for command in (
        "sed -n 1,5p units/bowline/README.md | grep -i x",
        "echo a | tee log.txt; cat units/bowline/README.md",
        "echo 'a > units/bowline/README.md'",
    ):
        assert call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": command}) == {}, command
    assert (
        outcome(
            call(
                root,
                monkeypatch,
                capsys,
                tool_name="Bash",
                tool_input={"command": "cd units/bowline && python3 - <<'EOF'\nPath('README.md').write_text('x')\nEOF"},
            )
        )
        == "deny"
    )
    assert (
        outcome(
            call(
                root,
                monkeypatch,
                capsys,
                tool_name="Bash",
                tool_input={"command": "cd units/bowline && sed -i s/one/uno/ README.md"},
            )
        )
        == "deny"
    )


def test_heredoc_apostrophe(root, monkeypatch, capsys):
    assert (
        outcome(
            call(
                root,
                monkeypatch,
                capsys,
                tool_name="Bash",
                tool_input={"command": "cat > units/bowline/README.md <<'EOF'\ndon't do\nEOF"},
            )
        )
        == "deny"
    )
    assert (
        outcome(
            call(
                root,
                monkeypatch,
                capsys,
                tool_name="Bash",
                tool_input={
                    "command": "python3 - <<'EOF'\n# don't\nopen('units/bowline/README.md', 'w').write('x')\nEOF"
                },
            )
        )
        == "deny"
    )
    assert (
        call(
            root,
            monkeypatch,
            capsys,
            tool_name="Bash",
            tool_input={"command": "cat > notes.txt <<'EOF'\ndon't do\nEOF"},
        )
        == {}
    )


def test_notebook_edit(root, monkeypatch, capsys):
    notebook = str(root / "units/bowline/nb.ipynb")
    assert (
        outcome(
            call(
                root,
                monkeypatch,
                capsys,
                tool_name="NotebookEdit",
                tool_input={"notebook_path": notebook, "new_source": "\n".join(f"cell {n}" for n in range(11))},
            )
        )
        == "deny"
    )
    assert hooks._load("s").lines == 0
    answer = call(
        root,
        monkeypatch,
        capsys,
        session="nb",
        tool_name="NotebookEdit",
        tool_input={"notebook_path": notebook, "new_source": "a\n"},
    )
    assert answer == {}
    assert hooks._load("nb").lines == 1


def test_allowed_files(root, monkeypatch, capsys):
    for path, content in (
        (str(root / "units/bowline/README.toml"), "# the plan\n" * 40),
        (str(root / "notes.md"), "a line\n" * 40),
    ):
        answer = call(root, monkeypatch, capsys, tool_name="Write", tool_input={"file_path": path, "content": content})
        assert answer == {}
    code = {"file_path": str(root / "units/bowline/code.py"), "content": "\n".join(f"line {n}" for n in range(11))}
    deny = call(root, monkeypatch, capsys, tool_name="Write", tool_input=code)
    assert outcome(deny) == "deny"


def wide(root):
    (root / "study.toml").write_text(
        CONTRACT.replace('mode = "enforce"', 'mode = "enforce"\nremind_kb = 10000\nask_kb = 20000'), encoding="utf-8"
    )


def test_reading_estimates(root, monkeypatch, capsys):
    wide(root)
    (root / "big.txt").write_text(("x" * 79 + "\n") * 3000)

    def kb(command, session):
        call(root, monkeypatch, capsys, session=session, tool_name="Bash", tool_input={"command": command})
        return hooks._load(session).read_kb

    assert kb("head -5 big.txt", "a") == 1
    assert kb("tail -5 big.txt", "b") == 1
    assert kb("sed -n 1,5p big.txt", "c") == 1
    assert kb("cat big.txt | head -5", "d") == 1  # what the last head lets through
    assert kb("cat big.txt | wc -l", "e") == 1  # a filter counts one grep
    assert kb("cat big.txt > out.txt", "f") == 0  # output to a file returns nothing
    assert kb("cat big.txt | grep x > out.txt", "g") == 0
    assert kb("cat big.txt", "h") == 100  # the whole file, capped at 100 KB
    call(
        root,
        monkeypatch,
        capsys,
        session="r",
        tool_name="Read",
        tool_input={"file_path": str(root / "big.txt"), "limit": 10},
    )
    assert hooks._load("r").read_kb == 1


def test_pdf_pages(root, monkeypatch, capsys):
    wide(root)
    (root / "book.pdf").write_bytes(b"%PDF-1.4 fake")

    def kb(tool_input, session):
        call(root, monkeypatch, capsys, session=session, tool_name="Read", tool_input=tool_input)
        return hooks._load(session).read_kb

    path = str(root / "book.pdf")
    assert kb({"file_path": path, "pages": "1-5"}, "a") == 40  # 5 pages at 8 KB, the file itself never read
    assert kb({"file_path": path, "pages": "3"}, "b") == 8
    assert kb({"file_path": path, "pages": "1,3"}, "c") == 16
    assert kb({"file_path": path}, "d") == 80  # 10 pages when it names none


def test_reading_bounds(root, monkeypatch, capsys):
    (root / "study.toml").write_text(
        CONTRACT.replace('mode = "enforce"', 'mode = "enforce"\nremind_kb = 2\nask_kb = 4'), encoding="utf-8"
    )
    (root / "units/bowline/big.txt").write_text("x" * 1024)
    read = {"file_path": str(root / "units/bowline/big.txt")}
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input=read) == {}  # 1 KB
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input=read) == {}  # 2 KB
    answer = call(root, monkeypatch, capsys, tool_name="Read", tool_input=read)  # past the first bound
    assert outcome(answer) == "context"
    assert "cheap-reader" in answer["additionalContext"]
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input=read) == {}  # 4 KB
    assert outcome(call(root, monkeypatch, capsys, tool_name="Read", tool_input=read)) == "ask"  # past the second
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input=read) == {}  # no ask per read
    for _ in range(2):
        call(root, monkeypatch, capsys, tool_name="Read", tool_input=read)
    answer = call(root, monkeypatch, capsys, tool_name="Read", tool_input=read)  # one ask per further ask_kb
    assert outcome(answer) == "ask"
    call(root, monkeypatch, capsys, tool_name="Agent", tool_input={"model": "cheap-reader"})
    assert hooks._load("s") == delegation.Counters()
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input=read) == {}  # the delegation started again


def test_subagent_is_exempt(root, monkeypatch, capsys):
    edit = {
        "file_path": str(root / "units/bowline/README.md"),
        "old_string": "one\ntwo\nthree\nfive",
        "new_string": "uno\ndos\ntres\ncuatro",
    }
    assert call(root, monkeypatch, capsys, session="sub", agent_id="agent-7", tool_name="Edit", tool_input=edit) == {}
    assert not (hooks._counter_folder() / "sub.json").exists()
    assert (
        call(
            root,
            monkeypatch,
            capsys,
            session="main",
            tool_name="Edit",
            tool_input={"file_path": edit["file_path"], "old_string": "one", "new_string": "uno"},
        )
        == {}
    )
    assert hooks._load("main").lines == 1  # the main session is counted


def test_session_start(root, monkeypatch, capsys):
    for _ in range(2):  # any start, also after compaction: the same call again
        answer = call(root, monkeypatch, capsys, event="SessionStart")
        assert answer["hookEventName"] == "SessionStart"
        text = answer["additionalContext"]
        assert len(text) <= 1200
        assert "delegate.md" in text and "worker level" in text


def test_counters_saved(root, monkeypatch, capsys):
    call(
        root,
        monkeypatch,
        capsys,
        session="kept",
        tool_name="Edit",
        tool_input={"file_path": str(root / "units/bowline/README.md"), "old_string": "one", "new_string": "uno"},
    )
    folder = hooks._counter_folder()
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE(folder.parent.stat().st_mode) == 0o700
    assert json.loads((folder / "kept.json").read_text(encoding="utf-8"))["lines"] == 1


def test_unit_of(root):
    record = study.load(root / "study.toml")
    inside = root / "units/bowline/README.md"
    assert units.unit_of(root, record, inside) == "unit"
    assert units.unit_of(root, record, inside.parent / "code.py") == "unit"
    assert units.unit_of(root, record, inside.parent / "brief.md") == "unit"  # an ordinary file now
    assert units.unit_of(root, record, inside.parent) == "unit"  # a folder stands for its own folder
    deep = root / "units/bowline/sub/code.py"
    deep.parent.mkdir()
    deep.write_text("x\n", encoding="utf-8")
    assert units.unit_of(root, record, deep) == "unit"
    draft = root / "units/_draft/README.md"
    draft.parent.mkdir()
    draft.write_text("# x\n", encoding="utf-8")
    assert units.unit_of(root, record, draft) is None  # a skipped folder
    assert units.unit_of(root, record, root / "notes.md") is None


def test_unit_of_reference_shape(tmp_path):
    """The reference project's shape: a theme is only its SUMMARY.md, a unit article must exist or be new."""
    (tmp_path / "study.toml").write_text(
        'schema = 1\ngoal = { kind = "interview" }\nlanguage = { texts = "ru" }\n\n'
        '[[units]]\nkind = "unit"\narticles = ["*/questions/*/*/README.md"]\nskip = [".*", "_*", "charts"]\n'
        'digest_exclude = [".*", "__pycache__", "charts/*.html"]\n\n'
        '[[units]]\nkind = "theme"\narticles = ["*/SUMMARY.md"]\ndigest_exclude = ["[!S]*"]\n',
        encoding="utf-8",
    )
    record = study.load(tmp_path / "study.toml")
    (tmp_path / "options").mkdir()
    (tmp_path / "options/SUMMARY.md").write_text("# тема\n", encoding="utf-8")
    (tmp_path / "options/README.md").write_text("# не юнит\n", encoding="utf-8")
    (tmp_path / "options/questions").mkdir()
    (tmp_path / "options/questions/README.md").write_text("# не секция\n", encoding="utf-8")
    (tmp_path / "_rules").mkdir()
    (tmp_path / "_rules/x.md").write_text("x\n", encoding="utf-8")
    unit_of = units.unit_of
    assert unit_of(tmp_path, record, tmp_path / "options/SUMMARY.md") == "theme"
    assert unit_of(tmp_path, record, tmp_path / "options/questions/03/02/README.md") == "unit"  # a new article
    assert unit_of(tmp_path, record, tmp_path / "PLAN.md") is None
    assert unit_of(tmp_path, record, tmp_path / "docs/design/a.md") is None
    (tmp_path / "docs/routes").mkdir(parents=True)
    assert unit_of(tmp_path, record, tmp_path / "docs/routes") is None  # a folder of no unit
    assert unit_of(tmp_path, record, tmp_path / "options/README.md") is None  # the theme digest leaves it out
    assert unit_of(tmp_path, record, tmp_path / "options/questions/README.md") is None
    assert unit_of(tmp_path, record, tmp_path / "_rules/x.md") is None  # a skipped folder
    assert unit_of(tmp_path, record, tmp_path / "options/questions/03/02/charts/x.html") is None


def test_home_and_refused_paths(root, monkeypatch, capsys):
    monkeypatch.setenv("HOME", str(root))
    assert delegation._resolve(root, "~/x") == Path.home() / "x"
    assert delegation._resolve(root, "$HOME/x") == root / "x"
    assert delegation._resolve(root, "\0bad") is None
    long = "x" * 5000
    assert call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": f"cat {long}"}) == {}
    assert call(root, monkeypatch, capsys, tool_name="Read", tool_input={"file_path": long}) == {}
    assert call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": "cat a\0b.md"}) == {}


def test_sed_script_operand(root, monkeypatch, capsys):
    article = str(root / "units/bowline/README.md")
    assert (
        call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": f"sed -i {article} s/a/b/"}) == {}
    )  # the first operand is the script
    assert (
        outcome(call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": f"sed -i s/a/b/ {article}"}))
        == "deny"
    )
    assert (
        outcome(
            call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": f"sed -i -e s/a/b/ {article}"})
        )
        == "deny"
    )


def test_inline_scripts(root, monkeypatch, capsys):
    def run(command):
        return call(root, monkeypatch, capsys, tool_name="Bash", tool_input={"command": command})

    assert outcome(run("python3 -c \"open('units/bowline/README.md','w').write(1)\"")) == "deny"
    assert run("python3 -c \"open('units/bowline/README.md').read()\"") == {}  # no write mode
    assert outcome(run("python3 -c \"Path('units/bowline/README.md').write_text('x')\"")) == "deny"
    assert outcome(run("python3 -c \"p='units/bowline/README.md'; open(p,'w').write(1)\"")) == "deny"
    assert run("python3 -c \"p='the file units/bowline/README.md is here'; open(p,'w').write(1)\"") == {}
    word = "p='units/bowline'; q='out.txt'; open(q,'w').write(p)"
    assert run(f'python3 -c "{word}"') == {}  # a bare word or a folder is no file
    assert run("python3 -c \"m='w'; open('units/bowline/README.md', m).write(1)\"") == {}  # a variable mode
    assert run('python3 -c "def f(: pass"') == {}  # a script ast cannot parse passes


def test_failure_lets_through(root, monkeypatch, capsys, tmp_path_factory):
    monkeypatch.setattr(sys, "stdin", io.StringIO("{not json"))
    assert cli.main(["hook", "delegation"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("azvedi hook delegation:")

    (root / "study.toml").write_text("schema = 99\n", encoding="utf-8")
    monkeypatch.setattr(
        sys, "stdin", io.StringIO(json.dumps({"hook_event_name": "SessionStart", "session_id": "s", "cwd": str(root)}))
    )
    assert cli.main(["hook", "delegation"]) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "azvedi hook delegation:" in captured.err

    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    bare = tmp_path_factory.mktemp("bare")  # no study.toml in it or above it
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s",
                    "cwd": str(bare),
                    "tool_name": "Read",
                    "tool_input": {},
                }
            )
        ),
    )
    assert cli.main(["hook", "delegation"]) == 0
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")  # no project: silent
