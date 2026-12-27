"""R41: what stays of a review — the `[review]` table of the article's data file."""

import dataclasses
import json
import shutil
import tomllib

import pytest
from support import answer_with, fresh_answers, make_desk, review, stamp

from azvedi import cli
from azvedi.contract import schema
from azvedi.review import records, toml


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    return make_desk(reviewed, tmp_path_factory)


REVIEW = "units/bowline/README.toml"
FINDINGS = (
    '\n[[finding]]\nid = "f-rej"\nseverity = "major"\nblocking = false\nplace = "README.md:3"\ntext = "wrong"\n'
    '\n[[disposition]]\nfinding = "f-rej"\ndecision = "rejected"\nreason = "it is right"\nby = "verifier"\n'
    '\n[[finding]]\nid = "f-def"\nseverity = "minor"\nblocking = false\nplace = "README.md:5"\ntext = "later"\n'
    '\n[[disposition]]\nfinding = "f-def"\ndecision = "deferred"\nreason = "next round"\nby = "verifier"\n'
    '\n[[finding]]\nid = "f-min"\nseverity = "minor"\nblocking = false\nplace = "README.md:7"\ntext = "small"\n'
)


def do_stamp(reviewed, capsys, run: str = "bowline-1") -> int:
    code = cli.main(["stamp", run, "--root", str(reviewed.root)])
    capsys.readouterr()
    return code


def review_file(reviewed) -> records.ReviewFile:
    return records.load_review(reviewed.root / REVIEW)


def status_row(reviewed, capsys) -> str:
    assert cli.main(["status", "--root", str(reviewed.root)]) == 0
    return capsys.readouterr().out.splitlines()[0]


def test_stamp_writes_review_file(reviewed, capsys):
    """R41.1: the review table holds every field and validates against its schema; the run folder gains nothing."""
    assert do_stamp(reviewed, capsys) == 0
    path = reviewed.root / REVIEW
    raw = path.read_text(encoding="utf-8")
    assert raw.startswith("# Technical data of the article.")
    schema.validated(tomllib.loads(raw), "article", REVIEW)
    written = review_file(reviewed)
    run = records.load_run(reviewed.root / reviewed.folder)
    assert (written.run, written.digest, written.basis.id) == ("bowline-1", run.digest, run.basis)
    assert written.covered == ("README.md", "solution.md")
    assert written.rounds == 1
    assert (written.method, written.checklist) == ("0.1", "c")
    assert (written.independence, written.author_family) == ("cross-family", "x")
    assert written.reviewer == records.Reviewer("Lens", "y", "verifier", "m1")
    assert [(row.claim, row.evidence) for row in written.evidence] == [("holds", "E1"), ("strength", "E5")]
    assert written.rebased_from == ""
    assert not (reviewed.root / reviewed.folder / "stamp.toml").exists()
    assert sorted(folder.name for folder in (reviewed.root / reviewed.folder).iterdir()) == [
        "result.toml",
        "run.toml",
        "snapshot.json",
    ]


def test_status_needs_no_run_folder(reviewed, capsys):
    """R41.2: with the run folder gone, status and status --json still give verified with reviewer and kind."""
    assert do_stamp(reviewed, capsys) == 0
    shutil.rmtree(reviewed.root / reviewed.folder)
    row = status_row(reviewed, capsys)
    assert row.startswith("verified ") and "reviewed by an independent model" in row
    assert cli.main(["status", "--json", "--root", str(reviewed.root)]) == 0
    entry = json.loads(capsys.readouterr().out)["units"][0]
    assert entry["state"] == "verified"
    assert entry["stamp"]["reviewer"] == "Lens" and entry["stamp"]["level"] == "verifier"
    assert entry["stamp"]["report"] is None


def test_hand_edit_is_reported(reviewed, capsys):
    """R41.4: one changed value breaks the seal; check fails naming the file, status gives draft with the reason."""
    assert do_stamp(reviewed, capsys) == 0
    path = reviewed.root / REVIEW
    path.write_text(path.read_text(encoding="utf-8").replace("rounds = 1", "rounds = 2"), encoding="utf-8")
    assert cli.main(["check", "--root", str(reviewed.root)]) == 1
    assert REVIEW in capsys.readouterr().out
    assert cli.main(["status", "--json", "--root", str(reviewed.root)]) == 0
    entry = json.loads(capsys.readouterr().out)["units"][0]
    assert entry["state"] == "draft" and entry["reason"] == "broken-record"
    assert "README.toml" in entry["note"]


