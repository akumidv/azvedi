import hashlib
import json
import sys
import tempfile
import tomllib

import pytest

from azvedi import cli
from azvedi.contract import skeleton, study
from azvedi.review import driver, records, rerun
from azvedi.sources import library

ADAPTER = """
import json, pathlib, sys
request = json.load(sys.stdin)
state = pathlib.Path(__file__).with_name("state.json")
steps = json.loads(state.read_text()) if state.exists() else []
copy = pathlib.Path(request["copy"])
files = sorted(str(p.relative_to(copy)) for p in copy.rglob("*") if p.is_file())
steps.append({"files": files, "prompt": request["prompt"], "session": request["session"]})
state.write_text(json.dumps(steps))
answers = json.loads(pathlib.Path(__file__).with_name("answers.json").read_text())
pathlib.Path(request["answer"]).write_text(answers[len(steps) - 1])
print(json.dumps({"session": "s1", "usage": {"input": 10, "cached": 4, "output": 2}}))
"""
RESULT = {
    "schema": 1,
    "inventory_complete": True,
    "coverage_confirmed": True,
    "source": [
        {"claim": "holds", "evidence": "E1", "key": "web:knots", "locator": "p. 1", "outcome": "supports"},
        {"claim": "strength", "evidence": "E5", "outcome": "supports"},
    ],
    "finding": [],
}
GOOD = f"Done.\n\n```json\n{json.dumps(RESULT)}\n```\n"
PAGE = "<p>A bowline holds.</p>"


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    """A reviewed-like project without any run, with a source copy, article code and a fake engine."""
    project, tools = reviewed.project, tmp_path_factory.mktemp("tools")
    for name in ("run.toml", "result.toml"):
        (project.root / reviewed.folder / name).unlink()
    (project.root / reviewed.folder).rmdir()
    (tools / "engine.py").write_text(ADAPTER, encoding="utf-8")
    command = json.dumps([sys.executable, str(tools / "engine.py")])
    study = (project.root / "study.toml").read_text(encoding="utf-8")
    project.write("study.toml", f'{study}\n[engines.lens]\nfamily = "y"\ncommand = {command}\n')
    project.edit("units/bowline/README.md", "It holds.", "It holds `web:knots`.")
    project.edit("units/bowline/README.md", "A line.", "A line takes 2.5. <!-- azvedi:claim strength -->")
    project.edit("units/bowline/brief.md", "python load.py", f"{sys.executable} units/bowline/load.py")
    project.edit("units/bowline/brief.md", 'outcome = "tie', 'author_family = "x"\noutcome = "tie')
    project.write("units/bowline/load.py", 'print("load = 2.5")\n')
    project.write("sources/web/knots.html", PAGE)
    row = {"key": "web:knots", "path": "web/knots.html", "sha256": hashlib.sha256(PAGE.encode()).hexdigest()}
    project.write("sources/manifest.json", json.dumps([row]))
    project.tools = tools
    project.answers = lambda *texts: (tools / "answers.json").write_text(json.dumps(texts))
    project.steps = lambda: json.loads((tools / "state.json").read_text())
    project.answers("I loop it.", GOOD)
    return project


def review(project, capsys, *options):
    code = cli.main(["review", "units/bowline", "--root", str(project.root), *options])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def test_review_then_stamp(desk, capsys):
    code, printed = review(desk, capsys)
    assert code == 0, printed
    folder = desk.root / "docs/reviews/bowline-1"
    assert sorted(path.name for path in folder.iterdir()) == ["report.md", "result.toml", "run.toml"]
    first, second = desk.steps()
    assert "unit/solution.md" not in first["files"]
    assert "unit/solution.md" in second["files"]
    assert {"rerun/load.txt", "sources/01.txt", "sources/INDEX.md"} <= set(first["files"])
    assert (first["session"], second["session"]) == ("", "s1")
    run = records.load_run(folder)
    assert "solution.md" not in run.copied
    assert "I loop it." in (folder / "report.md").read_text(encoding="utf-8")
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0, capsys.readouterr().err


def test_findings_recorded_and_next_number(desk, capsys):
    finding = {"id": "f1", "severity": "major", "blocking": True, "place": "README.md:1", "text": 'a "b"\nc'}
    desk.answers("a", GOOD, "a", f"```json\n{json.dumps({**RESULT, 'finding': [finding]})}\n```")
    assert review(desk, capsys)[0] == 0
    assert review(desk, capsys)[0] == 0
    written = records.load_result(desk.root / "docs/reviews/bowline-2")
    assert [(row.id, row.is_blocking) for row in written.findings] == [("f1", True)]
    assert cli.main(["stamp", "bowline-2", "--root", str(desk.root)]) == 1


def test_wrong_form_gets_one_retry(desk, capsys):
    desk.answers("a", '```json\n{"schema": 1}\n```', GOOD)
    assert review(desk, capsys)[0] == 0
    assert "inventory_complete" in desk.steps()[2]["prompt"]


