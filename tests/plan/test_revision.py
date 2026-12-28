"""R16: the ladder step and `plan revision`."""

import datetime
import json
from pathlib import Path

import pytest
from course import Course, entry

from azvedi import cli
from azvedi.contract import study
from azvedi.plan import learner, render
from azvedi.plan import revision as revision_plan
from azvedi.status import digest

LADDER = (3, 7, 14, 30, 60, 120)
TODAY = datetime.date(2030, 5, 10)
TRACK = '[plan]\nlearner_state = "state.json"\n\n[plan.tracks.dev]\ntargets = ["units/a"]\n'


def run(course: Course, capsys, *words: str) -> tuple[int, str, str]:
    code = cli.main([*words, "--root", str(course.root)])
    printed = capsys.readouterr()
    return code, printed.out, printed.err


def revision(course: Course, capsys, *words: str) -> tuple[int, str, str]:
    return run(course, capsys, "plan", "revision", "--date", "2030-05-10", *words)


def marked(box: int = 1, due: str | None = "2030-05-10", status: str = "ready", **extra: object) -> dict[str, object]:
    return {"status": status, "box": box, "at": "2030-04-01T10:00:00Z", "due": due, **extra}


def save(course: Course, entries: dict[str, object], path: str = "state.json") -> Path:
    """Write a state file; a short name stands for a unit under `units/`."""
    listed = {name if "/" in name else f"units/{name}": value for name, value in entries.items()}
    return course.write(path, json.dumps({"version": 2, "units": listed}))


def held(box: int, due: datetime.date | None = None, status: str = "ready") -> learner.Entry:
    return learner.Entry(status, box, "2030-04-01T10:00:00Z", due)


def test_ladder_step() -> None:
    after = learner.ladder_step(held(2, TODAY), "completed", TODAY, LADDER)
    assert (after.status, after.box, after.due, after.at) == ("ready", 3, TODAY + datetime.timedelta(14), "2030-05-10")
    first = learner.ladder_step(None, "completed", TODAY, LADDER)
    assert (first.box, first.due) == (1, TODAY + datetime.timedelta(3))
    last = learner.ladder_step(held(6, TODAY), "completed", TODAY, LADDER)
    assert (last.box, last.due) == (6, TODAY + datetime.timedelta(120))


def test_needs_repeat_resets() -> None:
    after = learner.ladder_step(held(4, TODAY + datetime.timedelta(9)), "needs-repeat", TODAY, LADDER)
    assert (after.status, after.box, after.due) == ("review", 0, TODAY)


def test_completed_before_the_date_keeps_box_and_date() -> None:
    due = TODAY + datetime.timedelta(1)
    after = learner.ladder_step(held(3, due), "completed", TODAY, LADDER)
    assert (after.box, after.due, after.at) == (3, due, "2030-05-10")
    for before in (held(3, None), held(3, due, "review"), held(3, TODAY)):
        assert learner.ladder_step(before, "completed", TODAY, LADDER).box == 4


def test_not_attempted_changes_nothing() -> None:
    before = held(2, TODAY)
    assert learner.ladder_step(before, "not-attempted", TODAY, LADDER) is before
    assert learner.ladder_step(None, "not-attempted", TODAY, LADDER) is None
    with pytest.raises(ValueError, match="done"):
        learner.ladder_step(before, "done", TODAY, LADDER)


def test_due_units_in_order(course: Course, capsys) -> None:
    course.contract('[plan]\nlearner_state = "state.json"\n')
    for name in "abcdefg":
        course.unit(name, [])
    save(
        course,
        {
            "a": marked(3, "2030-05-09"),
            "b": marked(2, "2030-05-01"),
            "c": marked(1, "2030-05-09"),
            "d": marked(1, "2030-05-09"),
            "e": marked(1, "2030-05-20"),
            "f": marked(0, None),
        },
    )
    code, printed, _ = revision(course, capsys, "--json")
    document = json.loads(printed)
    assert code == 0
    assert [row["unit"] for row in document["due"]] == ["units/b", "units/c", "units/d", "units/a"]
    assert document["due"][0]["days_overdue"] == 9
    assert document["later"] == {"count": 1, "nearest": "2030-05-20"}
    assert (document["studied_without_date"], document["not_studied"]) == (1, 1)
    _, text, _ = revision(course, capsys)
    assert "   1. draft  units/b \N{EM DASH} Title of b  [box 2; due 2030-05-01, days overdue: 9]" in text
    assert "Due later: 1. The nearest date: 2030-05-20.\nStudied without a date: 1.\nNot studied yet: 1." in text


def test_track_limits_to_targets_and_what_they_need(course: Course, capsys) -> None:
    course.contract(TRACK)
    course.unit("a", ["b"])
    course.unit("b", [], entries=entry("c", need="helpful"))
    course.unit("c", [])
    save(course, {name: marked() for name in "abc"})
    for words, expected in (
        (("--track", "dev"), ["units/a", "units/b"]),
        (("--outcome", "units/c"), ["units/c"]),
        ((), ["units/a", "units/b", "units/c"]),
    ):
        printed = revision(course, capsys, "--json", *words)[1]
        assert [row["unit"] for row in json.loads(printed)["due"]] == expected
    assert "Targets that hold no unit: units/x" in revision(course, capsys, "--outcome", "units/x")[1]


