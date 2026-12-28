"""R14 and R15: the study plan."""

import json

from course import Course, entry, names

from azvedi import cli
from azvedi.contract import study

TRACKS = """[plan]
default_track = "dev"

[plan.tracks.dev]
role = "developer"
targets = ["units/a"]

[plan.tracks.other]
targets = ["units/a"]
"""


def run(course: Course, capsys, *words: str) -> tuple[int, str, str]:
    code = cli.main([*words, "--root", str(course.root)])
    printed = capsys.readouterr()
    return code, printed.out, printed.err


def test_unreviewed_ordering_flagged(course: Course) -> None:
    course.unit("a", ["b"])
    course.unit("b", [])
    course.unit("c", ["b"])
    flags = {step.unit: step.flags for step in course.plan("a", "c", verified=("c",)).steps}
    assert flags == {"units/b": (), "units/a": ("unreviewed-ordering",), "units/c": ()}


def test_proposals_listed_not_ordered(course: Course, capsys) -> None:
    course.unit("a", [])
    course.unit("b", entries=entry("a", asserted_by="model-proposed") + entry("z", asserted_by="model-proposed"))
    course.unit("z", [])
    plan = course.plan("b")
    assert names(plan) == ["b"]
    first, second = plan.proposals
    assert (first.needs, first.added, first.removed, first.moved) == ("units/a", ("units/a",), (), ())
    assert second.needs == "units/z"
    _, printed, _ = run(course, capsys, "plan", "study", "--outcome", "units/b")
    assert "units/b would need units/a\n    adds units/a" in printed


def test_a_proposal_reports_what_moves_and_what_it_blocks(course: Course) -> None:
    course.unit("a", [])
    course.unit("b", entries=entry("c", asserted_by="model-proposed"))
    course.unit("c", [])
    course.unit("d", entries=entry("gone", asserted_by="model-proposed"))
    moved, blocking = course.plan("b", "c", "d").proposals
    assert moved.moved in ((("units/b", 1, 2),), (("units/c", 2, 1),))
    assert blocking.removed == ("units/d",)


def test_plan_reproducible(course: Course, capsys) -> None:
    for name in ("d", "c", "b"):
        course.unit(name, [])
    course.unit("a", ["b", "c", "d"])
    first = run(course, capsys, "plan", "study", "--json")
    assert run(course, capsys, "plan", "study", "--json") == first
    document = json.loads(first[1])
    assert (document["schema"], document["plan"]) == (1, "study")
    assert [step["unit"] for step in document["steps"]] == ["units/b", "units/c", "units/d", "units/a"]
    assert document["steps"][0]["targets"] == ["units/a", "units/b"]
    assert document["unreviewed_ordering"] == ["units/a"]


def test_conditional_edge_inactive(course: Course) -> None:
    course.unit("a", entries=entry("b", role="developer"))
    course.unit("b", [])
    for role, steps in (("developer", ["b", "a"]), ("analyst", ["a"]), ("", ["a"])):
        assert names(course.plan(track=study.Track("t", "learn", role, targets=("units/a",)))) == steps


def test_default_track_selected(course: Course, capsys) -> None:
    course.contract(TRACKS)
    course.unit("a", entries=entry("b", role="developer"))
    course.unit("b", [])
    course.unit("c", [])
    assert names(course.plan()) == ["b", "a"]
    _, printed, _ = run(course, capsys, "plan", "study")
    assert printed.startswith("Study plan: track dev (goal learn, role developer)\n")
    _, printed, _ = run(course, capsys, "plan", "study", "--track", "other", "--json")
    assert [step["unit"] for step in json.loads(printed)["steps"]] == ["units/a"]


def test_no_route_skips_route_step(course: Course) -> None:
    for name in ("a", "b", "c"):
        course.unit(name, [])
    assert names(course.plan("c", "b", "a")) == ["a", "b", "c"]
    assert names(course.plan("c", "b", "a", verified=("c",))) == ["c", "a", "b"]


def test_undeclared_track_fails(course: Course, capsys) -> None:
    course.contract(TRACKS)
    for words in (("plan", "study"), ("plan", "author")):
        code, _, error = run(course, capsys, *words, "--track", "nobody")
        assert code == 2
        assert "'nobody'" in error
    course.contract('[plan]\ndefault_track = "nobody"\n')
    code, _, error = run(course, capsys, "status")
    assert code == 2
    assert "plan.default_track" in error


def test_folder_target(course: Course) -> None:
    for name in ("f/one", "f/two", "single", "elsewhere"):
        course.unit(name, [])
    plan = course.plan("f", "single", "empty")
    assert names(plan) == ["f/one", "f/two", "single"]
    assert plan.targets == ("units/f/one", "units/f/two", "units/single", "units/empty")
    assert [(blocker.kind, blocker.units) for blocker in plan.blockers] == [("gap", ("units/empty",))]
    assert not plan.is_blocked_by_circle


def test_no_track_covers_every_unit(course: Course) -> None:
    course.unit("a", [])
    course.unit("b", [])
    assert names(course.plan()) == ["a", "b"]
    course.contract('[plan]\ndefault_track = "t"\n[plan.tracks.t]\nrole = "r"\n')
    assert names(course.plan()) == ["a", "b"]


def test_route_place_is_inherited(course: Course) -> None:
    course.unit("r1", ["p"])
    course.unit("r2", [])
    course.unit("p", [])
    course.unit("a", [])
    track = study.Track("t", "learn", route=("units/r1", "units/r2", "units/unwritten"))
    plan = course.plan(track=track)
    assert names(plan) == ["p", "r1", "r2", "a"]
    assert plan.route_conflicts == ()
    assert plan.route_gaps == ("units/unwritten",)


def test_route_turned_round_is_reported(course: Course) -> None:
    course.unit("basics/x", [])
    course.unit("later/y", ["basics/x"])
    track = study.Track("t", "learn", route=("units/later", "units/basics"))
    plan = course.plan(track=track)
    assert names(plan) == ["basics/x", "later/y"]
    (conflict,) = plan.route_conflicts
    assert (conflict.first, conflict.second) == ("units/later", "units/basics")
    assert (conflict.unit, conflict.later) == ("units/later/y", "units/basics/x")


def test_words_of_the_material_language(course: Course, capsys) -> None:
    course.contract('[markers]\nstatus = ["**Status:**"]\n', language="ru")
    course.unit("a", [])
    _, printed, _ = run(course, capsys, "plan", "study")
    assert printed.startswith("План обучения: все подтемы")
    course.contract('[markers]\nstatus = ["**Status:**"]\n', language="de")
    _, printed, _ = run(course, capsys, "plan", "study")
    assert printed.startswith("Study plan: every unit")


def test_empty_project(course: Course, capsys) -> None:
    for words in (("plan", "study"), ("plan", "author")):
        code, printed, error = run(course, capsys, *words)
        assert (code, error) == (0, "")
        assert "Targets: 0" in printed
