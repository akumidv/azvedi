"""R17: `plan by-date`."""

import datetime
import json
from pathlib import Path

import pytest
from course import Course

from azvedi import cli

TODAY = datetime.date(2030, 5, 10)


def contract(course: Course, *, study: int | None = 60, revision: int | None = None, extra: str = "") -> None:
    """The contract with the default times; `extra` goes on under `[plan]`."""
    text = f"[plan]\n{extra}\n"
    times = [f"{name} = {value}" for name, value in (("study", study), ("revision", revision)) if value]
    course.contract(text + ("[plan.effort]\n" + "\n".join(times) + "\n" if times else ""))


def run(course: Course, capsys, *words: str, weeks: int = 4, days: int = 0, hours: str = "1") -> tuple[int, str, str]:
    by = TODAY + datetime.timedelta(weeks=weeks, days=days)
    arguments = ["plan", "by-date", "--date", str(TODAY), "--by", str(by), *(["--hours", hours] if hours else [])]
    code = cli.main([*arguments, *words, "--root", str(course.root)])
    printed = capsys.readouterr()
    return code, printed.out, printed.err


def planned(course: Course, capsys, *words: str, **time: object) -> dict:
    code, printed, error = run(course, capsys, "--json", *words, **time)
    assert (code, error) == (0, "")
    return json.loads(printed)


def outcomes(*names: str) -> list[str]:
    return [word for name in names for word in ("--outcome", f"units/{name}")]


def units(document: dict) -> list[list[tuple[str, int | None]]]:
    """The new units of each week with their minutes, by short name."""
    return [
        [(row["unit"].removeprefix("units/"), row["minutes"]) for row in week["units"]] for week in document["weeks"]
    ]


def scheduled(document: dict) -> list[str]:
    return list(dict.fromkeys(name for week in units(document) for name, _ in week))


def progress(course: Course, **entries: tuple[str, str | None]) -> None:
    """Write `state.json`; each entry is (status, due date)."""
    listed = {
        f"units/{name}": {"status": status, "box": 1, "at": "2030-04-01T10:00:00Z", "due": due}
        for name, (status, due) in entries.items()
    }
    course.write("state.json", json.dumps({"version": 2, "units": listed}))


def test_fits_budget(course: Course, capsys) -> None:
    contract(course)
    course.unit("a", [])
    course.unit("b", ["a"])
    document = planned(course, capsys, *outcomes("b"))
    assert (document["fits"], document["covered"], document["uncovered"]) == (True, ["units/b"], [])
    assert units(document) == [[("a", 60)], [("b", 60)], [], []]
    assert document["needed_minutes"] == {"study": 120, "revision": 0}
    assert document["available_minutes"] == 240
    text = run(course, capsys, *outcomes("b"))[1]
    assert "Fits by 2030-06-07: targets 1 of 1; hours needed: 2.0, available: 4.0." in text
    assert "Week 2, 2030-05-17 to 2030-05-23: 60 of 60 min, revisions: 1\n    units/b \N{EM DASH} Title of b" in text


def test_partial_plan_prerequisite_closed(course: Course, capsys) -> None:
    contract(course)
    for name, needs in (("a", []), ("c", []), ("b", ["c"]), ("d", [])):
        course.unit(name, needs)
    document = planned(course, capsys, *outcomes("a", "b", "d"), weeks=2)
    assert document["covered"] == ["units/a", "units/d"]
    assert [(row["target"], row["reason"]) for row in document["uncovered"]] == [("units/b", "insufficient-hours")]
    assert scheduled(document) == ["a", "d"]
    document = planned(course, capsys, *outcomes("b", "a", "d"), weeks=2)
    assert (document["covered"], scheduled(document)) == (["units/b"], ["c", "b"])
    text = run(course, capsys, *outcomes("b", "a", "d"), weeks=2)[1]
    assert "Does not fit by 2030-05-24: targets 1 of 3; hours needed: at least 4.0, available: 2.0." in text
    assert "Targets not covered:\n  units/a: not enough hours\n  units/d: not enough hours" in text


