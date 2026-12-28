"""`azvedi work`: the contract of `[work]` and `[own]`, the choice of the executor and the run of an engine."""

from __future__ import annotations

import datetime
import hashlib
import json
import sys
import tempfile
import tomllib
from pathlib import Path

import pytest

from azvedi import cli
from azvedi.attach import delegation, hooks
from azvedi.contract import schema, study

# Records what it sees; answers from answers.json in order; an answer "exit N" ends with that status.
ADAPTER = """
import json, pathlib, sys
request = json.load(sys.stdin)
here = pathlib.Path(__file__)
state = here.with_name(here.stem + "-state.json")
steps = json.loads(state.read_text()) if state.exists() else []
copy = pathlib.Path(request["copy"])
files = {str(p.relative_to(copy)): p.read_text() for p in copy.rglob("*") if p.is_file()}
steps.append({"files": files, "prompt": request["prompt"], "session": request["session"],
              "model": request["model"], "effort": request["effort"], "copy": request["copy"]})
state.write_text(json.dumps(steps))
answer = json.loads(here.with_name("answers.json").read_text())[len(steps) - 1]
if answer.startswith("exit "):
    sys.stderr.write("the limit is spent\\n")
    sys.exit(int(answer.split()[1]))
pathlib.Path(request["answer"]).write_text(answer)
print(json.dumps({"session": "s1", "usage": {"input": 10, "cached": 4, "output": 2}}))
"""
PAGE = "<p>A bow-\nline   holds the load. It is well-\nknown.</p>"


