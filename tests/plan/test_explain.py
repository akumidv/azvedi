"""R15.8 to R15.11: a plan explains its steps and what it cannot reach."""

from course import Course, entry, names

from azvedi import cli
from azvedi.contract import study
from azvedi.plan import render


def two_targets(course: Course) -> None:
    course.unit("base", [])
    course.unit("one", ["base"])
    course.unit("two", entries=entry("base") + entry("unwritten", role="developer"))


def test_shared_step_lists_targets(course: Course) -> None:
    two_targets(course)
    plan = course.plan("one", "two")
    assert names(plan) == ["base", "one", "two"]
    assert plan.steps[0].targets == ("units/one", "units/two")


def test_blocked_target_path_reported(course: Course, capsys) -> None:
    two_targets(course)
    course.contract('[plan.tracks.dev]\nrole = "developer"\ntargets = ["units/one", "units/two"]\n')
    plan = course.plan(track=study.Track("dev", "learn", "developer", targets=("units/one", "units/two")))
    assert names(plan) == ["base", "one"]
    assert plan.blocked[0].paths == (("gap", ("units/two", "units/unwritten")),)
    (blocker,) = plan.blockers
    assert (blocker.named_by, blocker.frees) == (("units/two",), ("units/two",))
    assert cli.main(["plan", "study", "--track", "dev", "--root", str(course.root)]) == 0
    printed = capsys.readouterr().out
    assert "units/two: units/two -> units/unwritten (not written)" in printed
    assert "write units/unwritten (named by units/two): makes available units/two" in printed


def test_proposed_cycle_plan_identical(course: Course) -> None:
    course.unit("base", [])
    course.unit("one", ["base"])
    course.unit("two", ["base"])
    before = course.plan("one", "two")
    course.unit("base", entries=entry("one", asserted_by="model-proposed"))
    after = course.plan("one", "two")
    assert (after.steps, after.blocked, after.blockers) == (before.steps, before.blocked, before.blockers)
    assert [proposal.unit for proposal in after.proposals] == ["units/base"]
    assert after.proposals[0].removed == ("units/base", "units/one", "units/two")


def test_verified_only_blocker_reported(course: Course) -> None:
    two_targets(course)
    plan = course.plan("one", "two", verified=("one", "two"), verified_only=True)
    assert names(plan) == []
    assert [blocked.target for blocked in plan.blocked] == ["units/one", "units/two"]
    (blocker,) = plan.blockers
    assert (blocker.kind, blocker.units) == ("unverified", ("units/base",))
    assert blocker.frees == ("units/one", "units/two")
    text = render.study_text(plan, {}, {}, render.words("en"))
    assert "verify units/base: makes available units/one, units/two" in text


def test_long_lists_are_cut_in_text_only(course: Course) -> None:
    for number in range(30):
        course.unit(f"u{number:02}", [f"gap{number:02}"])
    plan = course.plan()
    text = render.study_text(plan, {}, {}, render.words("en"))
    assert text.count("and 10 more; see --json") == 2
    assert len(render.study_json(plan, {}, {}).split('"target":')) == 31