def test_missing_material_and_circle(course: Course, capsys) -> None:
    contract(course)
    course.unit("a", ["gone"])
    course.unit("b", [])
    document = planned(course, capsys, *outcomes("a", "b"))
    assert document["uncovered"] == [
        {"target": "units/a", "reason": "missing-material", "path": ["units/a", "units/gone"]}
    ]
    assert document["covered"] == ["units/b"]
    course.unit("c", ["d"])
    course.unit("d", ["c"])
    code, printed, _ = run(course, capsys, *outcomes("c", "b"))
    assert code == 1
    assert "units/c: missing material (" in printed


def test_unknown_effort_reported(course: Course, capsys) -> None:
    contract(course, study=None)
    course.unit("a", [], entries="effort_minutes = 30\n")
    course.unit("b", ["a"])
    document = planned(course, capsys, *outcomes("b"))
    assert units(document)[0] == [("a", 30), ("b", None)]
    assert (document["unknown_effort"], document["lower_bound"]) == (["units/b"], True)
    text = run(course, capsys, *outcomes("b"))[1]
    assert "    units/b \N{EM DASH} Title of b: time unknown" in text
    assert "Units of unknown effort, no time counted: 1\n  units/b" in text
    assert "The hours of this plan are a lower bound." in text
    assert "revisions are counted without minutes" in text


def test_effort_skeleton_then_kind_default(course: Course, capsys) -> None:
    course.unit("a", [], entries="effort_minutes = 40\n")
    course.unit("b", [])
    contract(course, study=30)
    document = planned(course, capsys, *outcomes("a", "b"), hours="2")
    assert units(document)[0] == [("a", 40), ("b", 30)]
    assert (document["units_on_default_time"], document["unknown_effort"]) == (1, [])
    contract(course, study=None)
    document = planned(course, capsys, *outcomes("a", "b"), hours="2")
    assert units(document)[0] == [("a", 40), ("b", None)]
    assert (document["units_on_default_time"], document["unknown_effort"]) == (0, ["units/b"])


def test_shared_prerequisite_budgeted_once(course: Course, capsys) -> None:
    contract(course)
    course.unit("f", [])
    course.unit("a", ["f"])
    course.unit("b", ["f"])
    document = planned(course, capsys, *outcomes("a", "b"), weeks=3)
    assert document["covered"] == ["units/a", "units/b"]
    assert document["needed_minutes"]["study"] == 180
    assert scheduled(document) == ["f", "a", "b"]


def test_feasibility_reports_longest_chain(course: Course, capsys) -> None:
    contract(course)
    for name, needs in (("a", []), ("b", ["a"]), ("c", ["b"]), ("d", ["c"]), ("e", [])):
        course.unit(name, needs)
    document = planned(course, capsys, *outcomes("d", "e"), weeks=5)
    chain = ["units/a", "units/b", "units/c", "units/d"]
    assert document["longest_chain"] == {"units": chain, "minutes": 240, "unknown": 0}
    text = run(course, capsys, *outcomes("d", "e"), weeks=5)[1]
    assert "  1. units/a\n  2. units/b\n  3. units/c\n  4. units/d\n" in text
    assert "Weeks it takes at the weekly hours: 4.0; weeks left: 5.0; units of unknown effort in it: 0." in text
    progress(course, a=("ready", None), b=("review", None))
    document = planned(course, capsys, *outcomes("d"), "--state", str(course.root / "state.json"), weeks=5)
    assert document["longest_chain"]["units"] == ["units/c", "units/d"]


def test_chain_exceeds_deadline_infeasible(course: Course, capsys) -> None:
    contract(course)
    previous: list[str] = []
    for name in "abcdef":
        course.unit(name, previous)
        previous = [name]
    course.unit("g", [])
    document = planned(course, capsys, *outcomes("f", "g"), weeks=4)
    assert document["uncovered"] == [
        {"target": "units/f", "reason": "chain-too-long", "path": [f"units/{name}" for name in "abcdef"]}
    ]
    assert (document["covered"], scheduled(document)) == (["units/g"], ["g", "a", "b", "c"])
    assert "units/f: its chain is longer than the time left (units/a -> " in run(course, capsys, *outcomes("f", "g"))[1]