def test_remarks_are_kept(reviewed, capsys):
    """R41.5: the rejected finding goes to [[rejected]] with its reason; the deferred and the untriaged minor
    go to [[deferred]]."""
    path = reviewed.root / reviewed.folder / "result.toml"
    path.write_text(path.read_text(encoding="utf-8") + FINDINGS, encoding="utf-8")
    assert do_stamp(reviewed, capsys) == 0
    written = review_file(reviewed)
    assert [(row.id, row.reason) for row in written.rejected] == [("f-rej", "it is right")]
    assert [row.id for row in written.deferred] == ["f-def", "f-min"]


def test_remarks_are_carried_over(reviewed, capsys):
    """R41.6: a later stamp keeps the remarks of the earlier table; a repeated id gets the suffix -2."""
    path = reviewed.root / reviewed.folder / "result.toml"
    path.write_text(path.read_text(encoding="utf-8") + FINDINGS, encoding="utf-8")
    assert do_stamp(reviewed, capsys) == 0
    other = FINDINGS.replace("README.md:", "solution.md:")
    second_run(reviewed, other)
    assert do_stamp(reviewed, capsys, "bowline-2") == 0
    written = review_file(reviewed)
    assert written.rounds == 1  # one run since the last stamp
    assert [row.id for row in written.rejected] == ["f-rej", "f-rej-2"]
    assert [row.id for row in written.deferred] == ["f-def", "f-min", "f-def-2", "f-min-2"]


def second_run(reviewed, findings: str) -> None:
    folder = reviewed.root / ".azvedi/reviews/bowline-2"
    shutil.copytree(reviewed.root / reviewed.folder, folder)
    run, result = folder / "run.toml", folder / "result.toml"
    run.write_text(run.read_text(encoding="utf-8").replace('"bowline-1"', '"bowline-2"'), encoding="utf-8")
    text = result.read_text(encoding="utf-8")
    result.write_text(text.partition("\n[[finding]]")[0] + findings, encoding="utf-8")


def test_same_run_stamped_again(reviewed, capsys):
    """A second stamp of one run, or a remark made again, repeats nothing; the later decision counts."""
    path = reviewed.root / reviewed.folder / "result.toml"
    path.write_text(path.read_text(encoding="utf-8") + FINDINGS, encoding="utf-8")
    assert do_stamp(reviewed, capsys) == 0
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace('decision = "deferred"', 'decision = "rejected"'), encoding="utf-8")
    assert do_stamp(reviewed, capsys) == 0
    written = review_file(reviewed)
    assert [row.id for row in written.rejected] == ["f-rej", "f-def"]
    assert [row.id for row in written.deferred] == ["f-min"]
    assert written.rounds == 1


@pytest.mark.parametrize("damage", [b"\n[tags\n", b"\xff"])
def test_broken_file_is_not_overwritten(reviewed, capsys, damage):
    """An unreadable data file stops the stamp: writing over it would lose its other tables."""
    assert do_stamp(reviewed, capsys) == 0
    path = reviewed.root / REVIEW
    broken = path.read_bytes() + damage
    path.write_bytes(broken)
    assert status_row(reviewed, capsys).startswith("draft ")
    assert do_stamp(reviewed, capsys) != 0
    assert path.read_bytes() == broken


def test_other_tables_are_kept(reviewed, capsys):
    """R41.9: stamp and restamp replace [review] and keep every other table; a change in them breaks nothing."""
    assert do_stamp(reviewed, capsys) == 0
    path = reviewed.root / REVIEW
    path.write_text(
        path.read_text(encoding="utf-8") + '\n[notes]\nused = "by hand"\nadded = 2026-12-26\n', encoding="utf-8"
    )
    assert cli.main(["check", "--root", str(reviewed.root)]) == 1  # the fixture's claim has no marker
    lines = capsys.readouterr().out.splitlines()  # the changed table breaks no seal; notes may name the data file
    assert not any(line.startswith("ERROR") and "README.toml" in line for line in lines)
    assert status_row(reviewed, capsys).startswith("verified ")
    reviewed.record()
    assert do_stamp(reviewed, capsys) == 0
    assert 'used = "by hand"' in path.read_text(encoding="utf-8")
    contract = reviewed.root / "study.toml"
    contract.write_text(
        contract.read_text(encoding="utf-8")
        + '\n[[units]]\nkind = "unit"\narticles = ["units/**/README.md"]\ndigest_exclude = [".*", "solution.md"]\n',
        encoding="utf-8",
    )
    assert cli.main(["restamp", "units/bowline", "--basis", "--root", str(reviewed.root)]) == 0
    capsys.readouterr()
    raw = path.read_text(encoding="utf-8")
    assert 'used = "by hand"' in raw and "added = 2026-12-26" in raw
    assert status_row(reviewed, capsys).startswith("verified ")


