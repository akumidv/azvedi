"""R46: a review whose engine cannot be reached goes to the next one; `[work]` and the memory of the down."""

import datetime
import json
import sys
import tomllib
from pathlib import Path

import pytest
from support import ADAPTER, GOOD, add_engine, fresh_answers, make_desk, review

from azvedi import work


def down_script(reason: str = "the limit is spent", retry_at: str = "") -> str:
    """An adapter that reports an access failure: exit 75, the reason on stderr, the retry time on stdout."""
    return (
        "import json, pathlib, sys\n"
        'pathlib.Path(__file__).with_name("calls").open("a").write("x")\n'
        f"sys.stderr.write({reason + chr(10)!r})\n"
        + (f"print(json.dumps({{'retry_at': {retry_at!r}}}))\n" if retry_at else "")
        + "sys.exit(75)\n"
    )


MIXED_DOWN = (
    "import json, pathlib, sys\n"
    "request = json.load(sys.stdin)\n"
    'counter = pathlib.Path(__file__).with_name("calls")\n'
    "steps = int(counter.read_text()) if counter.exists() else 0\n"
    "if not steps:\n"
    '    counter.write_text("1")\n'
    '    pathlib.Path(request["answer"]).write_text("I loop it.")\n'
    '    print(json.dumps({"session": "s1", "usage": {"input": 7, "cached": 0, "output": 3}}))\n'
    "else:\n"
    '    sys.stderr.write("the limit is spent\\n")\n'
    "    sys.exit(75)\n"
)


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    """A reviewed-like project without any run, with a source copy, article code and a fake engine."""
    return make_desk(reviewed, tmp_path_factory)


def engine_command(desk) -> str:
    """The command json of the desk's fake engine, as study.toml holds it."""
    return json.dumps([sys.executable, str(desk.tools / "engine.py")])


def swap_lens(desk, script: str, current: str, name: str = "lens-alt.py") -> str:
    """Point lens at `script`, replacing the command `current` it points at now; return the new command json."""
    path = desk.tools / name
    path.write_text(script, encoding="utf-8")
    command = json.dumps([sys.executable, str(path)])
    desk.edit("study.toml", current, command)
    return command


def qwen(desk) -> None:
    """Declare a second verifier-level engine of another family, running the fake engine."""
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, name="qwen", family="z", lines=f'level = "verifier"\nmodel = "m2"\ncommand = {command}\n')