def test_revisions_take_time_before_new_units(course: Course, capsys) -> None:
    contract(course, revision=15, extra='learner_state = "state.json"')
    for name in "abc":
        course.unit(name, [])
    progress(course, a=("ready", "2030-05-12"), b=("review", "2030-05-14"))
    document = planned(course, capsys, weeks=1)
    assert units(document) == [[("c", 30)]]
    assert document["covered"] == ["units/a", "units/b"]
    assert [row["reason"] for row in document["uncovered"]] == ["insufficient-hours"]
    assert document["weeks"][0]["used_minutes"] == 60
    assert document["weeks"][0]["revisions"] == 2
    document = planned(course, capsys, weeks=2)
    assert units(document) == [[("c", 30)], [("c", 30)]]
    assert [week["used_minutes"] for week in document["weeks"]] == [60, 60]


def test_revisions_of_units_learned_in_this_plan(course: Course, capsys) -> None:
    contract(course, revision=10)
    course.unit("a", [])
    document = planned(course, capsys, weeks=6)
    # Learned by 05-16: due 05-19, then 7 days later, then 14, then 30, which passes the deadline.
    assert [week["revisions"] for week in document["weeks"]] == [0, 1, 1, 0, 1, 0]
    assert document["needed_minutes"] == {"study": 60, "revision": 30}
    text = run(course, capsys, weeks=6)[1]
    assert "Week 4, 2030-05-31 to 2030-06-06: nothing planned." in text
    assert "Each revision is assumed to be done on its date and completed." in text


def test_overdue_revisions_come_first_and_carry_over(course: Course, capsys) -> None:
    contract(course, revision=40, extra='learner_state = "state.json"')
    for name in "abc":
        course.unit(name, [])
    progress(course, a=("ready", "2030-01-01"), b=("ready", "2030-02-01"))
    document = planned(course, capsys, weeks=3)
    # Week 1 pays a and half of b, week 2 the rest of b and a again; week 3 has 20 minutes left, too few for c.
    assert [(week["used_minutes"], week["revisions"]) for week in document["weeks"]] == [(60, 1), (60, 2), (60, 1)]
    assert units(document) == [[], [], [("c", 20)]]
    assert [row["target"] for row in document["uncovered"]] == ["units/c"]
    assert document["unpaid_revisions"] == 0


def test_revisions_that_do_not_fit_are_counted(course: Course, capsys) -> None:
    contract(course, revision=90, extra='learner_state = "state.json"')
    course.unit("a", [])
    progress(course, a=("ready", "2030-05-01"))
    document = planned(course, capsys, weeks=1)
    assert (document["unpaid_revisions"], document["fits"], document["covered"]) == (1, False, ["units/a"])
    assert "Revisions left unpaid at the deadline: 1." in run(course, capsys, weeks=1)[1]


def test_a_unit_over_two_weeks_and_a_short_last_week(course: Course, capsys) -> None:
    contract(course, study=80)
    course.unit("a", [])
    course.unit("b", [])
    document = planned(course, capsys, weeks=2, days=3, hours="1")
    assert [week["available_minutes"] for week in document["weeks"]] == [60, 60, 25]
    assert (document["weeks"][-1]["start"], document["weeks"][-1]["end"]) == ("2030-05-24", "2030-05-26")
    assert document["covered"] == ["units/a"]
    assert units(document) == [[("a", 60)], [("a", 20), ("b", 40)], [("b", 25)]]
    assert [row["continued"] for week in document["weeks"] for row in week["units"]] == [False, True, False, True]
    assert "units/a \N{EM DASH} Title of a: 20 min, continued" in run(course, capsys, weeks=2, days=3)[1]


