import shutil

from azvedi import cli
from azvedi.contract import study, units
from azvedi.review import records, toml
from azvedi.status import declared, digest

RUN = """schema = 1
id = "{run}"
mode = "full"
unit = "{unit}"
digest = "{digest}"
basis = "{basis}"
pack = "p"
checklist = "c"
method = "0.1"
check_errors = 0
copy = ["README.md"]
independence = "{independence}"
contaminated = "unknown"
author = {{ engine = "pen", family = "x", assumed = true }}
reviewer = {{ engine = "Lens", family = "y", session = "s", level = "verifier", model = "m1" }}
"""


def stamp_unit(root, unit_id: str, run: str, independence: str) -> None:
    """Stamp the unit as its text is now, with a run record and a report."""
    contract = study.load(root / "study.toml")
    found = units.discover(root, contract)
    unit = next(one for one in found if one.id == unit_id)
    rests = digest.basis(unit.kind, contract)
    current = digest.digest(unit, found, rests)
    review = records.ReviewFile(
        run=run,
        date="2026-12-26",
        digest=current,
        basis=rests,
        covered=("README.md",),
        rounds=1,
        method="0.1",
        checklist="c",
        independence=independence,
        author_family="x",
        reviewer=records.Reviewer("Lens", "y", "verifier", "m1"),
    )
    table = "\n".join(toml.table_text("review", records.review_table(review)))
    old = unit.data.read_text(encoding="utf-8") if unit.data.is_file() else f"# {records.HEADING}\nschema = 1\n"
    unit.data.write_text(old + f"\n{table}\n", encoding="utf-8")
    folder = root / contract.runs / run
    folder.mkdir(parents=True, exist_ok=True)
    record = RUN.format(run=run, unit=unit_id, digest=current, basis=rests.id, independence=independence)
    (folder / records.RUN).write_text(record, encoding="utf-8")
    (folder / "report.md").write_text("The review report.\n", encoding="utf-8")
    text = unit.article.read_text(encoding="utf-8")
    lines = declared.status_lines(text, contract)
    raw = text.split("\n")[lines[0].line - 1]
    alias = contract.markers["status"][0]
    word = contract.status_words["verified"]
    unit.article.write_text(text.replace(raw, f"{alias} {word} · `{current[:12]}`"), encoding="utf-8")


def status_row(root, capsys, unit_id: str) -> str:
    assert cli.main(["status", "--root", str(root)]) == 0
    rows = capsys.readouterr().out.splitlines()
    return next(row for row in rows if f" {unit_id} " in row or row.endswith(f" {unit_id}"))


def test_status_shows_independence(project, capsys):
    """R12.15: a stamped unit shows the kind of review behind it, in words, next to its present note."""
    stamp_unit(project.root, "units/bowline", "run-cross", "cross-family")
    row = status_row(project.root, capsys, "units/bowline")
    assert row.startswith("verified ") and "accepted in run-cross" in row
    assert "reviewed by an independent model" in row
    project.write("units/loop/README.md", "# Loop\n\n**Status:** draft\n")
    stamp_unit(project.root, "units/loop", "run-clean", "same-family-clean")
    row = status_row(project.root, capsys, "units/loop")
    assert "reviewed in a new context" in row


def test_status_survives_a_lost_run_record(project, capsys):
    """The stamp stands without its run folder: the unit says so and the other rows stay."""
    stamp_unit(project.root, "units/bowline", "run-lost", "cross-family")
    shutil.rmtree(project.root / ".azvedi/reviews")
    row = status_row(project.root, capsys, "units/bowline")
    assert row.startswith("verified ") and "accepted in run-lost · reviewed by an independent model" in row


def test_a_plan_comment_keeps_the_stamp_and_a_claim_reopens_it(project, capsys):
    """R41.13: a comment of [plan] changes no digest; a changed claim reopens the unit."""
    stamp_unit(project.root, "units/bowline", "run-1", "cross-family")
    assert status_row(project.root, capsys, "units/bowline").startswith("verified ")
    path = project.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(
        text.replace('outcome = "tie a bowline"', '# from memory\noutcome = "tie a bowline"'), encoding="utf-8"
    )
    assert status_row(project.root, capsys, "units/bowline").startswith("verified ")
    path.write_text(text.replace('outcome = "tie a bowline"', 'outcome = "haul a bowline"'), encoding="utf-8")
    assert status_row(project.root, capsys, "units/bowline").startswith("changed-after-review ")


def test_status_words_from_catalogue(consumer, capsys):
    assert cli.main(["status", "--root", str(consumer)]) == 0
    rows = capsys.readouterr().out.splitlines()
    assert rows[-1] == "summary: draft 9, unmarked 1"
    leaf = next(row for row in rows if "tea/questions/00_basics/01_leaf" in row)
    assert leaf.startswith("draft ")
    assert "no stamp stands behind it" in leaf
    assert all(row.split()[0].isascii() for row in rows)