@pytest.fixture(autouse=True)
def isolated(tmp_path_factory, monkeypatch):
    """No machine file of the developer, and scratch folders under pytest's folder."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("scratch")))


def machine_file(text: str) -> Path:
    import os

    path = Path(os.environ["XDG_CONFIG_HOME"]) / "azvedi" / "work.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class Desk:
    """A project with a brief, two files, one source copy and engines that run the fake adapter."""

    def __init__(self, project, tools: Path) -> None:
        self.project, self.root, self.tools = project, project.root, tools
        project.write("brief.md", "Look at the bowline.\n")
        project.write("notes/plan.toml", "claim = 1\n")
        project.write("sources/web/knots.html", PAGE)
        row = {"key": "web:knots", "path": "web/knots.html", "sha256": hashlib.sha256(PAGE.encode()).hexdigest()}
        project.write("sources/manifest.json", json.dumps([row]))
        self.answers("done")

    def engine(self, name: str, level: str = "verifier", model: str = "m") -> str:
        script = self.tools / f"{name}.py"
        script.write_text(ADAPTER, encoding="utf-8")
        level_line = f'level = "{level}"\n' if level else ""
        command = json.dumps([sys.executable, str(script)])
        return f'[engines.{name}]\nfamily = "y"\n{level_line}model = "{model}"\ncommand = {command}\n'

    def contract(self, work: str, *engines: str, rest: str = "") -> None:
        base = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
        self.project.write("study.toml", f"{base}\n[work]\n{work}\n{rest}\n{''.join(engines)}")

    def answers(self, *texts: str) -> None:
        (self.tools / "answers.json").write_text(json.dumps(texts), encoding="utf-8")

    def steps(self, name: str) -> list[dict]:
        state = self.tools / f"{name}-state.json"
        return json.loads(state.read_text(encoding="utf-8")) if state.exists() else []

    def run(self, capsys, *words: str) -> tuple[int, str, str]:
        code = cli.main(["work", *words, "--root", str(self.root)])
        printed = capsys.readouterr()
        return code, printed.out, printed.err

    def do(self, capsys, kind: str, *words: str) -> tuple[int, str, str]:
        return self.run(capsys, kind, str(self.root / "brief.md"), *words)

    def record(self) -> list[dict]:
        path = self.root / ".azvedi/work.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


@pytest.fixture
def desk(project, tmp_path_factory) -> Desk:
    return Desk(project, tmp_path_factory.mktemp("tools"))


EXTERNAL = 'external = ["plan", "gap-check", "phrase-check", "source-search"]'


# The contract


def test_the_defaults_keep_every_kind_own_and_nothing_external(project):
    contract = study.load(project.root / "study.toml")
    assert contract.work.external == ()
    assert contract.work.never == (".env", ".env.*", "*/.env", "*/.env.*")
    assert not any(contract.work.routes.values())
    assert contract.work.own == {}


@pytest.mark.parametrize(
    "lines",
    [
        '[work]\nwrite = ["lens"]',
        '[work]\nedit = ["own", "lens:m1"]',
        '[work]\nexternal = ["review"]',
        '[work]\nexternal = ["write"]',
        '[own.claude]\nverifier = "x"',
        '[own."no spaces"]\nstrong = "x"',
        "[check]\nmax_words = 0",
    ],
)
def test_a_wrong_work_key_is_an_error_naming_the_file(desk, capsys, lines):
    desk.project.write("study.toml", f'schema = 1\ngoal = {{ kind = "learn" }}\nlanguage = {{ texts = "en" }}\n{lines}')
    code, _, err = desk.run(capsys)
    assert code == 2 and "study.toml" in err


@pytest.mark.parametrize("line", ['external = ["plan"]', "never = []", 'write = ["lens"]'])
def test_the_machine_file_may_not_hold_what_the_project_decides(desk, capsys, line):
    path = machine_file(line)
    code, _, err = desk.run(capsys)
    assert code == 2 and str(path) in err


def test_the_machine_replaces_each_key_it_names_and_own_by_harness(desk, capsys):
    desk.contract(
        f'{EXTERNAL}\nplan = ["lens"]\nphrase-check = ["lens"]',
        desk.engine("lens"),
        rest='[own.claude]\nstrong = "p1"\nworker = "p2"\n[own.other]\nstrong = "q"\n',
    )
    machine_file('plan = ["own"]\n[own.claude]\nstrong = "m1"\n')
    _, out, _ = desk.run(capsys)
    assert "plan [strong]: own" in out and "phrase-check [strong]: lens (may be used)" in out
    _, out, _ = desk.do(capsys, "plan")
    assert "agent or model (claude): m1" in out and "agent or model (other): q" in out
    _, out, _ = desk.do(capsys, "phrase-check", "--harness", "claude")
    assert desk.steps("lens")  # the project's list decides where the machine names none
    machine_file('phrase-check = ["own"]\n[own.claude]\nworker = "m1"\n')
    _, out, _ = desk.do(capsys, "phrase-check", "--harness", "claude")
    assert "no agent is registered" in out  # the machine's table of a harness replaces the whole project table


# The listing


def test_the_listing_names_level_executors_use_and_the_time_until_down(desk, capsys):
    desk.contract(
        'external = ["plan", "source-search"]\n'
        'plan = ["strong-one", "cheap", "own"]\ngap-check = ["strong-one"]\nsource-search = ["cheap", "bare"]',
        desk.engine("strong-one"),
        desk.engine("cheap", "worker"),
        desk.engine("bare", ""),
    )
    (desk.root / ".azvedi").mkdir()
    since = datetime.datetime.now().astimezone()
    (desk.root / ".azvedi/down.toml").write_text(
        f'[[down]]\nengine = "strong-one"\nmodel = "m"\nreason = "r"\nsince = "{since.isoformat()}"\n', encoding="utf-8"
    )
    code, out, _ = desk.run(capsys)
    lines = out.splitlines()
    assert code == 0 and len(lines) == 6
    until = (since + datetime.timedelta(minutes=30)).isoformat(timespec="minutes")
    assert f"strong-one (may be used; down until {until})" in lines[0]
    assert "cheap (may not be used: worker-level, plan needs the strong level)" in lines[0]
    assert "strong-one (may not be used: gap-check is not in work.external of study.toml" in out
    assert "source-search [worker]: cheap (may be used), bare (may not be used: without a level)" in out
    assert "write [author]: own" in out and "edit [worker]: own" in out


def test_an_engine_without_a_model_may_not_be_used(desk, capsys):
    unnamed = desk.engine("bare").replace('model = "m"\n', "")
    desk.contract('external = ["phrase-check"]\nphrase-check = ["bare", "bare:named"]', unnamed)
    code, out, _ = desk.run(capsys)
    assert code == 0
    assert "bare (may not be used: without a model: name it in [engines.bare] of study.toml or in the entry)" in out
    assert "bare:named (may be used)" in out


def test_an_unknown_engine_is_an_error_naming_the_file(desk, capsys):
    desk.contract('plan = ["own", "nosuch"]')
    for words in ((), ("plan", str(desk.root / "brief.md"))):
        code, _, err = desk.run(capsys, *words)
        assert code == 2 and "nosuch" in err and "study.toml" in err


# Own


def test_own_prints_the_agent_the_instructions_and_the_material(desk, capsys):
    desk.contract('gap-check = ["own"]', rest='[own.claude]\nstrong = "big"\n')
    code, out, err = desk.do(capsys, "gap-check", "--file", "brief.md", "--second", "notes/plan.toml")
    assert code == 0, err
    assert "agent or model (claude): big" in out
    assert "method/briefs/gap-check.md" in out
    assert str(desk.root / "brief.md") in out and "files: brief.md" in out
    assert "second files: notes/plan.toml" in out
    assert "the plan is given only after the own list is written" in out
    assert not desk.record() and not desk.steps("lens")


def test_the_check_of_general_phrases_needs_a_strong_model(desk, capsys):
    levels = '[own.claude]\nstrong = "big"\nworker = "small"\n'
    desk.contract(f'{EXTERNAL}\nphrase-check = ["cheap", "own"]', desk.engine("cheap", "worker"), rest=levels)
    code, out, err = desk.do(capsys, "phrase-check")
    assert code == 0, err
    assert "agent or model (claude): big" in out and "small" not in out
    assert not desk.steps("cheap")


def test_own_without_a_registered_agent_says_so(desk, capsys):
    desk.contract("", rest='[own.claude]\nstrong = "big"\n')
    for kind, words in (("plan", ("--harness", "other")), ("edit", ()), ("source-search", ("--source", "web:knots"))):
        code, out, _ = desk.do(capsys, kind, *words)
        assert code == 0 and "no agent is registered" in out, kind


@pytest.mark.parametrize(("kind", "page"), [("write", "author.md"), ("edit", "revise.md")])
def test_writing_kinds_always_end_at_own_and_only_echo_the_material(desk, capsys, kind, page):
    desk.contract(f'{kind} = ["own"]')
    code, out, _ = desk.do(capsys, kind, "--file", "not-there.md", "--source", "web:x")
    assert code == 0
    assert page in out and "files: not-there.md" in out and "sources: web:x" in out


def test_no_executor_left_names_each_reason_and_the_level(desk, capsys):
    desk.contract('plan = ["cheap", "lens"]\nexternal = []', desk.engine("cheap", "worker"), desk.engine("lens"))
    code, out, err = desk.do(capsys, "plan")
    assert code == 2 and not out
    assert "needs the strong level" in err
    assert "cheap: plan is not in work.external" in err and "lens: plan is not in work.external" in err
    assert not desk.steps("lens") and not desk.record()


def test_a_level_too_low_skips_the_engine_and_own_ends_the_search(desk, capsys):
    desk.contract(f'{EXTERNAL}\nplan = ["cheap", "own", "lens"]', desk.engine("cheap", "worker"), desk.engine("lens"))
    code, out, err = desk.do(capsys, "plan")
    assert code == 0 and "own: do plan" in out
    assert "cheap: skipped, worker-level, plan needs the strong level" in err
    assert not desk.steps("cheap") and not desk.steps("lens")


# Refusals before any call


@pytest.mark.parametrize(
    ("words", "message"),
    [
        (("--file", "missing.md"), "no file missing.md"),
        (("--file", "../outside.md"), "outside the project"),
        (("--file", "link.md"), "outside the project"),
        (("--file", ".env"), "never given to an engine"),
        (("--file", "deep/er/.env.local"), "never given to an engine"),
        (("--file", "alias.md"), "never given to an engine"),
        (("--file", "private/a.md"), "never given to an engine"),
        (("--out", "brief.md"), "already exists"),
        (("--out", "no/such/out.md"), "does not exist"),
        (("--second", "brief.md"), "--second is for gap-check only"),
        (("--source", "web:knots"), "--source is for source-search only"),
    ],
)
def test_what_is_refused_before_any_call(desk, capsys, monkeypatch, words, message):
    desk.contract(f'{EXTERNAL}\nplan = ["lens"]\nnever = ["private", ".env", "*/.env.*"]', desk.engine("lens"))
    desk.project.write(".env", "KEY=1")
    desk.project.write("deep/er/.env.local", "KEY=1")
    desk.project.write("private/a.md", "x")
    (desk.root.parent / "outside.md").write_text("x", encoding="utf-8")
    (desk.root / "link.md").symlink_to(desk.root.parent / "outside.md")
    (desk.root / "alias.md").symlink_to(desk.root / ".env")
    monkeypatch.chdir(desk.root)
    code, _, err = desk.do(capsys, "plan", *words)
    assert code == 2 and message in err
    assert not desk.steps("lens") and not desk.record()


@pytest.mark.parametrize(
    ("kind", "words", "message"),
    [
        ("source-search", (), "needs at least one --source"),
        ("source-search", ("--source", "web:none"), "no local copy"),
        ("gap-check", (), "needs --second"),
        ("gap-check", ("--file", "notes/plan.toml", "--second", "notes/plan.toml"), "first step would see it"),
    ],
)
def test_the_material_a_kind_needs(desk, capsys, kind, words, message):
    desk.contract(f'{EXTERNAL}\n{kind} = ["lens"]', desk.engine("lens"))
    code, _, err = desk.do(capsys, kind, *words)
    assert code == 2 and message in err and not desk.steps("lens")


def test_a_brief_the_project_never_gives_is_refused_and_one_outside_it_is_read(desk, capsys, tmp_path_factory):
    desk.contract(f'{EXTERNAL}\nplan = ["lens"]', desk.engine("lens"))
    desk.project.write(".env", "KEY=1")
    code, _, err = desk.run(capsys, "plan", str(desk.root / ".env"))
    assert code == 2 and "never given" in err and not desk.steps("lens")
    outside = tmp_path_factory.mktemp("elsewhere") / "task.md"
    outside.write_text("A task from outside.", encoding="utf-8")
    code, _, err = desk.run(capsys, "plan", str(outside))
    assert code == 0, err
    assert "A task from outside." in desk.steps("lens")[0]["prompt"]


# Running an engine


def test_an_engine_works_in_a_folder_of_the_given_files_only(desk, capsys):
    desk.contract(f'{EXTERNAL}\nplan = ["lens:other@high"]', desk.engine("lens"))
    desk.answers("The plan.")
    before = {str(p): p.read_bytes() for p in desk.root.rglob("*") if p.is_file()}
    code, out, err = desk.do(capsys, "plan", "--file", "notes/plan.toml")
    assert code == 0, err
    assert out == "The plan.\n"
    step = desk.steps("lens")[0]
    assert step["files"] == {"notes/plan.toml": "claim = 1\n"}
    assert (step["model"], step["effort"]) == ("other", "high")
    assert "# Planning what a unit covers" in step["prompt"] and "Look at the bowline." in step["prompt"]
    assert "code `en`" in step["prompt"]
    assert "spend: input 10, cached 4, output 2" in err and "lens: model other, effort high" in err
    assert not Path(step["copy"]).parent.exists()  # the scratch folder is removed
    after = {str(p): p.read_bytes() for p in desk.root.rglob("*") if p.is_file() and ".azvedi" not in p.parts}
    assert after == before
    (line,) = desk.record()
    assert (line["kind"], line["brief"], line["engine"], line["model"], line["effort"]) == (
        "plan", "brief.md", "lens", "other", "high"
    )  # fmt: skip
    assert line["outcome"] == "done" and line["replaced"] == []
    assert line["calls"][0]["input"] == 10 and line["seconds"] >= 0 and line["time"]
    assert (desk.root / ".azvedi/.gitignore").read_text(encoding="utf-8") == "*\n"


def test_out_writes_a_new_file_and_prints_nothing(desk, capsys):
    desk.contract(f'{EXTERNAL}\nphrase-check = ["lens"]', desk.engine("lens"))
    out_file = desk.root / "answer.md"
    code, out, err = desk.do(capsys, "phrase-check", "--out", str(out_file))
    assert code == 0, err
    assert out == "" and out_file.read_text(encoding="utf-8") == "done\n"


def test_an_engine_out_of_reach_is_remembered_and_the_next_one_works(desk, capsys):
    desk.contract(f'{EXTERNAL}\nplan = ["lens", "spare"]', desk.engine("lens"), desk.engine("spare", model="s"))
    desk.answers("exit 75")
    (desk.tools / "spare.py").write_text(ADAPTER.replace('"answers.json"', '"spare.json"'), encoding="utf-8")
    (desk.tools / "spare.json").write_text(json.dumps(["from spare", "again"]), encoding="utf-8")
    code, out, err = desk.do(capsys, "plan")
    assert code == 0, err
    assert out == "from spare\n" and "lens: out of reach, the limit is spent; next try at" in err
    assert desk.record()[0]["replaced"] == [{"engine": "lens", "model": "m", "reason": "the limit is spent"}]
    assert tomllib.loads((desk.root / ".azvedi/down.toml").read_text(encoding="utf-8"))["down"][0]["engine"] == "lens"
    code, out, err = desk.do(capsys, "plan")
    assert code == 0 and out == "again\n" and "lens: skipped, the limit is spent; next try at" in err
    assert len(desk.steps("lens")) == 1
    assert desk.record()[1]["replaced"][0]["engine"] == "lens"


def test_all_out_of_reach_exits_2_and_records_the_call(desk, capsys):
    desk.contract(f'{EXTERNAL}\nplan = ["lens"]', desk.engine("lens"))
    desk.answers("exit 75")
    code, _, err = desk.do(capsys, "plan")
    assert code == 2 and "no executor left" in err and "lens: out of reach" in err
    assert desk.record()[0]["outcome"] == "no executor left"


def test_any_other_failure_stops_keeps_the_folder_and_tries_no_other(desk, capsys):
    desk.contract(f'{EXTERNAL}\nplan = ["lens", "spare"]', desk.engine("lens"), desk.engine("spare"))
    desk.answers("exit 3")
    code, _, err = desk.do(capsys, "plan")
    assert code == 2 and "the engine lens failed: the limit is spent" in err
    folder = Path(err.split("the scratch folder is kept: ")[1].strip())
    assert folder.is_dir() and not desk.steps("spare")
    assert desk.record()[0]["outcome"].startswith("failed: the engine lens failed")


def test_gap_check_gives_the_second_files_only_in_the_second_step(desk, capsys):
    desk.contract(f'{EXTERNAL}\ngap-check = ["lens"]', desk.engine("lens"))
    desk.answers("My list.", "The gaps.")
    code, out, err = desk.do(capsys, "gap-check", "--file", "brief.md", "--second", "notes/plan.toml")
    assert code == 0, err
    first, second = desk.steps("lens")
    assert sorted(first["files"]) == ["brief.md"] and sorted(second["files"]) == ["brief.md", "notes/plan.toml"]
    assert "Do the first step only" in first["prompt"] and second["session"] == "s1"
    assert "notes/plan.toml" in second["prompt"]
    assert out == ("## First step: own list\n\nMy list.\n\n## Second step: comparison with the plan\n\nThe gaps.\n")
    assert len(desk.record()[0]["calls"]) == 2


def block(*rows: tuple[str, str], not_found: list | None = None) -> str:
    """An answer of source-search: one row per (statement, quote) from web:knots."""
    record = {
        "schema": 1,
        "row": [{"statement": s, "key": "web:knots", "place": "p. 1", "quote": q} for s, q in rows],
        "not_found": not_found or [],
    }
    return f"```json\n{json.dumps(record)}\n```\n"


def search(desk, capsys, *answers: str) -> tuple[int, str, str]:
    desk.contract(f'{EXTERNAL}\nsource-search = ["cheap"]', desk.engine("cheap", "worker"))
    desk.answers(*answers)
    return desk.do(capsys, "source-search", "--source", "web:knots")


def test_quotes_are_compared_with_white_space_collapsed_and_hyphens_joined(desk, capsys):
    nothing = [{"statement": "it floats", "searched": "float"}]
    code, out, err = search(
        desk, capsys, block(("a", "A bowline holds the load."), ("b", "It is well-known."), not_found=nothing)
    )
    assert code == 0, out + err
    assert out.count("| yes |") == 2 and "NOT FOUND" not in out and "| it floats | float |" in out
    files = desk.steps("cheap")[0]["files"]
    assert files["sources/INDEX.md"] == "# Sources: key = file\n- `web:knots` = 01.txt\n"
    assert "holds the load" in files["sources/01.txt"] and "<p>" not in files["sources/01.txt"]
    assert '"not_found"' in desk.steps("cheap")[0]["prompt"]


def test_a_quote_that_is_not_in_the_copy_is_marked_listed_first_and_exits_1(desk, capsys):
    code, out, _ = search(desk, capsys, block(("a|b", "holds the load"), ("c", "it never slips")))
    rows = out.splitlines()[2:]
    assert code == 1
    assert rows[0].startswith("| **NOT FOUND** | c |") and rows[1].startswith("| yes | a\\|b |")
    assert desk.record()[0]["outcome"] == "a quote is not in its copy"


@pytest.mark.parametrize("bad", ["no block at all", block(("a", "x")).replace("web:knots", "web:other")])
def test_a_wrong_block_is_asked_for_once_more_in_the_same_session(desk, capsys, bad):
    code, out, err = search(desk, capsys, bad, block(("a", "holds the load")))
    assert code == 0, err
    assert "asking again" in err and "| yes |" in out
    assert desk.steps("cheap")[1]["session"] == "s1"


def test_a_block_wrong_twice_fails_and_keeps_the_folder(desk, capsys):
    code, out, err = search(desk, capsys, "nothing", "still nothing")
    assert code == 2 and not out and "wrong form" in err
    assert Path(err.split("the scratch folder is kept: ")[1].strip()).is_dir()
    assert len(desk.record()[0]["calls"]) == 2


def test_a_copy_matched_by_never_is_refused(desk, capsys):
    desk.contract(f'{EXTERNAL}\nsource-search = ["lens"]\nnever = ["sources/web"]', desk.engine("lens"))
    code, _, err = desk.do(capsys, "source-search", "--source", "web:knots")
    assert code == 2 and "never given" in err and not desk.steps("lens")


def test_a_file_under_the_name_of_the_sources_folder_is_refused(desk, capsys):
    desk.contract(f'{EXTERNAL}\nsource-search = ["lens"]', desk.engine("lens"))
    desk.project.write("sources/INDEX.md", "mine")
    code, _, err = desk.do(capsys, "source-search", "--source", "web:knots", "--file", "sources/INDEX.md")
    assert code == 2 and "taken" in err and not desk.steps("lens")


# The delegation hook


def test_own_claude_wins_over_the_delegation_names(desk, capsys, monkeypatch):
    desk.contract("", rest='[delegation]\nmode = "enforce"\nworker = "w-old"\nauthor = "a-old"\n')
    contract = study.load(desk.root / "study.toml")
    own = {"claude": study.Levels(worker="w-new"), "other": study.Levels(author="a-other")}
    named = delegation.with_own(contract, own).delegation
    assert (named.worker, named.author) == ("w-new", "a-old")
    machine_file('[own.claude]\nauthor = "a-machine"\n')
    payload = {"hook_event_name": "SessionStart", "cwd": str(desk.root)}
    answer = hooks._decide(payload)["hookSpecificOutput"]["additionalContext"]
    assert "a-machine" in answer and "a-old" not in answer and "w-old" in answer


def test_the_shipped_contract_template_shows_the_new_keys_as_comments():
    from azvedi.attach import project as attach_project

    text = attach_project.new_contract("learn", "en")
    for key in ("# gap-check", "# external", "# never", "# [own.claude]", "# max_words"):
        assert key in text
    uncommented = "\n".join(
        line[2:] if line.startswith(("# [work]", "# plan =", "# external", "# never", "# [own.claude]")) else line
        for line in text.splitlines()
    )
    assert study.parse(tomllib.loads(uncommented)).work.external == ("source-search",)
    with pytest.raises(schema.RecordError):
        study.parse(tomllib.loads(f"{text}\n[work]\nwrite = ['x']\n"))