def test_second_wrong_form_leaves_no_run(desk, capsys):
    desk.answers("a", "no json", "no json")
    assert review(desk, capsys)[0] == 2
    assert not (desk.root / "docs/reviews/bowline-1").exists()


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (("sources/manifest.json", "web:knots", "web:other"), "no local copy"),
        (("units/bowline/brief.md", 'author_family = "x"', 'author_family = "y"'), "no engine of another family"),
        (("units/bowline/brief.md", 'author_family = "x"\n', ""), "author's family is unknown"),
        (("units/bowline/README.md", "**Status:** draft", ""), "azvedi check"),
    ],
)
def test_refused_before_any_call(desk, capsys, change, reason):
    desk.edit(*change)
    code, printed = review(desk, capsys)
    assert code == 2
    assert reason in printed
    assert not (desk.tools / "state.json").exists()


def test_disposition_appended_to_result_parses(desk, capsys):
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:1", "text": "what"}
    desk.answers("a", f"```json\n{json.dumps({**RESULT, 'finding': [finding]})}\n```")
    assert review(desk, capsys)[0] == 0
    result = desk.root / "docs/reviews/bowline-1/result.toml"
    row = '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "no"\nby = "human"\n'
    result.write_text(result.read_text(encoding="utf-8") + row, encoding="utf-8")
    assert records.load_result(result.parent).dispositions["f1"].decision == "rejected"


def test_failing_engine_keeps_scratch_folder(desk, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "scratch"))
    (tmp_path / "scratch").mkdir()
    (desk.tools / "engine.py").write_text('import sys\nsys.exit("engine broke")\n', encoding="utf-8")
    code, printed = review(desk, capsys)
    assert (code, "engine broke" in printed) == (2, True)
    assert not (desk.root / "docs/reviews/bowline-1").exists()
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
    monkeypatch.setattr(driver, "ENGINE_TIMEOUT", 0.2)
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
    study += f'\n[engines.other]\nfamily = "z"\ncommand = {json.dumps([sys.executable, str(other)])}\n'
    desk.write("study.toml", study)
    before = (desk.root / "units/bowline/README.md").read_bytes()
    for options in ([], ["--engine", "lens"]):  # chosen by the driver, and named
        code, printed = review(desk, capsys, *options)
        assert code == 2 and "the engine lens failed" in printed and "the reason" in printed
        assert not ran.exists()  # the other engine is not started
        assert not (desk.root / "docs/reviews/bowline-1").exists()  # no run, report or result
        assert (desk.root / "units/bowline/README.md").read_bytes() == before  # the unit is unchanged


def test_no_rerun_and_no_answers_is_one_step(desk, capsys):
    desk.edit("units/bowline/brief.md", 'planned_evidence = "E5"', 'planned_evidence = "E4"')
    (desk.root / "units/bowline/solution.md").unlink()
    desk.answers(GOOD)
    code, printed = review(desk, capsys)
    assert code == 0, printed
    (only,) = desk.steps()
    assert only["session"] == ""
    run = (desk.root / "docs/reviews/bowline-1/run.toml").read_text(encoding="utf-8")
    assert "self_check" not in tomllib.loads(run)


def test_code_that_changes_the_unit_refused(desk, capsys):
    desk.write("units/bowline/load.py", 'open("units/bowline/new.txt", "w").write("x")\nprint("load = 2.5")\n')
    code, printed = review(desk, capsys)
    assert (code, "changed the files" in printed) == (2, True)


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
    desk.answers(*(["I loop it.", GOOD] * count))
    printed = []
    for _ in range(count):
        code, output = review(desk, capsys)
        assert code == 0, output
        printed.append(output)
    return printed


def test_last_round_is_named(desk, capsys):
    first, second, third, fourth = reviewed_times(desk, capsys, 4)
    assert "round " not in first
    assert "round 1 of 3\n" in second
    assert "revise.md" not in third
    assert "round 3 of 3: " in fourth
    assert "revise.md" in fourth


def test_count_restarts_after_stamp(desk, capsys):
    desk.answers(*(["I loop it.", GOOD] * 3))
    assert review(desk, capsys)[0] == 0
    assert cli.main(["stamp", "bowline-1", "--root", str(desk.root)]) == 0
    assert "round " not in review(desk, capsys)[1]
    assert "round 1 of 3" in review(desk, capsys)[1]


def test_round_limit_of_contract_and_unreadable_runs(desk, capsys):
    study = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f"{study}\n[review]\nmax_rounds = 1\n")
    desk.write("docs/reviews/broken-1/run.toml", "not toml [")
    desk.write("docs/reviews/other-1/run.toml", 'unit = "units/other"\n')
    first, second = reviewed_times(desk, capsys, 2)
    assert "round " not in first
    assert "round 1 of 1: " in second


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
    run = tomllib.loads((desk.root / "docs/reviews/bowline-1/run.toml").read_text(encoding="utf-8"))
    assert [(row["key"], row["sha256"]) for row in run["span"]] == [("lib:knot-book", copy.sha256)]
    assert bookshelf.extractor.read_count() == 1
