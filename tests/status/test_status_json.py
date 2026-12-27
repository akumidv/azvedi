import json
from pathlib import Path

from azvedi import cli
from azvedi.contract import schema, study, units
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
independence = "cross-family"
contaminated = "unknown"
author = {{ engine = "pen", family = "x", assumed = true }}
reviewer = {{ engine = "Lens", family = "y", session = "s", level = "verifier", model = "m1" }}
"""


def stamp_unit(root: Path, unit_id: str, run: str = "run-1", independence: str = "cross-family") -> str:
    """Stamp the unit as its text is now, with a run record and a report; return the digest."""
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
    record = RUN.format(run=run, unit=unit_id, digest=current, basis=rests.id).replace(
        'independence = "cross-family"', f'independence = "{independence}"'
    )
    (folder / records.RUN).write_text(record, encoding="utf-8")
    (folder / "report.md").write_text("The review report.\n", encoding="utf-8")
    text = unit.article.read_text(encoding="utf-8")
    lines = declared.status_lines(text, contract)
    assert len(lines) == 1, unit_id
    raw = text.split("\n")[lines[0].line - 1]
    alias = contract.markers["status"][0]
    word = contract.status_words["verified"]
    unit.article.write_text(text.replace(raw, f"{alias} {word} · `{current[:12]}`"), encoding="utf-8")
    return current


def status_json(root: Path, capsys, *paths: str) -> dict:
    assert cli.main(["status", "--json", *paths, "--root", str(root)]) == 0
    document = json.loads(capsys.readouterr().out)
    schema.validated(document, "status", "status --json")
    return document


def test_json_equals_text(consumer, capsys):
    assert cli.main(["status", "--root", str(consumer)]) == 0
    rows = [line for line in capsys.readouterr().out.splitlines() if not line.startswith("summary:")]
    document = status_json(consumer, capsys)
    assert [entry["id"] for entry in document["units"]] == [row.split(None, 2)[2].split("  (")[0] for row in rows]
    assert [entry["state"] for entry in document["units"]] == [row.split()[0] for row in rows]
    assert sum(document["summary"].values()) == len(document["units"])


def test_stamp_fields(project, capsys):
    """R39.2: the stamp carries run, date, reviewer, model, effort, independence, the review file path and,
    only while the run folder is there, the report path."""
    stamp_unit(project.root, "units/bowline")
    [entry] = status_json(project.root, capsys)["units"]
    assert entry["state"] == "verified" and entry["reason"] is None
    assert entry["stamp"] == {
        "run": "run-1",
        "date": "2026-12-26",
        "reviewer": "Lens",
        "reviewer_family": "y",
        "independence": "cross-family",
        "level": "verifier",
        "model": "m1",
        "effort": None,
        "review": "units/bowline/README.toml",
        "report": ".azvedi/reviews/run-1/report.md",
    }
    project.edit("units/bowline/README.md", "It holds.", "It holds firmly.")
    [entry] = status_json(project.root, capsys)["units"]
    assert entry["state"] == "changed-after-review" and entry["reason"] == "edited"
    assert entry["stamp"]["run"] == "run-1" and entry["stamp"]["report"] == ".azvedi/reviews/run-1/report.md"


def test_independence_is_pinned(project, capsys):
    """R12.15: `status --json` keeps its form and carries the independence of the review."""
    stamp_unit(project.root, "units/bowline", "run-2", independence="same-family-clean")
    [entry] = status_json(project.root, capsys)["units"]
    assert entry["stamp"]["independence"] == "same-family-clean"
    assert entry["stamp"]["reviewer"] == "Lens"


def test_line_without_stamp(project, capsys):
    line = "**Status:** verified · 2026-12-26 · another-tool-report.md"
    project.edit("units/bowline/README.md", "**Status:** draft", line)
    [entry] = status_json(project.root, capsys)["units"]
    assert (entry["state"], entry["declared"], entry["reason"]) == ("draft", "verified", "no-stamp")
    assert entry["stamp"] is None
    assert entry["line"] == line


def test_children(consumer, capsys):
    stamp_unit(consumer, "tea/questions/00_basics/01_leaf", "leaf-1")
    stamp_unit(consumer, "tea/questions/00_basics", "basics-1")
    document = status_json(consumer, capsys, "tea/questions/00_basics")
    by_id = {entry["id"]: entry for entry in document["units"]}
    section = by_id["tea/questions/00_basics"]
    assert section["state"] == "draft" and section["reason"] == "children"
    assert section["children"] == {"verified": 1, "total": 2}
    leaf = by_id["tea/questions/00_basics/01_leaf"]
    assert leaf["state"] == "verified" and leaf["children"] is None


def test_files(project, capsys):
    project.write("units/bowline/solution.md", "Around the post.\n")
    project.write("units/bowline/knot.py", "x = 1\n")
    project.write("units/bowline/sub/README.md", "# Sub\n\n**Status:** draft\n")
    document = status_json(project.root, capsys)
    bowline, sub = document["units"]
    assert (bowline["id"], sub["id"]) == ("units/bowline", "units/bowline/sub")
    assert bowline["plan"] == "units/bowline/README.toml"
    assert bowline["files"] == ["units/bowline/knot.py", "units/bowline/solution.md"]
    assert sub["files"] == [] and sub["children"] is None


def test_broken_record(project, capsys):
    """R39.6: a review file that was edited by hand gives draft with the reason, the other units keep their states."""
    stamp_unit(project.root, "units/bowline")
    project.write("units/loop/README.md", "# Loop\n\n**Status:** draft\n")
    review = project.root / "units/bowline/README.toml"
    review.write_text(review.read_text(encoding="utf-8").replace("rounds = 1", "rounds = 2"), encoding="utf-8")
    code = cli.main(["status", "--json", "--root", str(project.root)])
    printed = capsys.readouterr()
    assert code == 0
    document = json.loads(printed.out)
    by_id = {entry["id"]: entry for entry in document["units"]}
    assert by_id["units/bowline"]["state"] == "draft"
    assert by_id["units/bowline"]["reason"] == "broken-record"
    assert "README.toml" in by_id["units/bowline"]["note"]
    assert by_id["units/loop"]["state"] == "draft" and by_id["units/loop"]["reason"] is None