def test_practice_line_counts_practice_units(course: Course, capsys) -> None:
    contract(course)
    for name in "abc":
        course.unit(name, [])
    for name in "ab":
        course.write(f"units/{name}/README.md", f"# Title of {name}\n\n## Practice\n\nDo it.\n")
    document = planned(course, capsys)
    assert document["practice_units"] == ["units/a", "units/b"]
    text = run(course, capsys)[1]
    assert "Units of the track with a practice part: 2; no time is counted for practice." in text


def test_hours_of_the_call_replace_the_contract(course: Course, capsys) -> None:
    contract(course, extra="hours_per_week = 2.5")
    course.unit("a", [])
    assert planned(course, capsys, hours="")["weekly_minutes"] == 150
    assert planned(course, capsys, hours="1")["weekly_minutes"] == 60


@pytest.mark.parametrize(
    ("words", "time", "message"),
    [
        ((), {"hours": ""}, "--hours"),
        ((), {"hours": ""}, "hours_per_week"),
        ((), {"hours": "0"}, "larger than 0"),
        ((), {"hours": "nan"}, "larger than 0"),
        ((), {"weeks": 0}, "after the planning date"),
        ((), {"weeks": -1}, "after the planning date"),
        (("--track", "nobody"), {}, "no track"),
        (("--state", "gone.json"), {}, "no learner state file"),
    ],
)
def test_input_errors(course: Course, capsys, words: tuple, time: dict, message: str) -> None:
    contract(course)
    course.unit("a", [])
    code, _, error = run(course, capsys, *words, **time)
    assert (code, message in error) == (2, True)


@pytest.mark.parametrize("extra", ["hours_per_week = 0", "[plan.effort]\nstudy = 0", "[plan.effort]\nother = 1"])
def test_wrong_times_in_the_contract(course: Course, capsys, extra: str) -> None:
    course.contract(f"[plan]\n{extra}\n")
    code, _, error = run(course, capsys)
    assert (code, "plan." in error) == (2, True)


def test_both_languages_and_no_state(course: Course, capsys) -> None:
    contract(course)
    course.unit("a", [])
    text = run(course, capsys)[1]
    assert "By-date plan: every unit (goal learn), 2030-05-10" in text
    assert "No learner state: nothing counts as studied." in text
    course.contract("[plan]\n[plan.effort]\nstudy = 60\n", language="ru")
    text = run(course, capsys, weeks=20)[1]
    assert "План к дате: все подтемы (цель learn), 2030-05-10" in text
    assert "Укладывается к 2030-09-27: целей 1 из 1" in text
    assert "Файла прогресса нет" in text
    assert "Недели " in text


def marks(document: dict) -> dict[str, str]:
    """The target each scheduled unit was added for, by short names; empty for a unit of a covered target."""
    return {
        row["unit"].removeprefix("units/"): row["added_for"].removeprefix("units/")
        for week in document["weeks"]
        for row in week["units"]
    }


def test_time_left_is_filled(course: Course, capsys) -> None:
    contract(course)
    course.unit("a", [])
    course.unit("f", [])
    course.unit("b", ["f"])
    course.unit("c", ["f"])
    for name in "de":
        course.unit(name, ["b"])
    words = outcomes("a", "d", "c", "e")
    document = planned(course, capsys, *words, weeks=3)
    assert document["covered"] == ["units/a", "units/c"]
    assert [row["target"] for row in document["uncovered"]] == ["units/d", "units/e"]
    assert units(document) == [[("a", 60)], [("f", 60)], [("c", 60)]]
    assert set(marks(document).values()) == {""}
    document = planned(course, capsys, *words, weeks=5)
    assert document["covered"] == ["units/a", "units/d", "units/c"]
    assert [row["reason"] for row in document["uncovered"]] == ["insufficient-hours"]
    assert scheduled(document) == ["a", "f", "b", "c", "d"]
    document = planned(course, capsys, *outcomes("d", "e"), weeks=2)
    assert (document["covered"], scheduled(document)) == ([], ["f", "b"])
    assert marks(document) == {"f": "d", "b": "d"}
    assert (document["needed_minutes"]["study"], document["units_on_default_time"]) == (240, 2)
    text = run(course, capsys, *outcomes("d", "e"), weeks=2)[1]
    assert "    units/f \N{EM DASH} Title of f: 60 min, ahead\n" in text
    assert "ahead: taken in the time left, for a target the plan does not reach by the deadline." in text
    course.contract("[plan]\n[plan.effort]\nstudy = 60\n", language="ru")
    text = run(course, capsys, *outcomes("d", "e"), weeks=2)[1]
    assert "60 мин, задел\n" in text
    assert "задел — взято в свободное время" in text


