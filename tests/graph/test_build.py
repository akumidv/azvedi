"""R14: gaps, the three declaration states and circles."""

from course import Course, entry, names

from azvedi import cli
from azvedi.contract import study
from azvedi.graph import order


def nodes(course: Course) -> set[tuple[str, str, str]]:
    return {(node.id, node.kind, node.state) for node in course.material().graph.nodes}


def test_unknown_distinct_from_gap(course: Course) -> None:
    course.unit("a")
    course.unit("b", ["missing"])
    assert nodes(course) == {
        ("units/a", "unit", "unknown"),
        ("units/b", "unit", "declared"),
        ("units/missing", "gap", "missing"),
    }


def test_a_section_or_theme_as_prerequisite_is_a_gap(course: Course) -> None:
    course.contract(
        '[[units]]\nkind = "unit"\narticles = ["units/*/README.md"]\n'
        '[[units]]\nkind = "section"\narticles = ["sections/*/README.md"]\n'
        '[[units]]\nkind = "theme"\narticles = ["themes/*/SUMMARY.md"]\n'
    )
    course.write("sections/s/README.md", "# S\n")
    course.write("themes/t/SUMMARY.md", "# T\n")
    course.unit("a", entries="")
    course.write(
        "units/a/README.toml",
        '[plan]\nschema = 1\noutcome = "o"\nexample = "e"\nself_check = "s"\n'
        'prerequisites = ["sections/s", "themes/t"]\n',
    )
    assert {("sections/s", "gap", "section"), ("themes/t", "gap", "theme")} <= nodes(course)


def test_three_declaration_states(course: Course) -> None:
    course.unit("a", part="none")
    course.unit("b")
    course.unit("c", ["missing"])
    course.unit("d", [])
    assert {(node, state) for node, _, state in nodes(course)} == {
        ("units/a", "nothing"),
        ("units/b", "unknown"),
        ("units/c", "declared"),
        ("units/d", "nothing"),
        ("units/missing", "missing"),
    }
    plan = course.plan("a", "b", "c")
    assert names(plan) == ["a", "b"]
    assert [step.unit for step in plan.steps if "unknown-prerequisites" in step.flags] == ["units/b"]
    assert [blocked.target for blocked in plan.blocked] == ["units/c"]


def test_hard_cycle_scoped_error(course: Course, capsys) -> None:
    course.unit("a", ["b"])
    course.unit("b", ["a"])
    course.unit("c", ["a"])
    course.unit("free", [])
    plan = course.plan("c", "free")
    assert names(plan) == ["free"]
    assert plan.blocked[0].paths == (("cycle", ("units/c", "units/a", "units/b", "units/a")),)
    assert plan.is_blocked_by_circle
    root = ["--root", str(course.root)]
    assert cli.main(["plan", "study", "--outcome", "units/c", *root]) == 1
    assert "units/a -> units/b -> units/a" in capsys.readouterr().out
    assert cli.main(["plan", "study", "--outcome", "units/free", *root]) == 0
    assert "Circles" not in capsys.readouterr().out


def test_a_unit_that_needs_itself_is_a_circle(course: Course) -> None:
    course.unit("a", ["a"])
    assert course.plan("a").blocked[0].paths == (("cycle", ("units/a", "units/a")),)


def test_proposed_edge_outside_cycle_detection(course: Course) -> None:
    course.unit("a", ["b"])
    course.unit("b", entries=entry("a", asserted_by="model-proposed"))
    plan = course.plan("a")
    assert names(plan) == ["b", "a"]
    assert not plan.blocked
    assert [(proposal.unit, proposal.needs) for proposal in plan.proposals] == [("units/b", "units/a")]


def test_acknowledged_edge_in_cycle_detection(course: Course) -> None:
    course.unit("a", ["b"])
    course.unit("b", entries=entry("a"))
    plan = course.plan("a")
    assert plan.blocked[0].paths[0][0] == "cycle"
    assert not plan.proposals


def test_cycle_in_other_branch_filtered(course: Course) -> None:
    course.unit("a", entries=entry("b", branch="b"))
    course.unit("b", entries=entry("a", branch="b"))

    def on(branch: str):
        return course.plan(track=study.Track("t", "learn", branch=branch, targets=("units/a",)))

    assert (names(on("a")), on("a").circles) == (["a"], ())
    assert on("b").blocked[0].paths[0][0] == "cycle"


def test_text_circle_named_not_refused(course: Course, capsys) -> None:
    course.unit("a", part="[b](../b/)")
    course.unit("b", part="[a](../a/)")
    course.unit("c", ["a"])
    plan = course.plan("c")
    assert names(plan) == ["a", "b", "c"]
    assert [(circle.kind, circle.units) for circle in plan.circles] == [("text", ("units/a", "units/b"))]
    assert cli.main(["plan", "study", "--outcome", "units/c", "--root", str(course.root)]) == 0
    assert "links of the text go round among units/a, units/b" in capsys.readouterr().out


def test_a_circle_stands_whole_before_what_needs_it(course: Course) -> None:
    course.unit("p")
    course.unit("m", part="[z](../z/)")
    course.unit("z", part="[m](../m/), [p](../p/)")
    course.unit("t", ["m"])
    course.unit("u")
    plan = course.plan("t", "u")
    assert names(plan) == ["p", "m", "z", "t", "u"]


def test_a_required_circle_left_inside_a_text_circle(course: Course) -> None:
    course.unit("a", ["b"])
    course.unit("b", entries=entry("a") + entry("c"))
    course.unit("c", part="[a](../a/)")
    plan = course.plan("c")
    assert [circle.kind for circle in plan.circles] == ["text", "required"]
    assert plan.is_blocked_by_circle


def test_circles_of_a_long_chain_and_of_nothing() -> None:
    chain = {f"{number:05}": {f"{number + 1:05}"} for number in range(1500)}
    assert order.circles(chain) == ()
    assert order.circles({}) == ()
    assert order.circles({"b": {"a"}, "a": {"b"}, "d": {"c"}, "c": {"d"}}) == (("a", "b"), ("c", "d"))
