"""R14: what a unit declares, from its plan or from the links of its text."""

from course import Course, entry, names

from azvedi import cli
from azvedi.contract import study

PART = """[b](../b/README.md), [the folder](../c/), [a file](../d/code.py),
[a section](../../sections/s/README.md), [its folder](../../sections/s), [outside](https://example.org/x),
[itself](README.md), [an anchor](#title), [nothing](../missing/README.md), `[code](../e/README.md)`."""


def edges(course: Course) -> set[tuple[str, str, str]]:
    return {(e.unit, e.needs, e.need) for e in course.material().graph.edges}


def test_text_links(course: Course) -> None:
    course.contract(
        '[[units]]\nkind = "unit"\narticles = ["units/*/README.md"]\n'
        '[[units]]\nkind = "section"\narticles = ["sections/*/README.md"]\n'
    )
    course.write("sections/s/README.md", "# Section\n")
    for name in ("b", "c", "d", "e"):
        course.unit(name, [])
    course.unit("a", part=PART)
    course.write("units/a/README.md", course.root.joinpath("units/a/README.md").read_text() + "\n[e](../e/)\n")
    graph = course.material().graph
    assert edges(course) == {("units/a", f"units/{name}", "text") for name in ("b", "c", "d")}
    assert [(note.unit, note.page) for note in graph.notes] == [("units/a", "sections/s")]

    course.unit("a", ["e"], part=PART)  # with a plan the part is not read
    assert edges(course) == {("units/a", "units/e", "required")}
    assert course.material().graph.notes == ()


def test_link_through_an_alias_and_in_cyrillic(course: Course) -> None:
    course.contract('[aliases]\n"units/old" = "units/вода"\n')
    course.unit("вода", [])
    course.unit("a", part="[old](../old/README.md), [again](<../%D0%B2%D0%BE%D0%B4%D0%B0/README.md#x>)")
    assert edges(course) == {("units/a", "units/вода", "text")}


def test_a_heading_part_is_read_to_its_end(course: Course) -> None:
    course.contract('[markers]\nprerequisites = ["## Before"]\n')
    course.unit("b", [])
    course.unit("c", [])
    course.unit("a")
    course.write("units/a/README.md", "# A\n\n## Before\n\nRead [b](../b/).\n\n## Next\n\n[c](../c/)\n")
    assert edges(course) == {("units/a", "units/b", "text")}


def test_word_for_none(course: Course) -> None:
    course.unit("b", [])
    for name, part in (
        ("plain", "none"),
        ("linked", "None, see [b](../b/)."),
        ("longer", "nonetheless"),
        ("empty", ""),
    ):
        course.unit(name, part=part)
    states = {node.id.removeprefix("units/"): node.state for node in course.material().graph.nodes}
    assert states == {"b": "nothing", "plain": "nothing", "linked": "nothing", "longer": "unknown", "empty": "unknown"}
    assert edges(course) == set()


def test_no_word_for_none(course: Course) -> None:
    course.contract('[labels]\nnone = ""\n')
    course.unit("a", part="none")
    assert course.material().graph.nodes[0].state == "unknown"


def test_entries(course: Course) -> None:
    for name in ("helpful", "dev", "exam", "both"):
        course.unit(name, [])
    course.unit(
        "z",
        entries=entry("helpful", "helpful")
        + entry("dev", role="developer")
        + entry("exam", goal="exam")
        + entry("both", role="developer", branch="x"),
    )

    def planned(**conditions: str) -> list[str]:
        track = study.Track("t", conditions.pop("goal", "learn"), targets=("units/z",), **conditions)
        return names(course.plan(track=track))

    assert planned() == ["z"]  # a helpful unit is added by nothing
    assert planned(role="developer") == ["dev", "z"]
    assert planned(goal="exam", branch="x") == ["exam", "z"]
    assert planned(role="developer", branch="x") == ["both", "dev", "z"]
    track = study.Track("t", "learn", targets=("units/z", "units/helpful"), route=("units/z", "units/helpful"))
    assert names(course.plan(track=track)) == ["helpful", "z"]  # but it breaks ties, before the route


def test_named_twice(course: Course, capsys) -> None:
    course.unit("b", [])
    for plan in (("b", entry("b", "helpful")), (None, entry("b", role="r") + entry("b", "helpful", role="r"))):
        needs = [plan[0]] if plan[0] else []
        course.unit("a", needs, entries=plan[1])
        for words in (["graph"], ["plan", "study"], ["plan", "author"]):
            assert cli.main([*words, "--root", str(course.root)]) == 2
            printed = capsys.readouterr().err
            assert "units/a/README.toml" in printed
            assert "'units/b'" in printed
        assert cli.main(["check", "units/a", "--root", str(course.root)]) == 1
        assert "ERROR units/a/README.toml: prerequisite 'units/b' is named twice" in capsys.readouterr().out
    course.unit("a", entries=entry("b", role="r") + entry("b", "helpful", role="s"))
    assert cli.main(["graph", "--root", str(course.root)]) == 0