def test_filling_keeps_the_weeks_of_covered_targets(course: Course, capsys) -> None:
    contract(course, study=90, revision=10)
    for name, needs in (("a", []), ("b", []), ("c", ["b"]), ("d", ["c"]), ("e", [])):
        course.unit(name, needs)
    alone = planned(course, capsys, *outcomes("a", "e"), weeks=6)
    filled = planned(course, capsys, *outcomes("a", "d", "e"), weeks=6)
    assert filled["covered"] == ["units/a", "units/e"]
    kept = [[(name, minutes) for name, minutes in week if name in ("a", "e")] for week in units(filled)]
    assert kept == units(alone)
    assert scheduled(filled) == ["a", "e", "b", "c"]
    assert marks(filled) == {"a": "", "e": "", "b": "d", "c": "d"}
    assert filled["unpaid_revisions"] == 0


def test_added_unit_never_leaves_a_revision_unpaid(course: Course, capsys) -> None:
    contract(course, revision=40)
    course.unit("x", [])
    course.unit("y", [], entries="effort_minutes = 20\n")
    course.unit("z", ["y"])
    course.unit("w", [])
    document = planned(course, capsys, *outcomes("x", "y", "z", "w"), weeks=3)
    # y would be finished in week 2 and its revision would not fit beside the one of x; z needs y.
    assert document["covered"] == ["units/x"]
    assert units(document) == [[("x", 60)], [("w", 20)], [("w", 20)]]
    assert (document["unpaid_revisions"], [week["revisions"] for week in document["weeks"]]) == (0, [0, 1, 1])


def test_only_missing_material_has_its_own_heading(course: Course, capsys) -> None:
    contract(course)
    course.unit("f", [])
    course.unit("a", ["f", "gone"])
    course.unit("b", [])
    document = planned(course, capsys, *outcomes("a", "b"))
    assert (document["fits"], scheduled(document), marks(document)) == (False, ["b"], {"b": ""})
    text = run(course, capsys, *outcomes("a", "b"))[1]
    heading = "Everything written fits by 2030-06-07: targets 1 of 2, without material yet: 1; hours needed: at least"
    assert heading in text
    assert "ahead" not in text
    assert "Does not fit by" in run(course, capsys, *outcomes("a", "b"), weeks=1, hours="0.5")[1]
    course.contract("[plan]\n[plan.effort]\nstudy = 60\n", language="ru")
    assert "Всё написанное укладывается к 2030-06-07" in run(course, capsys, *outcomes("a", "b"))[1]


def test_long_lists_are_cut_in_text_only(course: Course, capsys) -> None:
    contract(course)
    for number in range(30):
        course.unit(f"u{number:02}", [])
    document = planned(course, capsys, weeks=1)
    assert len(document["uncovered"]) == 29
    assert "  and 9 more; see --json" in run(course, capsys, weeks=1)[1]


def test_nothing_written(course: Course, capsys) -> None:
    contract(course, extra='learner_state = "state.json"')
    course.unit("a", [])
    progress(course, a=("ready", "2030-05-01"))

    def files() -> dict[Path, bytes]:
        return {path: path.read_bytes() for path in course.root.rglob("*") if path.is_file()}

    before = files()
    assert run(course, capsys)[0] == 0
    assert run(course, capsys, "--json")[0] == 0
    assert files() == before