def test_obsolete_remark_is_dropped(desk, capsys):
    """R41.11: a change run that answers obsolete on one kept remark: the new file keeps only the other."""
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(
        result.read_text(encoding="utf-8")
        + '\n[[finding]]\nid = "f1"\nseverity = "major"\nblocking = false\nplace = "README.md:3"\ntext = "wrong"\n'
        + '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "it is right"\nby = "verifier"\n'
        + '\n[[finding]]\nid = "f2"\nseverity = "minor"\nblocking = false\nplace = "README.md:5"\ntext = "later"\n'
        + '\n[[disposition]]\nfinding = "f2"\ndecision = "deferred"\nreason = "next round"\nby = "verifier"\n',
        encoding="utf-8",
    )
    assert stamp(desk, capsys)[0] == 0
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert [row.id for row in written.rejected] == ["f1"]
    assert [row.id for row in written.deferred] == ["f2"]
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(
        desk,
        "I loop it.",
        answer_with(
            impact_bounded=True,
            hunk=[{"id": "H1", "outcome": "accepted"}],
            previous=[{"id": "P1", "outcome": "obsolete"}, {"id": "P2", "outcome": "open"}],
        ),
    )
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert not written.rejected and [row.id for row in written.deferred] == ["f2"]


def change_run(desk, capsys, old: str, new: str, **extra) -> str:
    """One change of the article and its change review; returns what was printed."""
    desk.edit("units/bowline/README.md", old, new)
    fresh_answers(
        desk, "I loop it.", answer_with(impact_bounded=True, hunk=[{"id": "H1", "outcome": "accepted"}], **extra)
    )
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    return printed


def listed_runs(desk) -> list[tuple[str, str, str, str]]:
    runs = records.load_review(desk.root / "units/bowline/README.toml").runs
    return [(row.id, row.mode, row.model, row.effort) for row in runs]


def test_stamp_lists_the_runs_it_stands_on(desk, capsys):
    """R41.15: the table lists the full review and the changes after it; the next stamp goes on from that list."""
    desk.edit("study.toml", 'model = "m1"', 'model = "m1"\neffort = "high"\neffort_by_mode = { change = "medium" }')
    assert review(desk, capsys)[0] == 0
    change_run(desk, capsys, "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    first = [("bowline-1", "full", "m1", "high"), ("bowline-2", "change", "m1", "medium")]
    assert listed_runs(desk) == first
    change_run(desk, capsys, "It holds the knot `web:knots`.", "It holds the bowline `web:knots`.")
    for _ in range(2):  # a repeated stamp lists nothing twice
        assert stamp(desk, capsys, "bowline-3")[0] == 0
        assert listed_runs(desk) == [*first, ("bowline-3", "change", "m1", "medium")]


def test_a_stamp_without_the_list_gives_its_own_run(desk, capsys):
    """R41.15: after a stamp made before the list existed, the next one names that run, without a mode."""
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    path = desk.root / "units/bowline/README.toml"
    old = dataclasses.replace(records.load_review(path), runs=())
    text = path.read_text(encoding="utf-8")
    start, end = toml.table_span(text, "review")
    table = toml.table_text("review", records.review_table(old))
    path.write_text("\n".join([*text.split("\n")[:start], *table, *text.split("\n")[end:]]), encoding="utf-8")
    assert listed_runs(desk) == []
    change_run(desk, capsys, "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    assert [row[:2] for row in listed_runs(desk)] == [("bowline-1", ""), ("bowline-2", "change")]


def test_report_says_an_earlier_decision_stands(desk, capsys):
    """R41.16: a deferred finding the change review does not answer is shown with its decision and needs no new one."""
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(
        result.read_text(encoding="utf-8")
        + '\n[[finding]]\nid = "f2"\nseverity = "minor"\nblocking = false\nplace = "README.md:5"\ntext = "later"\n'
        + '\n[[disposition]]\nfinding = "f2"\ndecision = "deferred"\nreason = "next round"\nby = "verifier"\n',
        encoding="utf-8",
    )
    change_run(desk, capsys, "It holds `web:knots`.", "It holds the knot `web:knots`.")
    reports = [path.read_text(encoding="utf-8") for path in desk.root.rglob("*.md") if "bowline-2" in str(path)]
    assert any("- earlier P1: no answer, the earlier decision stands: deferred" in text for text in reports)
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    kept = records.load_review(desk.root / "units/bowline/README.toml").deferred
    assert [(row.id, row.reason) for row in kept] == [("f2", "next round")]


def test_stamp_moves_with_the_unit(reviewed, capsys):
    """R41.8: the data file moves with the unit; it stays verified."""
    assert do_stamp(reviewed, capsys) == 0
    (reviewed.root / "units/bowline").rename(reviewed.root / "units/loop")
    assert status_row(reviewed, capsys).startswith("verified ")