def run_record(desk, number: int = 1) -> dict:
    """The run.toml of the `number`th run of bowline."""
    text = (desk.root / f".azvedi/reviews/bowline-{number}/run.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def memory(desk) -> Path:
    return desk.root / ".azvedi/down.toml"


def backdate(desk, minutes: int = 31) -> None:
    """Roll the remembered failure back, so the setting passes without sleeping."""
    text = memory(desk).read_text(encoding="utf-8")
    row = tomllib.loads(text)["down"][0]
    since = datetime.datetime.fromisoformat(row["since"]) - datetime.timedelta(minutes=minutes)
    memory(desk).write_text(text.replace(row["since"], since.isoformat()), encoding="utf-8")


def test_work_entries_split_at_the_first_colon_and_the_last_at():
    assert work.parse_entry("lens", "x") == work.Entry("lens")
    assert work.parse_entry("lens:m1", "x") == work.Entry("lens", "m1")
    assert work.parse_entry("lens@high", "x") == work.Entry("lens", "", "high")
    assert work.parse_entry("lens:a/b.c-d:e@high", "x") == work.Entry("lens", "a/b.c-d:e", "high")
    for bad in ("", "lens:", "lens@", ":m", "@high"):
        with pytest.raises(ValueError, match="work entry"):
            work.parse_entry(bad, "x")


def test_next_engine(desk, capsys):
    """R46.1: the second engine reviews from the beginning; the replacement and its reason are printed and the
    run record keeps both."""
    swap_lens(desk, MIXED_DOWN, engine_command(desk))
    qwen(desk)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert "lens: out of reach, the limit is spent; next try at" in printed
    run = run_record(desk)
    assert run["reviewer"]["engine"] == "qwen"
    assert run["replaced"] == [{"engine": "lens", "model": "m1", "reason": "the limit is spent"}]
    assert [(row["engine"], row["input"]) for row in run["call"]] == [("lens", 7), ("qwen", 10), ("qwen", 10)]
    first = desk.steps()[0]  # qwen started from the beginning, in a copy of its own
    assert (first["session"], "unit/solution.md" in first["files"]) == ("", False)
    assert memory(desk).is_file()
    assert (desk.root / ".azvedi/.gitignore").read_text(encoding="utf-8") == "*\n"


def test_who_may_replace(desk, capsys):
    """R46.2: a next engine of the author's family, of the worker level or without a level is passed over; when
    none is left the review stops naming each engine and its reason."""
    command = engine_command(desk)
    for name, family, lines in (
        ("samefam", "x", 'level = "verifier"\nmodel = "s1"'),
        ("worker", "z", 'level = "worker"\nmodel = "w1"'),
        ("nolevel", "w", 'model = "n1"'),
    ):
        add_engine(desk, name, family, f"{lines}\ncommand = {command}\n")
    swap_lens(desk, down_script(), command)
    code, printed = review(desk, capsys)  # no verifier-level engine left after lens
    assert code == 2
    assert "no engine could run" in printed
    assert "lens: out of reach, the engine lens failed: the limit is spent" in printed
    assert "samefam: of the author's family 'x'" in printed
    assert "worker: worker-level, runs only when named with --engine" in printed
    assert "nolevel: without a level, a review refuses it" in printed
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()
    memory(desk).unlink()  # try again with an eligible engine in the list
    qwen(desk)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert run_record(desk)["reviewer"]["engine"] == "qwen"
    assert "samefam: skipped" in printed and "worker: skipped" in printed and "nolevel: skipped" in printed


def test_only_access(desk, capsys):
    """R46.3: an engine that fails for another reason or answers in a wrong form, or one named with --engine that
    is out of reach, stops the review and no other engine starts."""
    ran = desk.root / "other-ran"
    other = desk.tools / "other.py"
    other.write_text(f"import pathlib\npathlib.Path({str(ran)!r}).write_text('started')\n", encoding="utf-8")
    other_command = json.dumps([sys.executable, str(other)])
    add_engine(desk, "other", "z", f'level = "verifier"\nmodel = "o1"\ncommand = {other_command}\n')
    command = engine_command(desk)
    command = swap_lens(desk, "import sys\nsys.stderr.write('the reason\\n')\nsys.exit(3)\n", command)
    code, printed = review(desk, capsys)  # a failure that is not of access
    assert (code, "the engine lens failed" in printed, "the reason" in printed) == (2, True, True)
    assert not ran.exists() and not (desk.root / ".azvedi/reviews/bowline-1").exists()
    command = swap_lens(desk, ADAPTER, command)
    desk.answers("no json", "no json")
    code, printed = review(desk, capsys)  # an answer of the wrong form
    assert code == 2 and not ran.exists() and not (desk.root / ".azvedi/reviews/bowline-1").exists()
    command = swap_lens(desk, down_script(), command)
    code, printed = review(desk, capsys, "--engine", "lens")  # named: out of reach stops, and is not remembered
    assert code == 2 and "the engine lens failed" in printed and "the limit is spent" in printed
    assert not ran.exists() and not memory(desk).exists()


def test_remembered(desk, capsys):
    """R46.4: an engine out of reach is not called again within retry_minutes or before the time it named; after
    that it is tried again, and a success forgets the failure; an engine named with --engine is always tried."""
    now = datetime.datetime.now().astimezone()
    future = (now + datetime.timedelta(minutes=5)).isoformat()
    command = swap_lens(desk, down_script(), engine_command(desk))
    qwen(desk)
    assert review(desk, capsys)[0] == 0  # lens out of reach, qwen reviews; lens is remembered
    assert (desk.tools / "calls").read_text(encoding="utf-8") == "x"
    fresh_answers(desk, "I loop it.", GOOD)
    code, printed = review(desk, capsys)  # within retry_minutes: lens is not called
    assert code == 0, printed
    assert (desk.tools / "calls").read_text(encoding="utf-8") == "x"
    assert "lens: skipped, the limit is spent; next try at" in printed
    assert run_record(desk, 2)["replaced"] == [{"engine": "lens", "model": "m1", "reason": "the limit is spent"}]
    backdate(desk)
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0  # the setting passed: lens is tried again, fails, qwen reviews
    assert (desk.tools / "calls").read_text(encoding="utf-8") == "xx"
    command = swap_lens(desk, ADAPTER, command)  # lens works now: its success forgets the failure
    backdate(desk)
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0
    assert run_record(desk, 4)["reviewer"]["engine"] == "lens"
    assert "lens" not in memory(desk).read_text(encoding="utf-8")
    command = swap_lens(desk, down_script(retry_at=future), command)
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0  # remembered with the time the engine named
    backdate(desk)
    fresh_answers(desk, "I loop it.", GOOD)
    code, printed = review(desk, capsys)  # the setting passed but the named time holds: lens is still skipped
    assert code == 0, printed
    assert (desk.tools / "calls").read_text(encoding="utf-8") == "xxx"
    assert f"next try at {future[:16]}" in printed
    code, printed = review(desk, capsys, "--engine", "lens")  # named: always tried
    assert code == 2 and (desk.tools / "calls").read_text(encoding="utf-8") == "xxxx"


def test_machine_first(desk, capsys, monkeypatch, tmp_path):
    """R46.5: the machine's work.toml list decides; an unknown engine or a malformed entry in either place is an
    error naming the file."""
    config = tmp_path / "config"
    (config / "azvedi").mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(config))
    machine = config / "azvedi" / "work.toml"
    swap_lens(desk, down_script(), engine_command(desk))
    qwen(desk)
    machine.write_text('review = ["qwen"]\nretry_minutes = 60\n', encoding="utf-8")
    code, printed = review(desk, capsys)  # the machine's list decides: lens is never called
    assert code == 0, printed
    assert run_record(desk)["reviewer"]["engine"] == "qwen"
    assert not (desk.tools / "calls").exists()
    machine.write_text('review = ["lens", "qwen"]\nretry_minutes = 60\n', encoding="utf-8")
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0  # lens out of reach, remembered with the machine's setting
    row = tomllib.loads(memory(desk).read_text(encoding="utf-8"))["down"][0]
    when = datetime.datetime.fromisoformat(row["since"]) + datetime.timedelta(minutes=60)
    fresh_answers(desk, "I loop it.", GOOD)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert f"next try at {when.isoformat(timespec='minutes')}" in printed  # the machine's retry_minutes, not 30
    machine.write_text('review = ["nosuch"]\n', encoding="utf-8")
    code, printed = review(desk, capsys)
    assert code == 2 and str(machine) in printed and "nosuch" in printed
    machine.unlink()
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f'{study}\n[work]\nreview = ["lens:"]\n')
    code, printed = review(desk, capsys)
    assert code == 2 and "study.toml" in printed and "lens:" in printed
    desk.write("study.toml", f'{study}\n[work]\nreview = ["nosuch"]\n')
    code, printed = review(desk, capsys)
    assert code == 2 and "study.toml" in printed and "nosuch" in printed


