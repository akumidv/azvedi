"""R15.4: the author plan."""

import json

from course import Course

from azvedi import cli


def author(course: Course, capsys, *words: str) -> tuple[int, str]:
    code = cli.main(["plan", "author", *words, "--root", str(course.root)])
    return code, capsys.readouterr().out


def rows(course: Course, capsys) -> list[tuple[str, str, int]]:
    printed = author(course, capsys, "--json")[1]
    return [(row["unit"], row["what"], row["unblocks"]) for row in json.loads(printed)["rows"]]


def test_rank_by_unblocked_outcomes(course: Course, capsys) -> None:
    course.contract('[plan.tracks.t]\ntargets = ["units/x", "units/y", "units/z", "units/w"]\n')
    for name, need in (("x", "a-gap"), ("y", "b-gap"), ("z", "b-gap"), ("w", "b-gap")):
        course.unit(name, [need])
    ranked = rows(course, capsys)
    assert ranked[:2] == [("units/b-gap", "missing", 3), ("units/a-gap", "missing", 1)]
    assert [row[1] for row in ranked[2:]] == ["draft"] * 4
    printed = author(course, capsys)[1]
    assert "1. missing  units/b-gap  [unblocks 3; named by units/w, units/y, units/z]" in printed


def test_equal_rows_keep_the_study_order(course: Course, capsys) -> None:
    course.unit("c", [])
    course.unit("b", ["c"])
    course.unit("a", [])
    assert [row[0] for row in rows(course, capsys)] == ["units/c", "units/a", "units/b"]


def test_a_circle_of_required_edges_does_not_stop_the_queue(course: Course, capsys) -> None:
    course.unit("a", ["b"])
    course.unit("b", ["a"])
    code, printed = author(course, capsys)
    assert code == 1
    assert "To write or finish: 2." in printed
    assert "units/a -> units/b -> units/a" in printed
