import datetime
import hashlib
import json
import shutil
import sys
import tempfile
import tomllib
from importlib import resources
from pathlib import Path

import pytest
from support import GOOD, RESULT, add_engine, answer_with, fresh_answers, make_desk, review, stamp

from azvedi import adapter, cli
from azvedi.contract import skeleton, study, units
from azvedi.review import driver, records, rerun, toml
from azvedi.sources import library
from azvedi.status import digest


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    """A reviewed-like project without any run, with a source copy, article code and a fake engine."""
    return make_desk(reviewed, tmp_path_factory)


def test_review_then_stamp(desk, capsys):
    code, printed = review(desk, capsys)
    assert code == 0, printed
    folder = desk.root / ".azvedi/reviews/bowline-1"
    assert sorted(path.name for path in folder.iterdir()) == ["report.md", "result.toml", "run.toml", "snapshot.json"]
    first, second = desk.steps()
    assert "unit/solution.md" not in first["files"]
    assert "unit/solution.md" in second["files"]
    assert {"rerun/load.txt", "sources/01.txt", "sources/INDEX.md"} <= set(first["files"])
    assert (first["session"], second["session"]) == ("", "s1")
    run = records.load_run(folder)
    assert "solution.md" not in run.copied
    assert "I loop it." in (folder / "report.md").read_text(encoding="utf-8")
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0, capsys.readouterr().err


def test_runs_folder_ignores_itself(desk, capsys):
    """R41.7: the runs folder the driver creates holds a .gitignore that ignores all of it; an existing one none."""
    shutil.rmtree(desk.root / ".azvedi")  # the project without a runs folder
    assert review(desk, capsys)[0] == 0
    runs = desk.root / ".azvedi/reviews"
    assert (runs / ".gitignore").read_text(encoding="utf-8") == "*\n"
    assert (runs / "bowline-1" / records.RUN).is_file()
    existing = desk.root / "reviews"
    existing.mkdir()
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f'{study}\n[review]\nruns = "reviews"\n')
    desk.answers(*(["I loop it.", GOOD] * 2))
    assert review(desk, capsys)[0] == 0
    assert not (existing / ".gitignore").exists()
    assert (existing / "bowline-1" / records.RUN).is_file()


def test_new_run_continues_from_the_accepted_one(desk, capsys):
    """A new run id must not repeat the accepted one after the runs folder was deleted."""
    assert review(desk, capsys)[0] == 0
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0
    capsys.readouterr()
    shutil.rmtree(desk.root / ".azvedi/reviews")
    desk.answers(*(["I loop it.", GOOD] * 2))
    assert review(desk, capsys)[0] == 0
    assert (desk.root / ".azvedi/reviews/bowline-2" / records.RUN).is_file()


def test_new_run_skips_a_taken_number(desk, capsys):
    """With the accepted run deleted and a later one kept, a paid review still finds a free folder."""
    assert review(desk, capsys)[0] == 0
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0
    capsys.readouterr()
    runs = desk.root / ".azvedi/reviews"
    (runs / "bowline-1").rename(runs / "bowline-2")
    desk.answers(*(["I loop it.", GOOD] * 2))
    assert review(desk, capsys)[0] == 0
    assert (runs / "bowline-3" / records.RUN).is_file()


def test_review_file_is_not_in_the_copy(desk, capsys):
    """R41.3 + R41.13: the plan text stands in the copy without [review]; a review file appearing or changing
    alters neither the digest nor that text."""
    contract = study.load(desk.root / "study.toml")
    found = units.discover(desk.root, contract)
    unit = next(one for one in found if one.id == "units/bowline")
    rests_on = digest.basis(unit.kind, contract)
    digest_before = digest.digest(unit, found, rests_on)
    text_before = records.plan_text(unit)
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    assert digest.digest(unit, found, digest.basis(unit.kind, contract)) == digest_before
    assert records.plan_text(unit) == text_before
    assert toml.table_span(text_before, "review") is None  # the reviewer never sees the earlier verdict