def test_next_try_is_judged_at_the_failure():
    """R46.4: a time named too far ahead stays unbelieved as it draws near; one named close by ends the wait."""
    since = datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC)
    minutes, days = (lambda n: datetime.timedelta(minutes=n)), (lambda n: datetime.timedelta(days=n))
    far = work.Down("lens", "m", "r", since, since + days(9))
    assert work.next_try(far, since + minutes(1), 30) == since + minutes(30)
    assert work.next_try(far, since + days(2), 30) is None
    near = work.Down("lens", "m", "r", since, since + minutes(5))
    assert work.next_try(near, since + minutes(1), 30) == since + minutes(5)
    assert work.next_try(near, since + minutes(6), 30) is None


def test_an_adapter_exits_75_without_a_reason(desk, capsys):
    """Exit 75 with no reason on stderr is still out of reach; the reason says the adapter gave none."""
    swap_lens(desk, "import sys\nsys.exit(75)\n", engine_command(desk))
    qwen(desk)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert "lens: out of reach, exit status 75 with no reason" in printed
    assert run_record(desk)["replaced"][0]["reason"] == "exit status 75 with no reason"


def test_retry_at_not_believed(desk, capsys):
    """A retry_at without an offset, in the past and far ahead is not believed: the setting applies."""
    now = datetime.datetime.now().astimezone()
    far = (now + datetime.timedelta(days=9)).isoformat()
    command = swap_lens(desk, down_script(), engine_command(desk))
    qwen(desk)
    for retry_at in ((now - datetime.timedelta(hours=1)).isoformat(), far, now.replace(tzinfo=None).isoformat()):
        memory(desk).unlink(missing_ok=True)
        command = swap_lens(desk, down_script(retry_at=retry_at), command)
        fresh_answers(desk, "I loop it.", GOOD)
        assert review(desk, capsys)[0] == 0  # lens out of reach, qwen reviews
        row = tomllib.loads(memory(desk).read_text(encoding="utf-8"))["down"][0]
        when = datetime.datetime.fromisoformat(row["since"]) + datetime.timedelta(minutes=30)
        fresh_answers(desk, "I loop it.", GOOD)
        code, printed = review(desk, capsys)
        assert code == 0, printed
        assert f"lens: skipped, the limit is spent; next try at {when.isoformat(timespec='minutes')}" in printed
        assert retry_at[:16] not in printed  # the named time does not decide: the setting does


