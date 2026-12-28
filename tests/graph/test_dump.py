"""R14.10: the dump of the graph."""

from course import Course, entry

from azvedi import cli
from azvedi.contract import study, units
from azvedi.graph import declarations, dump


def test_dump_byte_stable(course: Course) -> None:
    course.unit("a", ["b", "missing"])
    course.unit("b", entries=entry("c", "helpful", role="developer"))
    course.unit("c", part="[a](../a/)")
    course.unit("вода", [])
    contract = study.load(course.root / "study.toml")
    found = units.discover(course.root, contract)
    first = dump.lines(declarations.read(course.root, contract, found).graph)
    assert dump.lines(declarations.read(course.root, contract, found[::-1]).graph) == first
    assert first == [
        "unit\tunits/a\tprerequisites=declared",
        "unit\tunits/b\tprerequisites=declared",
        "unit\tunits/c\tprerequisites=declared",
        "gap\tunits/missing\treason=missing",
        "unit\tunits/вода\tprerequisites=nothing",
        "requires\tunits/a\tunits/b\tneed=required\tgoal=\trole=\tbranch=\tasserted_by=human\textracted_by=parser",
        "requires\tunits/a\tunits/missing\tneed=required\tgoal=\trole=\tbranch=\tasserted_by=human\textracted_by=parser",
        "requires\tunits/b\tunits/c\tneed=helpful\tgoal=\trole=developer\tbranch=\tasserted_by=human\textracted_by=parser",
        "requires\tunits/c\tunits/a\tneed=text\tgoal=\trole=\tbranch=\tasserted_by=human\textracted_by=parser",
    ]
    course.unit("b", entries=entry("c", "required", role="developer"))
    changed = dump.lines(course.material().graph)
    assert [number for number, (old, new) in enumerate(zip(first, changed, strict=True)) if old != new] == [7]


def test_graph_of_nothing(course: Course, capsys) -> None:
    assert cli.main(["graph", "--root", str(course.root)]) == 0
    assert capsys.readouterr().out == ""


def test_a_plan_being_filled_in_stops_nothing(course: Course, capsys) -> None:
    course.unit("b", [])
    course.unit("c", [])
    empty = '[plan]\nschema = 1\noutcome = "{}"\nexample = ""\nself_check = ""\nprerequisites = {}\n'
    for text, need in ((empty.format("", "[]"), "text"), (empty.format("o", '["units/b"]'), "required")):
        course.unit("a", part="[b](../b/)")
        course.write("units/a/README.toml", text)
        for command in (["graph"], ["plan", "study"], ["plan", "author"]):
            assert cli.main([*command, "--root", str(course.root)]) == 0
            assert capsys.readouterr().err.startswith("note  units/a/README.toml: [plan] is not filled in")
        assert [(edge.needs, edge.need) for edge in course.material().graph.edges] == [("units/b", need)]
    course.unit("a")  # neither a filled plan nor links: unknown, not "needs nothing"
    course.write("units/a/README.toml", empty.format("", "[]"))
    assert course.material().graph.nodes[0].state == "unknown"


def test_broken_files_are_refused(course: Course, capsys) -> None:
    for text in ("[plan", "[plan]\nschema = 1\n"):
        course.unit("a")
        course.write("units/a/README.toml", text)
        assert cli.main(["graph", "--root", str(course.root)]) == 2
        assert capsys.readouterr().err.startswith("azvedi: units/a/README.toml: ")
    (course.root / "units/a/README.toml").unlink()
    (course.root / "units/a/README.md").write_bytes(b"\xff\xfe")
    assert cli.main(["plan", "study", "--root", str(course.root)]) == 2
    assert capsys.readouterr().err.startswith("azvedi: units/a/README.md: cannot be read")