def test_engine_level_decides_who_reviews(desk, capsys):
    """R12.13: without --engine the verifier-level engine of another family runs, in the order of the contract."""
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, "worker", "z", f'level = "worker"\nmodel = "w1"\ncommand = {command}\n')
    add_engine(desk, "nolevel", "w", f'model = "n1"\ncommand = {command}\n')
    code, printed = review(desk, capsys)
    assert code == 0, printed
    run = tomllib.loads((desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert run["reviewer"]["engine"] == "lens"  # the verifier-level one, not the worker or the levelless one


def test_worker_engine_runs_only_when_named(desk, capsys):
    """R12.13: a worker-level engine runs only when named; its report is kept and gives no stamp."""
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    base = (desk.root / "study.toml").read_text(encoding="utf-8").split("\n[engines.lens]")[0]
    worker = f'[engines.worker]\nfamily = "y"\nlevel = "worker"\nmodel = "w1"\ncommand = {command}\n'
    desk.write("study.toml", f"{base}\n{worker}")
    code, printed = review(desk, capsys, "--engine", "worker")
    assert code == 0, printed
    assert "its report is kept and gives no stamp" in printed
    assert "azvedi stamp" not in printed  # the closing hint does not advise a stamp
    run = tomllib.loads((desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert run["reviewer"]["level"] == "worker"
    code, printed = review(desk, capsys)  # without --engine the worker is not chosen
    assert code == 2 and "only when named" in printed
    assert not (desk.root / ".azvedi/reviews/bowline-2").exists()


def test_engine_without_level_refused_with_the_line_to_add(desk, capsys):
    """R12.13: an engine without a level is refused before any model call; the message shows the line to add."""
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, "nolevel", "w", f'model = "n1"\ncommand = {command}\n')
    code, printed = review(desk, capsys, "--engine", "nolevel")
    assert code == 2
    assert 'level = "verifier"' in printed and "[engines.nolevel]" in printed
    assert not (desk.tools / "state.json").exists()  # no model call


def test_engine_without_model_refused(desk, capsys):
    """R12.17: an engine without a model is refused before any model call."""
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, "nomodel", "w", f'level = "verifier"\ncommand = {command}\n')
    code, printed = review(desk, capsys, "--engine", "nomodel")
    assert code == 2
    assert "model" in printed and "[engines.nomodel]" in printed
    assert not (desk.tools / "state.json").exists()


def test_model_and_effort_are_passed_and_recorded(desk, capsys):
    """R12.17: the adapter gets model and effort; the run record carries both."""
    desk.edit("study.toml", 'model = "m1"', 'model = "m1"\neffort = "medium"')
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert [(row["model"], row["effort"]) for row in desk.steps()] == [("m1", "medium")] * 2
    run = tomllib.loads((desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert (run["reviewer"]["model"], run["reviewer"]["effort"]) == ("m1", "medium")


def test_size_and_spend_are_printed(desk, capsys):
    """R12.18: before the first call the engine, model, effort and copy size; at the end the token sums."""
    desk.edit("study.toml", 'model = "m1"', 'model = "m1"\neffort = "medium"')
    code, printed = review(desk, capsys)
    assert code == 0, printed
    for part in ("lens", "m1", "medium", "files", "KB"):
        assert part in printed
    assert "input 20" in printed and "cached 8" in printed and "output 4" in printed
    assert "estimated" not in printed  # the adapter reported its usage


def test_spend_marked_estimated_when_adapter_reports_none(desk, capsys):
    """R12.18: the sums are marked estimated when the adapter reported no usage."""
    (desk.tools / "nouse").write_text("", encoding="utf-8")
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert "spend:" in printed and "estimated" in printed


def test_findings_recorded_and_next_number(desk, capsys):
    finding = {"id": "f1", "severity": "major", "blocking": True, "place": "README.md:1", "text": 'a "b"\nc'}
    desk.answers("a", GOOD, "a", f"```json\n{json.dumps({**RESULT, 'finding': [finding]})}\n```")
    assert review(desk, capsys)[0] == 0
    assert review(desk, capsys)[0] == 0
    written = records.load_result(desk.root / ".azvedi/reviews/bowline-2")
    assert [(row.id, row.blocking) for row in written.findings] == [("f1", True)]
    assert cli.main(["stamp", "bowline-2", "--root", str(desk.root)]) == 1


def test_wrong_form_gets_one_retry(desk, capsys):
    desk.answers("a", '```json\n{"schema": 1}\n```', GOOD)
    assert review(desk, capsys)[0] == 0
    assert "inventory_complete" in desk.steps()[2]["prompt"]


@pytest.mark.parametrize("second", [GOOD, "no json"])
def test_refusal_without_a_finding_is_asked_again(desk, capsys, second):
    """R12.21: an answer that withholds the stamp without a major or blocking finding is asked once more,
    and told which answer lacks its finding; when the retry does not fit, the first answer stands."""
    desk.answers("I loop it.", answer_with(inventory_complete=False), second)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    steps = desk.steps()
    assert len(steps) == 3
    assert "inventory_complete = false" in steps[2]["prompt"]
    assert "no major or blocking finding" in steps[2]["prompt"]
    written = records.load_result(desk.root / ".azvedi/reviews/bowline-1")
    assert written.inventory_complete is (second == GOOD)


def test_engine_failing_on_the_extra_question_loses_nothing(desk, capsys):
    """R12.21: the review in hand stands when the engine fails while asked for the missing finding."""
    desk.answers("I loop it.", answer_with(inventory_complete=False))  # no third answer: the engine fails
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert records.load_result(desk.root / ".azvedi/reviews/bowline-1").inventory_complete is False


def test_library_book_needs_a_library(desk, capsys):
    """A cited `lib:` key without a library on this machine has no copy: the review does not start without it."""
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds `web:knots` and `lib:book`.")
    code, printed = review(desk, capsys)
    assert code != 0
    assert "lib:book" in printed


def test_only_minor_findings_are_limited(desk, capsys):
    """R12.20: the prompt asks for every blocking and major finding and limits only the minor ones."""
    assert review(desk, capsys)[0] == 0
    prompt = desk.steps()[0]["prompt"]
    assert "every blocking and major finding" in prompt
    assert "at most ten minor ones" in prompt
    assert "`partial` is only when" in prompt
    assert "leaves out an edge condition is `supports` with a minor finding" in desk.steps()[1]["prompt"]


def test_second_wrong_form_leaves_no_run(desk, capsys):
    desk.answers("a", "no json", "no json")
    assert review(desk, capsys)[0] == 2
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (("sources/manifest.json", "web:knots", "web:other"), "no local copy"),
        (("units/bowline/README.toml", 'author_family = "x"', 'author_family = "y"'), "no engine of another family"),
        (("units/bowline/README.toml", 'author_family = "x"\n', ""), "author's family is unknown"),
        (("units/bowline/README.md", "**Status:** draft", ""), "azvedi check"),
    ],
)
def test_refused_before_any_call(desk, capsys, change, reason):
    desk.edit(*change)
    code, printed = review(desk, capsys)
    assert code == 2
    assert reason in printed
    assert not (desk.tools / "state.json").exists()
    assert not (desk.root / ".azvedi/work.jsonl").exists()


def test_disposition_appended_to_result_parses(desk, capsys):
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:1", "text": "what"}
    desk.answers("a", f"```json\n{json.dumps({**RESULT, 'finding': [finding]})}\n```")
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    row = '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "no"\nby = "human"\n'
    result.write_text(result.read_text(encoding="utf-8") + row, encoding="utf-8")
    assert records.load_result(result.parent).dispositions["f1"].decision == "rejected"


def test_failing_engine_keeps_scratch_folder(desk, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "scratch"))
    (tmp_path / "scratch").mkdir()
    (desk.tools / "engine.py").write_text('import sys\nsys.exit("engine broke")\n', encoding="utf-8")
    code, printed = review(desk, capsys)
    assert (code, "engine broke" in printed) == (2, True)
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()
    (work,) = (tmp_path / "scratch").iterdir()
    assert f"scratch folder {work}" in printed
    assert (work / "copy" / "unit" / "README.md").is_file()


def adapter_writing(answer: bytes, reply: str) -> str:
    return (
        "import json, pathlib, sys\n"
        'request = json.load(sys.stdin)\nwith pathlib.Path(__file__).with_name("count").open("a") as f: f.write("x")\n'
        f'pathlib.Path(request["answer"]).write_bytes({answer!r})\nprint({reply!r})\n'
    )


@pytest.mark.parametrize(
    "script",
    [adapter_writing(b"ok", "not json"), adapter_writing(b"\xff\xfe", '{"session": "s1"}')],
)
def test_broken_adapter_is_not_retried(desk, capsys, script):
    (desk.root / "units/bowline/solution.md").unlink()
    (desk.tools / "engine.py").write_text(script, encoding="utf-8")
    code, printed = review(desk, capsys)
    assert (code, "the engine lens failed" in printed) == (2, True)
    assert (desk.tools / "count").read_text() == "x"


def test_missing_engine_executable(desk, capsys):
    desk.edit("study.toml", json.dumps(sys.executable), '"/no/such/engine"')
    code, printed = review(desk, capsys)
    assert (code, "the engine lens failed" in printed, "/no/such/engine" in printed) == (2, True, True)


def test_engine_timeout(desk, capsys, monkeypatch):
    monkeypatch.setattr(adapter, "ENGINE_TIMEOUT", 0.2)
    (desk.tools / "engine.py").write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
    code, printed = review(desk, capsys)
    assert (code, "the engine lens failed" in printed, "timed out" in printed) == (2, True, True)


def test_failed_engine_is_not_replaced(desk, capsys):
    """R12.11: the chosen engine failing stops the review; the other one is never started and nothing is written."""
    broken = desk.tools / "broken.py"
    noise = "print('the reason' + 'w' * 9000, file=sys.stderr)"
    broken.write_text(f"import sys\n{noise}\nsys.exit(3)\n", encoding="utf-8")
    ran = desk.root / "other-ran"
    other = desk.tools / "other.py"
    other.write_text(f"import pathlib\npathlib.Path({str(ran)!r}).write_text('started')\n", encoding="utf-8")
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    study = study.replace(
        json.dumps([sys.executable, str(desk.tools / "engine.py")]), json.dumps([sys.executable, str(broken)])
    )
    other_command = json.dumps([sys.executable, str(other)])
    study += f'\n[engines.other]\nfamily = "z"\nlevel = "verifier"\nmodel = "o1"\ncommand = {other_command}\n'
    desk.write("study.toml", study)
    before = (desk.root / "units/bowline/README.md").read_bytes()
    for options in ([], ["--engine", "lens"]):  # chosen by the driver, and named
        code, printed = review(desk, capsys, *options)
        assert code == 2 and "the engine lens failed" in printed and "the reason" in printed
        assert not ran.exists()  # the other engine is not started
        assert not (desk.root / ".azvedi/reviews/bowline-1").exists()  # no run, report or result
        assert (desk.root / "units/bowline/README.md").read_bytes() == before  # the unit is unchanged


def test_no_rerun_and_no_answers_is_one_step(desk, capsys):
    desk.edit("units/bowline/README.toml", 'planned_evidence = "E5"', 'planned_evidence = "E4"')
    (desk.root / "units/bowline/solution.md").unlink()
    desk.answers(GOOD)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    (only,) = desk.steps()
    assert only["session"] == ""
    run = (desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8")
    assert "self_check" not in tomllib.loads(run)


def test_code_that_changes_the_unit_refused(desk, capsys):
    desk.write("units/bowline/load.py", 'open("units/bowline/new.txt", "w").write("x")\nprint("load = 2.5")\n')
    code, printed = review(desk, capsys)
    assert (code, "changed the files" in printed) == (2, True)


def test_a_value_not_filled_in_yet_stops_the_review(desk, capsys, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(desk.root / "scratch"))
    (desk.root / "scratch").mkdir()
    desk.edit("units/bowline/README.toml", "value = 2.5, ", "")
    code, printed = review(desk, capsys)
    assert code == 2
    assert "execution 'load': label 'load =' has no value yet" in printed
    assert not (desk.tools / "state.json").exists()  # no engine was started
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()
    assert not list((desk.root / "scratch").iterdir())


def test_review_gives_the_copy_of_a_git_file_as_it_is(desk, capsys, tmp_path):
    source = tmp_path / "knot.py"
    source.write_text('PAGE = "<p>A knot</p>"\n', encoding="utf-8")
    key = "git:org/knots@0123abc"
    words = ["sources", "add", key, str(source), "--partial", "src/knot.py", "--root", str(desk.root)]
    assert cli.main(words) == 0
    desk.edit("units/bowline/README.md", "`web:knots`", f"`web:knots` and `{key}`")
    desk.answers("I loop it.", "no json", "no json")  # a form failure keeps the scratch copy
    code, printed = review(desk, capsys)
    assert code == 2, printed
    copy = Path(printed.split("scratch folder ")[1].split(" ")[0]) / "copy"
    assert f"`{key}` = 02.txt" in (copy / "sources/INDEX.md").read_text(encoding="utf-8")
    assert (copy / "sources/02.txt").read_text(encoding="utf-8") == 'PAGE = "<p>A knot</p>"\n'
    assert 'statement = "The knot holds under load."' in (copy / "unit/README.toml").read_text(encoding="utf-8")


def test_an_unreadable_pdf_stops_the_review_before_the_code(desk, capsys, tmp_path):
    """R47.3: a copy whose PDF gives no text is found before the code runs and before any engine is called."""
    source = tmp_path / "scan.pdf"
    source.write_bytes(b"%PDF a scan")
    text = (desk.root / "study.toml").read_text(encoding="utf-8")
    command = json.dumps([sys.executable, "-c", "pass"])
    desk.write("study.toml", f"{text}\n[sources]\npdf_text = {command}\n")
    assert cli.main(["sources", "add", "web:scan", str(source), "--root", str(desk.root)]) == 0
    desk.edit("units/bowline/README.md", "`web:knots`", "`web:knots` and `web:scan`")
    desk.write("units/bowline/load.py", 'open("ran.txt", "w").write("x")\nprint("load = 2.5")\n')
    code, printed = review(desk, capsys)
    assert code == 2 and "no text from the PDF of web:scan" in printed
    assert not (desk.root / "ran.txt").exists()
    assert not (desk.tools / "state.json").exists()  # no engine was started
    assert not (desk.root / ".azvedi/reviews/bowline-1").exists()


@pytest.mark.parametrize("case", ["status-full", "missing-full", "status-change"])
def test_a_failed_rerun_stops_the_review(desk, capsys, monkeypatch, case):
    """R47.1: an execution that ends with another status stops the review before any engine is called."""
    kind, mode = case.split("-")
    monkeypatch.setattr(tempfile, "tempdir", str(desk.root / "scratch"))
    (desk.root / "scratch").mkdir()
    ran = desk.root / "other-ran"
    other = desk.tools / "other.py"
    other.write_text(f"import pathlib\npathlib.Path({str(ran)!r}).write_text('started')\n", encoding="utf-8")
    command = json.dumps([sys.executable, str(other)])
    add_engine(desk, "other", "z", f'level = "verifier"\nmodel = "o1"\ncommand = {command}\n')
    if mode == "change":
        assert review(desk, capsys)[0] == 0  # a base run the change mode continues from
        desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
        fresh_answers(desk, "I loop it.", GOOD)  # the step state of the base run is cleared
    if kind == "status":
        desk.write("units/bowline/load.py", 'import sys\nprint("the reason", file=sys.stderr)\nsys.exit(1)\n')
    else:
        desk.edit("units/bowline/README.toml", f"{sys.executable} units/bowline/load.py", "/no/such/program")
    options = ["--mode", "change"] if mode == "change" else []
    code, printed = review(desk, capsys, *options)
    assert code == 2
    reasons = {"status": ["status 1", "the reason"], "missing": ["status 127", "/no/such/program"]}[kind]
    for part in ("load", "no engine was called", *reasons):
        assert part in printed
    assert not (desk.tools / "state.json").exists()  # no engine was started
    assert not ran.exists()  # the second declared engine was not started either
    assert not (desk.root / f".azvedi/reviews/bowline-{'2' if mode == 'change' else '1'}").exists()  # no run folder
    assert not (desk.root / ".azvedi/down.toml").exists()  # a failed rerun is no reason to replace an engine
    assert not (desk.root / ".azvedi/work.jsonl").exists()  # no engine, no spend
    assert not list((desk.root / "scratch").iterdir())  # no scratch folder left behind


@pytest.mark.parametrize(
    ("text", "value"),
    [("load = 2.5", 2.5), ("load =\n  -1e-3 kN", -0.001), ("load = \N{MINUS SIGN}2,5", -2.5), ("other 1", None)],
)
def test_value_after_label(text, value):
    assert rerun.value_after("load =", text) == value


@pytest.mark.parametrize(("got", "ok"), [(1e12 + 100, True), (1e12 + 1e5, False)])
def test_tolerance_scales_with_the_value(got, ok):
    assert rerun.is_within(got, skeleton.Expectation("load =", 1e12, 0)) is ok


def reviewed_times(desk, capsys, count):
    """A full review, then `count` change reviews of a changed text; what each of them printed."""
    assert review(desk, capsys)[0] == 0
    return [changed_review(desk, capsys, number) for number in range(1, count + 1)]


def changed_review(desk, capsys, number, **extra):
    """Change the article once more and review the change; what was printed."""
    desk.edit("units/bowline/README.md", "Tie it", f"Tie it {number}")
    fresh_answers(
        desk, "I loop it.", answer_with(impact_bounded=True, hunk=[{"id": "H1", "outcome": "accepted"}], **extra)
    )
    code, output = review(desk, capsys, "--mode", "change")
    assert code == 0, output
    return output


def test_last_round_is_named(desk, capsys):
    first, second, third = reviewed_times(desk, capsys, 3)
    assert "round 1 of 3 since the full review\n" in first
    assert "revise.md" not in second
    assert "round 3 of 3 since the full review: " in third
    assert "revise.md" in third


def test_count_restarts_after_stamp(desk, capsys):
    desk.answers("I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0
    assert "round " not in changed_review(desk, capsys, 1)
    assert "round 1 of 3\n" in changed_review(desk, capsys, 2)


def test_a_full_review_starts_the_rounds_anew(desk, capsys):
    """R49.1: a full review is round 0, the rounds count from the last one, in the note, R6.23 and the stamp."""
    reviewed_times(desk, capsys, 2)
    fresh_answers(desk, "I loop it.", GOOD)
    code, printed = review(desk, capsys)  # bowline-4, a full review again
    assert code == 0, printed
    assert "round " not in printed
    assert "round 1 of 3 since the full review (4 runs since the stamp)\n" in changed_review(desk, capsys, 3)
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:3", "text": "wrong"}
    changed_review(desk, capsys, 4, finding=[{**finding, "quote": "Tie it"}])
    result = desk.root / ".azvedi/reviews/bowline-6/result.toml"
    row = '\n[[disposition]]\nfinding = "f1"\ndecision = "deferred"\nreason = "edge"\nby = "verifier"\n'
    result.write_text(result.read_text(encoding="utf-8") + row, encoding="utf-8")
    code, printed = stamp(desk, capsys, "bowline-6")
    assert code == 1 and "before the last round (2 of 3)" in printed
    result.write_text(result.read_text(encoding="utf-8").replace('"deferred"', '"rejected"'), encoding="utf-8")
    code, printed = stamp(desk, capsys, "bowline-6")
    assert code == 0, printed
    assert records.load_review(desk.root / "units/bowline/README.toml").rounds == 3


def test_the_reviewer_gets_the_page_on_content(desk, capsys):
    """R50.1: the page stands after the review method, and the checklist of the run covers both."""
    pages = resources.files("azvedi") / "method"
    method, content = ((pages / name).read_text(encoding="utf-8") for name in ("review.md", "content.md"))
    assert review(desk, capsys)[0] == 0
    prompts = "\n".join(step["prompt"] for step in desk.steps())
    assert 0 <= prompts.index(method) < prompts.index(content)
    run = tomllib.loads((desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert run["checklist"] == hashlib.sha256(f"{method}\n\n{content}".encode()).hexdigest()


def test_a_worker_level_full_review_starts_nothing_anew(desk, capsys):
    """R49.1: a full run whose reviewer cannot stamp does not reset the rounds."""
    reviewed_times(desk, capsys, 1)
    run = (desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8")
    assert 'level = "verifier"' in run
    worker = run.replace('level = "verifier"', 'level = "worker"')
    desk.write(".azvedi/reviews/bowline-3/run.toml", worker)
    unit = next(u for u in units.discover(desk.root, desk_contract(desk)) if u.id == "units/bowline")
    assert driver.earlier_rounds(unit, desk.root, desk_contract(desk)).number == 3
    desk.write(".azvedi/reviews/bowline-3/run.toml", run)
    assert driver.earlier_rounds(unit, desk.root, desk_contract(desk)).number == 1


def desk_contract(desk):
    return study.load(desk.root / "study.toml")


QUOTE = "It holds the knot\n`web:knots`."  # across a line end: whitespace is collapsed


@pytest.mark.parametrize(
    "case",
    [
        ("major", False, None, "quoted", True),
        ("major", False, "It holds nothing.", "quoted", True),
        ("minor", True, None, "quoted", True),
        ("major", False, None, "no json", True),
        ("major", False, None, None, True),  # no third answer: the engine fails
        ("major", False, None, "still none", True),
        ("major", False, QUOTE, None, False),
        ("major", False, "outcome =", None, False),  # the plan counts too
        ("minor", False, None, None, False),
    ],
)
def test_a_major_finding_of_a_change_review_quotes(desk, capsys, case):
    """R49.2: a major or blocking finding of a change review quotes the text, else one more question is asked."""
    severity, blocking, quote, second, asked = case
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    finding = {"id": "f1", "severity": severity, "blocking": blocking, "place": "README.md:3", "text": "wrong"}
    if quote:
        finding["quote"] = quote
    answer = answer_with(impact_bounded=True, finding=[finding], hunk=[{"id": "H1", "outcome": "accepted"}])
    quoted = answer_with(impact_bounded=True, finding=[{**finding, "quote": QUOTE}], hunk=[])
    later = {"quoted": [quoted], "no json": ["no json"], "still none": [answer], None: []}[second]
    fresh_answers(desk, answer, *later)
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    steps = desk.steps()
    assert len(steps) == 1 + asked
    if asked:
        assert "The finding f1 is major or blocking but quotes no statement" in steps[1]["prompt"]
        assert "but names no major" not in steps[1]["prompt"]
    folder = desk.root / ".azvedi/reviews/bowline-2"
    (written,) = records.load_result(folder).findings
    assert written.quote == (QUOTE if second == "quoted" else quote or "")
    is_marked = "(quotes nothing)" in (folder / "report.md").read_text(encoding="utf-8")
    assert is_marked is (asked and second != "quoted")


def test_unquoted_findings_are_one_question(desk, capsys):
    """R49.2: every finding without a quote goes into the one extra question."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:3", "text": "wrong"}
    findings = [finding, {**finding, "id": "f2"}]
    answer = answer_with(impact_bounded=True, finding=findings, hunk=[{"id": "H1", "outcome": "accepted"}])
    fresh_answers(desk, answer, answer)
    assert review(desk, capsys, "--mode", "change")[0] == 0
    (_, asked) = desk.steps()
    assert "The finding f1 is" in asked["prompt"] and "The finding f2 is" in asked["prompt"]


def test_a_full_review_asks_no_quote_and_keeps_one(desk, capsys):
    """R49.2: full mode asks for no quote; one that the answer carries is kept."""
    bare = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:3", "text": "wrong"}
    desk.answers("I loop it.", answer_with(finding=[bare, {**bare, "id": "f2", "quote": "not there"}]))
    assert review(desk, capsys)[0] == 0
    assert len(desk.steps()) == 2
    assert '"quote"' not in desk.steps()[1]["prompt"]
    folder = desk.root / ".azvedi/reviews/bowline-1"
    assert [row.quote for row in records.load_result(folder).findings] == ["", "not there"]
    assert "quotes nothing" not in (folder / "report.md").read_text(encoding="utf-8")


def test_round_limit_of_contract_and_unreadable_runs(desk, capsys):
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f"{study}\n[review]\nmax_rounds = 1\n")
    desk.write(".azvedi/reviews/broken-1/run.toml", "not toml [")
    desk.write(".azvedi/reviews/other-1/run.toml", 'unit = "units/other"\n')
    (first,) = reviewed_times(desk, capsys, 1)
    assert "round 1 of 1 since the full review: " in first


def test_library_book_in_the_review_copy(desk, bookshelf, capsys):
    bookshelf.add("knot-book", ["A knot.", "A bowline holds."])
    desk.edit("units/bowline/README.md", "`web:knots`", "`lib:knot-book`")
    desk.answers("I loop it.", GOOD.replace("web:knots", "lib:knot-book"))
    material = driver.prepare("units/bowline", desk.root, study.load(desk.root / "study.toml"), bookshelf.environ)
    [(key, copy)] = material.copies.items()
    assert key == "lib:knot-book"
    assert library.text_of(copy, ()) == "=== page 1 ===\nA knot.\n=== page 2 ===\nA bowline holds.\n"
    code, printed = review(desk, capsys)
    assert code == 0, printed
    run = tomllib.loads((desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert [(row["key"], row["sha256"]) for row in run["span"]] == [("lib:knot-book", copy.sha256)]
    assert bookshelf.extractor.read_count() == 1


def test_effort_depends_on_the_mode(desk, capsys):
    """R12.19: `effort_by_mode` names the effort of a kind of review; the run records the one it used."""
    desk.edit("study.toml", 'model = "m1"', 'model = "m1"\neffort = "high"\neffort_by_mode = { change = "medium" }')
    assert review(desk, capsys)[0] == 0
    assert {step["effort"] for step in desk.steps()} == {"high"}
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert {step["effort"] for step in desk.steps()} == {"medium"}
    used = [records.load_run(desk.root / f".azvedi/reviews/bowline-{number}").reviewer_effort for number in (1, 2)]
    assert used == ["high", "medium"]


def listed(desk):
    """A numbered sources list in the desk article: entry 1 has its copy, entry 2 is labelled and has none, and
    a suggested reading outside the list has none either (R43.4)."""
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds [1] and [2, not verified].")
    desk.edit(
        "units/bowline/README.md",
        "## 3. Check yourself",
        "## Sources\n\n1. Knot guide `web:knots`.\n2. Not verified — Locked page `web:locked`.\n\n"
        "Suggested reading: `web:extra`.\n\n## 3. Check yourself",
    )


def test_review_keeps_a_labelled_source_without_a_copy(desk, capsys):
    """R43.4: a labelled source and a suggested reading outside the list need no copy; the review does not
    refuse for them, and the source index calls the labelled one not verified."""
    listed(desk)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert len(desk.steps()) == 2  # the attempt and the review; nothing refused along the way
    fresh_answers(desk, "I loop it.", "no json", "no json")  # a form failure keeps the scratch copy
    code, printed = review(desk, capsys)
    assert code != 0
    work = Path(printed.split("scratch folder ")[1].split(" ")[0])
    index = (work / "copy" / "sources" / "INDEX.md").read_text(encoding="utf-8")
    assert "Not verified, support nothing" in index
    assert "`web:locked`" in index


def test_evidence_rows_on_a_labelled_key_go_to_retry(desk, capsys):
    """R43.4: an evidence row E1 to E3 on a labelled key goes to the retry — the source was never read."""
    listed(desk)
    bad = answer_with(
        source=[
            {"claim": "holds", "evidence": "E1", "key": "web:locked", "locator": "p. 1", "outcome": "supports"},
            {"claim": "strength", "evidence": "E5", "outcome": "supports"},
        ]
    )
    desk.answers("I loop it.", bad, GOOD)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    steps = desk.steps()
    assert len(steps) == 3
    assert "does not fit" in steps[2]["prompt"]
    assert "labels as not read" in steps[2]["prompt"]


def test_index_names_no_labelled_source_when_the_list_labels_none(desk, capsys):
    """The index carries the heading only when the article's list labels a source."""
    desk.answers("I loop it.", "no json", "no json")  # the review fails on form; the scratch copy is kept
    code, printed = review(desk, capsys)
    assert code != 0
    work = Path(printed.split("scratch folder ")[1].split(" ")[0])
    index = (work / "copy" / "sources" / "INDEX.md").read_text(encoding="utf-8")
    assert "Not verified" not in index


def work_lines(desk):
    text = (desk.root / ".azvedi/work.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def failed_cost(desk, capsys):
    assert cli.main(["metrics", "cost", "--json", "--root", str(desk.root)]) == 0
    return json.loads(capsys.readouterr().out)


def test_a_run_record_holds_when_the_review_started(desk, capsys):
    material = driver.prepare("units/bowline", desk.root, desk_contract(desk))
    order = driver.order(material.contract, "x", "")
    started = datetime.datetime(2026, 3, 2, 1, 30, 5, 999, tzinfo=datetime.timezone(datetime.timedelta(hours=3)))
    folder, _, scratch = driver.review_chain(material, order, lambda _: None, started=started)
    shutil.rmtree(scratch)
    assert records.load_run(folder).at == "2026-03-01T22:30:05Z"
    # no stamp decision depends on it: a run without one, as older versions wrote, is stamped the same
    path = folder / records.RUN
    path.write_text(path.read_text(encoding="utf-8").replace('at = "2026-03-01T22:30:05Z"\n', ""), encoding="utf-8")
    assert records.load_run(folder).at == ""
    code, printed = stamp(desk, capsys)
    assert code == 0, printed


def test_the_command_passes_the_clock(desk, capsys):
    before = datetime.datetime.now(datetime.UTC).replace(microsecond=0)
    assert review(desk, capsys)[0] == 0
    at = records.load_run(desk.root / ".azvedi/reviews/bowline-1").at
    assert at.endswith("Z")
    assert before <= datetime.datetime.fromisoformat(at) <= datetime.datetime.now(datetime.UTC)
    assert not (desk.root / ".azvedi/work.jsonl").exists()  # the run record holds the spend


def test_a_refused_answer_leaves_its_spend(desk, capsys):
    desk.answers("a", "no json", "no json")
    assert review(desk, capsys)[0] == 2
    (line,) = work_lines(desk)
    assert (line["kind"], line["unit"], line["engine"], line["model"]) == ("review", "units/bowline", "lens", "m1")
    assert [call["input"] for call in line["calls"]] == [10, 10, 10]
    assert line["outcome"].startswith("failed: ")
    assert datetime.datetime.fromisoformat(line["time"]).tzinfo
    report = failed_cost(desk, capsys)
    assert (report["failed_runs"], report["total"]["input"], report["total"]["runs"]) == (1, 30, 1)
    assert [(row["kind"], row["about"], row["failed"]) for row in report["top_runs"]] == [
        ("review", "units/bowline", True)
    ]
    assert cli.main(["metrics", "cost", "--root", str(desk.root)]) == 0
    printed = capsys.readouterr().out
    assert "failed runs, counted above: 1" in printed and "units/bowline  failed" in printed


def test_an_engine_failing_at_once_is_a_failed_run(desk, capsys):
    (desk.tools / "engine.py").write_text('import sys\nsys.exit("сломан")\n', encoding="utf-8")
    for options in ([], ["--engine", "lens"]):
        assert review(desk, capsys, *options)[0] == 2
    first, second = work_lines(desk)
    assert first["calls"] == second["calls"] == []
    assert "сломан" in first["outcome"]
    report = failed_cost(desk, capsys)
    assert (report["failed_runs"], report["total"]["runs"], report["total"]["input"]) == (2, 2, 0)
    assert report["total"]["estimated"]


def test_every_engine_out_of_reach_leaves_one_line(desk, capsys):
    down = desk.tools / "down.py"
    down.write_text("import sys\nsys.exit(75)\n", encoding="utf-8")
    half = desk.tools / "half.py"
    half.write_text(
        "import json, pathlib, sys\n"
        "request = json.load(sys.stdin)\n"
        'if request["session"]:\n    sys.exit(75)\n'
        'pathlib.Path(request["answer"]).write_text("I loop it.")\n'
        'print(json.dumps({"session": "s1", "usage": {"input": 7, "cached": 0, "output": 3}}))\n',
        encoding="utf-8",
    )
    desk.edit("study.toml", json.dumps(str(desk.tools / "engine.py")), json.dumps(str(half)))
    add_engine(
        desk, "other", "z", f'level = "verifier"\nmodel = "o1"\ncommand = {json.dumps([sys.executable, str(down)])}\n'
    )
    code, printed = review(desk, capsys)
    assert code == 2 and "no engine could run" in printed
    (line,) = work_lines(desk)
    assert [(call["engine"], call["input"]) for call in line["calls"]] == [("lens", 7)]
    assert [row["engine"] for row in line["replaced"]] == ["lens", "other"]
    assert line["engine"] == "other"
    assert "no engine could run" in line["outcome"]
    assert failed_cost(desk, capsys)["total"]["input"] == 7
    (desk.root / ".azvedi/work.jsonl").unlink()
    assert review(desk, capsys)[0] == 2  # both are remembered as down: nothing is called
    assert not (desk.root / ".azvedi/work.jsonl").exists()


def test_a_replaced_engine_of_a_standing_review_is_written_once(desk, capsys):
    down = desk.tools / "down.py"
    down.write_text("import sys\nsys.exit(75)\n", encoding="utf-8")
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, "other", "z", f'level = "verifier"\nmodel = "o1"\ncommand = {command}\n')
    lens = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    text = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", text.replace(lens, json.dumps([sys.executable, str(down)]), 1))
    code, printed = review(desk, capsys)
    assert code == 0, printed
    assert not (desk.root / ".azvedi/work.jsonl").exists()


def test_a_failure_after_a_fallback_keeps_the_earlier_engine(desk, capsys):
    """The code changes the unit before the second engine is asked: the first one was called."""
    half = desk.tools / "half.py"
    half.write_text("import sys\nsys.exit(75)\n", encoding="utf-8")
    command = json.dumps([sys.executable, str(desk.tools / "engine.py")])
    add_engine(desk, "other", "z", f'level = "verifier"\nmodel = "o1"\ncommand = {command}\n')
    text = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", text.replace(command, json.dumps([sys.executable, str(half)]), 1))
    marker = desk.tools / "ran-once"
    desk.write(
        "units/bowline/load.py",
        "import pathlib\n"
        f"marker = pathlib.Path({str(marker)!r})\n"
        'if marker.exists():\n    open("units/bowline/new.txt", "w").write("x")\n'
        "marker.write_text('x')\n"
        'print("load = 2.5")\n',
    )
    code, printed = review(desk, capsys)
    assert code == 2 and "changed the files" in printed
    (line,) = work_lines(desk)
    assert (line["engine"], line["calls"]) == ("lens", [])


def test_an_interruption_keeps_the_answered_calls(desk, capsys, monkeypatch):
    step = adapter.Session._step

    def interrupted(session, request, answer):
        if request["session"]:
            raise KeyboardInterrupt
        return step(session, request, answer)

    monkeypatch.setattr(adapter.Session, "_step", interrupted)
    with pytest.raises(KeyboardInterrupt):
        review(desk, capsys)
    (line,) = work_lines(desk)
    assert ([call["input"] for call in line["calls"]], line["outcome"]) == ([10], "failed: KeyboardInterrupt")


def test_a_line_that_cannot_be_written_does_not_hide_the_error(desk, capsys):
    (desk.tools / "engine.py").write_text('import sys\nsys.exit("engine broke")\n', encoding="utf-8")
    (desk.root / ".azvedi/work.jsonl").mkdir(parents=True)
    code, printed = review(desk, capsys)
    assert code == 2
    assert "the record was not written" in printed and "engine broke" in printed