def test_a_broken_memory_file_never_stops_a_review(desk, capsys):
    """A memory file that is broken or cannot be written never stops a review."""
    (desk.root / ".azvedi").mkdir(exist_ok=True)
    (desk.root / ".azvedi/down.toml").mkdir()  # a folder where the file should be: reading and writing fail
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert run_record(desk)["reviewer"]["engine"] == "lens"
    (desk.root / ".azvedi/down.toml").rmdir()
    (desk.root / ".azvedi/down.toml").write_text("not toml [", encoding="utf-8")
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0


FAIL_ONCE = (
    "import json, pathlib, sys\n"
    'counter = pathlib.Path(__file__).with_name("calls")\n'
    "steps = int(counter.read_text()) if counter.exists() else 0\n"
    "if not steps:\n"
    '    counter.write_text("1")\n'
    '    sys.stderr.write("the limit is spent\\n")\n'
    "    sys.exit(75)\n" + ADAPTER
)


def test_an_engine_listed_twice_with_two_models(desk, capsys):
    """The entry's model replaces the engine's; the same engine listed twice with two models is tried in order."""
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f'{study}\n[work]\nreview = ["lens:second", "lens:third"]\n')
    swap_lens(desk, FAIL_ONCE, engine_command(desk))
    code, printed = review(desk, capsys)
    assert code == 0, printed
    run = run_record(desk)
    assert run["reviewer"]["model"] == "third"
    assert run["replaced"] == [{"engine": "lens", "model": "second", "reason": "the limit is spent"}]
    assert {step["model"] for step in desk.steps()} == {"third"}


def test_all_engines_remembered_as_down(desk, capsys):
    """With every engine remembered as down no call is made, the exit status is not zero and the unit is unchanged."""
    qwen(desk)
    now = datetime.datetime.now().astimezone().isoformat()
    rows = "\n".join(
        f'[[down]]\nengine = "{name}"\nmodel = "{model}"\nreason = "the limit is spent"\nsince = "{now}"\n'
        for name, model in (("lens", "m1"), ("qwen", "m2"))
    )
    (desk.root / ".azvedi").mkdir(exist_ok=True)
    memory(desk).write_text(rows, encoding="utf-8")
    before = (desk.root / "units/bowline/README.md").read_bytes()
    code, printed = review(desk, capsys)
    assert code != 0
    assert "no engine could run" in printed and "next try at" in printed
    assert not (desk.tools / "state.json").exists()  # no call is made
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()
    assert (desk.root / "units/bowline/README.md").read_bytes() == before