def test_nothing_due_is_one_line(course: Course, capsys) -> None:
    course.contract('[plan]\nlearner_state = "state.json"\n')
    course.unit("a", [])
    save(course, {"a": marked(due="2030-06-01")})
    assert revision(course, capsys)[:2] == (
        0,
        "Nothing is due for revision on 2030-05-10. The nearest date: 2030-06-01.\n",
    )
    save(course, {})
    assert revision(course, capsys)[1] == "Nothing is due for revision on 2030-05-10. No later date is set.\n"


def test_state_option_and_missing_key(course: Course, capsys) -> None:
    course.unit("a", [])
    code, _, error = revision(course, capsys)
    assert code == 2
    assert "learner_state" in error and "--state" in error
    path = save(course, {"a": marked()}, "other/copy.json")
    code, printed, _ = revision(course, capsys, "--state", str(path))
    assert (code, "units/a" in printed) == (0, True)
    course.contract('[plan]\nlearner_state = "gone.json"\n')
    code, _, error = revision(course, capsys)
    assert code == 2
    assert "gone.json" in error


def test_moved_and_unknown_ids(course: Course, capsys) -> None:
    course.contract('[aliases]\n"units/old" = "units/a"\n')
    course.unit("a", [])
    path = save(course, {"old": marked(), "nowhere": marked()})
    _, printed, _ = revision(course, capsys, "--state", str(path))
    assert "units/a" in printed
    assert "Entries of the learner state with no unit in the project: units/nowhere" in printed
    path = save(course, {"old": marked(), "a": marked()})
    code, _, error = revision(course, capsys, "--state", str(path))
    assert code == 2
    assert "units/old" in error


def test_demonstrated_is_apart_from_status(course: Course, capsys) -> None:
    course.contract("")
    course.unit("a", [])
    course.unit("b", [])
    contract = study.load(course.root / "study.toml")
    found = course.found()
    current = digest.digest(found[0], found, digest.basis("unit", contract))
    attempt = {"task": "self-check", "result": "completed", "at": "2030-04-01T10:00:00Z", "digest": current}
    path = save(course, {"a": marked(attempts=[attempt]), "b": marked(attempts=[attempt])})
    rows = json.loads(revision(course, capsys, "--state", str(path), "--json")[1])["due"]
    assert [(row["state"], row["demonstrated"]) for row in rows] == [("draft", True), ("draft", False)]
    assert "days overdue: 0; demonstrated]" in revision(course, capsys, "--state", str(path))[1]


def test_changed_after_review_is_only_shown(course: Course) -> None:
    course.unit("a", [])
    graph = course.material().graph
    progress = learner.Progress({"units/a": held(1, TODAY)}, ())
    track = study.Track("", "learn")
    plan = revision_plan.plan(graph, track, {}, progress, TODAY)
    text = render.revision_text(plan, {"units/a": "changed-after-review"}, {}, render.words("en"))
    assert "   1. changed after review  units/a  [box 1; due 2030-05-10, days overdue: 0]" in text


def test_long_lists_and_words(course: Course, capsys) -> None:
    course.contract('[plan]\nlearner_state = "state.json"\n', language="ru")
    for number in range(25):
        course.unit(f"u{number:02}", [])
    save(course, {f"u{number:02}": marked() for number in range(25)})
    printed = revision(course, capsys)[1]
    assert printed.startswith("План повторения: все подтемы (цель learn), 2030-05-10\nК повторению: 25.\n")
    assert "и ещё 5; см. --json" in printed
    assert "[ящик 1; срок 2030-05-10, просрочено дней: 0]" in printed
    assert len(json.loads(revision(course, capsys, "--json")[1])["due"]) == 25


def test_nothing_written(course: Course, capsys) -> None:
    course.contract('[plan]\nlearner_state = "state.json"\n')
    course.unit("a", [])
    save(course, {"a": marked()})
    before = {path: path.read_bytes() for path in course.root.rglob("*") if path.is_file()}
    revision(course, capsys)
    assert {path: path.read_bytes() for path in course.root.rglob("*") if path.is_file()} == before


def test_study_flags_studied_units_only_with_a_state(course: Course, capsys) -> None:
    course.unit("a", ["b"])
    course.unit("b", [])
    plain = run(course, capsys, "plan", "study")[1]
    plain_json = run(course, capsys, "plan", "study", "--json")[1]
    path = save(course, {"a": marked(status="review"), "b": marked(), "nowhere": marked()})
    flagged = run(course, capsys, "plan", "study", "--state", str(path))[1]
    note = "Entries of the learner state with no unit in the project: units/nowhere\n"
    assert flagged == plain.replace("for units/a]", "for units/a; studied]") + note
    steps = json.loads(run(course, capsys, "plan", "study", "--json", "--state", str(path))[1])["steps"]
    assert [("studied" in step["flags"]) for step in steps] == [True, False]
    assert "studied" not in plain + plain_json
    assert "unknown_state_ids" not in plain_json
