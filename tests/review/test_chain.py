"""R6: the stamp gate over a chain of runs — the change run, its base, and what the chain must answer."""

import hashlib
import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest
from support import GOOD, RESULT, answer_with, fresh_answers, make_desk, review, stamp

from azvedi import cli
from azvedi.review import records

ACCEPTED = [{"id": "H1", "outcome": "accepted"}]


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    return make_desk(reviewed, tmp_path_factory)


def run_record(desk, name: str) -> dict:
    return tomllib.loads((desk.root / ".azvedi/reviews" / name / "run.toml").read_text(encoding="utf-8"))


def change(desk, capsys, **extra):
    """One change review of the edited text, answering every hunk and the earlier findings as given."""
    fresh_answers(desk, "I loop it.", answer_with(impact_bounded=True, **extra))
    return review(desk, capsys, "--mode", "change")


def test_chain_of_three_runs(desk, capsys):
    """A chain of three runs stamps: the gate walks every link down to the full run."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "It holds the knot `web:knots`.", "It holds the bowline `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    assert stamp(desk, capsys, "bowline-3")[0] == 0


def test_two_hunks_in_one_section(desk, capsys):
    """Two changes in one section are two hunks of that section."""
    desk.edit(
        "units/bowline/README.md",
        "It holds `web:knots`.",
        "It holds `web:knots`.\n\nThe loop holds.\n\nKeep this line.\n\nThe knot is simple.",
    )
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "The loop holds.", "The loop holds firmly.")
    desk.edit("units/bowline/README.md", "The knot is simple.", "The knot is simple indeed.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}, {"id": "H2", "outcome": "accepted"}])[0] == 0
    record = run_record(desk, "bowline-2")
    assert [(row["id"], row["section"]) for row in record["hunk"]] == [
        ("H1", "1. Explanation"),
        ("H2", "1. Explanation"),
    ]


def test_deleted_section(desk, capsys):
    """A deleted section is one hunk that names the heading it stood under and keeps its old text."""
    desk.edit("units/bowline/README.md", "## 3. Check yourself", "## 3. Notes\n\nExtra.\n\n## 4. Check yourself")
    assert review(desk, capsys)[0] == 0
    text = (desk.root / "units/bowline/README.md").read_text(encoding="utf-8")
    desk.write("units/bowline/README.md", text.replace("## 3. Notes\n\nExtra.\n\n", ""))
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    record = run_record(desk, "bowline-2")
    assert record["hunk"][0]["section"] == "3. Notes"
    assert "Extra." in record["hunk"][0]["old"]


def test_run_deleted_from_the_middle(desk, capsys):
    """A run deleted from the middle breaks the chain: the stamp refuses, naming condition 2."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "It holds the knot `web:knots`.", "It holds the bowline `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    shutil.rmtree(desk.root / ".azvedi/reviews/bowline-2")
    code, printed = stamp(desk, capsys, "bowline-3")
    assert code == 1 and "(2)" in printed and "chain is broken" in printed


def test_worker_run_between_two_others_is_skipped(desk, capsys):
    """A worker-level run between two verifier runs is no base candidate and never stands in the chain."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds `web:knots` firmly.")
    run = (desk.root / ".azvedi/reviews/bowline-1/run.toml").read_text(encoding="utf-8")
    worker = (
        "\n".join('digest = "' + "0" * 64 + '"' if line.startswith("digest = ") else line for line in run.split("\n"))
        .replace('id = "bowline-1"', 'id = "bowline-2"')
        .replace('level = "verifier"', 'level = "worker"')
    )
    folder = desk.root / ".azvedi/reviews/bowline-2"
    folder.mkdir()
    (folder / "run.toml").write_text(worker, encoding="utf-8")
    (folder / "result.toml").write_text(
        desk.root.joinpath(".azvedi/reviews/bowline-1/result.toml").read_text(encoding="utf-8"), encoding="utf-8"
    )
    desk.edit("units/bowline/README.md", "It holds `web:knots` firmly.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    assert run_record(desk, "bowline-3")["base"]["run"] == "bowline-1"
    assert stamp(desk, capsys, "bowline-3")[0] == 0


def test_second_change_after_a_stamp(desk, capsys):
    """After a stamp, a change review continues from the stamp; the new stamp rests on the chain."""
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert written.run == "bowline-2" and written.rebased_from == ""


def test_a_base_of_brief_md_counts_every_claim(desk, capsys):
    """R41.13: a change review whose base has only brief.md, a file no longer read, counts all claims as changed,
    as an unreadable base does."""
    assert review(desk, capsys)[0] == 0
    folder = desk.root / ".azvedi/reviews/bowline-1"
    snapshot = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
    del snapshot["README.toml"]  # the plan of an older run stood in brief.md, a file no longer read
    snapshot["brief.md"] = {"text": '```toml\nschema = 1\noutcome = "old"\n```\n'}
    (folder / "snapshot.json").write_text(json.dumps(snapshot), encoding="utf-8")
    run_path = folder / "run.toml"
    seal = hashlib.sha256((folder / "snapshot.json").read_bytes()).hexdigest()
    run_path.write_text(
        re.sub(r'snapshot = "[0-9a-f]{64}"', f'snapshot = "{seal}"', run_path.read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys)[0] == 0
    assert set(run_record(desk, "bowline-2")["impact"]["claims"]) == {"holds", "strength"}


def test_a_comment_in_the_plan_is_no_hunk(desk, capsys):
    """R41.13: comments and line ends of the plan need no answer in a change review; a value does, and it alone does
    not reach the claims that rest on code."""
    assert review(desk, capsys)[0] == 0
    path = desk.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    path.write_bytes(("# a remark\n" + text).replace("\n", "\r\n").encode())
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys)[0] == 0
    assert [row["file"] for row in run_record(desk, "bowline-2")["hunk"]] == ["README.md"]
    path.write_text(text.replace("tie it around a post", "tie it around a tree"), encoding="utf-8")
    assert change(desk, capsys)[0] == 0
    record = run_record(desk, "bowline-3")
    assert {row["file"] for row in record["hunk"]} == {"README.toml"}
    assert "strength" not in record["impact"]["claims"]


def test_stamp_moved_by_restamp_basis(desk, capsys):
    """A stamp moved by restamp --basis is the base of the next change review, at the new digest settings."""
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    contract = desk.root / "study.toml"
    contract.write_text(
        contract.read_text(encoding="utf-8")
        + '\n[[units]]\nkind = "unit"\narticles = ["units/**/README.md"]\ndigest_exclude = [".*", "nothing.md"]\n',
        encoding="utf-8",
    )
    assert cli.main(["restamp", "units/bowline", "--basis", "--root", str(desk.root)]) == 0
    capsys.readouterr()
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    code, printed = change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])
    assert code == 0, printed
    assert run_record(desk, "bowline-2")["base"]["run"] == "bowline-1"
    assert stamp(desk, capsys, "bowline-2")[0] == 0


def test_same_finding_id_in_two_runs(desk, capsys):
    """The same finding id in two runs is two remarks: one finding is kept once, by its latest decision."""
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(
        result.read_text(encoding="utf-8")
        + '\n[[finding]]\nid = "f1"\nseverity = "major"\nblocking = false\nplace = "README.md:3"\ntext = "wrong"\n'
        + '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "it is right"\nby = "verifier"\n',
        encoding="utf-8",
    )
    assert stamp(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:9", "text": "also wrong"}
    fresh_answers(
        desk,
        "I loop it.",
        answer_with(impact_bounded=True, finding=[finding], hunk=[{"id": "H1", "outcome": "accepted"}]),
    )
    assert review(desk, capsys, "--mode", "change")[0] == 0
    path = desk.root / ".azvedi/reviews/bowline-2/result.toml"
    path.write_text(
        path.read_text(encoding="utf-8")
        + '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "also right"\nby = "verifier"\n',
        encoding="utf-8",
    )
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert [row.id for row in written.rejected] == ["f1", "f1-2"]


def add_to_result(desk, text: str, name: str = "bowline-1") -> None:
    path = desk.root / ".azvedi/reviews" / name / "result.toml"
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def major(name: str, text: str, decision: str = "", place: str = "README.md:3") -> str:
    row = f'\n[[finding]]\nid = "{name}"\nseverity = "major"\nblocking = false\nplace = "{place}"\ntext = "{text}"\n'
    if decision:
        row += f'\n[[disposition]]\nfinding = "{name}"\ndecision = "{decision}"\nreason = "why"\nby = "verifier"\n'
    return row


def without(claim: str, **extra) -> str:
    rows = [row for row in RESULT["source"] if row["claim"] != claim]
    return answer_with(source=rows, **extra)


def test_old_stamp_lends_nothing_to_a_full_review(desk, capsys):
    """A full review silent about a required claim is refused, though an older stamp has evidence for it."""
    assert review(desk, capsys)[0] == 0 and stamp(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", without("holds"))
    assert review(desk, capsys)[0] == 0
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "the claim 'holds' is not supported" in printed


def test_full_review_after_new_digest_settings(desk, capsys):
    """The digest settings of an old stamp do not stop the stamp of a new full review."""
    assert review(desk, capsys)[0] == 0 and stamp(desk, capsys)[0] == 0
    contract = desk.root / "study.toml"
    unit = '\n[[units]]\nkind = "unit"\narticles = ["units/**/README.md"]\ndigest_exclude = [".*", "no.md"]\n'
    contract.write_text(contract.read_text(encoding="utf-8") + unit, encoding="utf-8")
    fresh_answers(desk, "I loop it.", GOOD)
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys, "bowline-2")[0] == 0


def test_code_is_rerun_for_evidence_of_the_stamp(desk, capsys):
    """A claim that rests on the stamp's evidence still needs the rerun of its code to give the stated number."""
    assert review(desk, capsys)[0] == 0 and stamp(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", without("strength", impact_bounded=True, hunk=ACCEPTED))
    assert review(desk, capsys, "--mode", "change")[0] == 0
    run = desk.root / ".azvedi/reviews/bowline-2/run.toml"
    text = run.read_text(encoding="utf-8")
    assert "got = 2.5" in text
    run.write_text(text.replace("got = 2.5", "got = 9.5"), encoding="utf-8")
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "(7)" in printed and "9.5" in printed
    run.write_text(text, encoding="utf-8")
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    evidence = records.load_review(desk.root / "units/bowline/README.toml").evidence
    assert {row.claim for row in evidence} == {"holds", "strength"}


def test_deleted_file_is_a_hunk(desk, capsys):
    desk.write("units/bowline/notes.md", "# Notes\n\nA warning.\n")
    assert review(desk, capsys)[0] == 0
    (desk.root / "units/bowline/notes.md").unlink()
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    (row,) = run_record(desk, "bowline-2")["hunk"]
    assert row["file"] == "notes.md" and "A warning." in row["old"]


def test_renamed_heading_reaches_its_claims(desk, capsys):
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "### Why\n\nFirst.\n\nIt holds `web:knots`.")
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "### Why", "### Reasons")
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    assert run_record(desk, "bowline-2")["impact"]["claims"] == ["holds"]


def test_comment_in_code_is_no_heading(desk, capsys):
    """A `#` line of a code block does not cut the section, so the claim after the block is reached."""
    code = "First.\n\n```python\n# load\nload()\n```\n\nIt holds `web:knots`."
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", code)
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "First.", "Second.")
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    record = run_record(desk, "bowline-2")
    assert record["hunk"][0]["section"] == "1. Explanation" and record["impact"]["claims"] == ["holds"]


def test_changed_source_reaches_the_claims_that_used_it(desk, capsys):
    """The keys come from the evidence too: `sources` of a claim in the plan may be empty."""
    page = "<p>A bowline holds, mostly.</p>"
    assert review(desk, capsys)[0] == 0
    row = {"key": "web:knots", "path": "web/knots.html", "sha256": hashlib.sha256(page.encode()).hexdigest()}
    desk.write("sources/web/knots.html", page)
    desk.write("sources/manifest.json", json.dumps([row]))
    desk.edit("units/bowline/README.md", "A line takes", "One line takes")
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    assert run_record(desk, "bowline-2")["impact"]["claims"] == ["holds", "strength"]


def test_settled_finding_needs_no_disposition(desk, capsys):
    """An answer `resolved` settles a finding nobody decided on."""
    assert review(desk, capsys)[0] == 0
    add_to_result(desk, major("f1", "wrong"))
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=ACCEPTED, previous=[{"id": "P1", "outcome": "resolved"}])[0] == 0
    assert stamp(desk, capsys, "bowline-2")[0] == 0


def test_new_decision_on_an_open_finding(desk, capsys):
    """An `open` answer stops the stamp until the triage decides again under the P-id; the new reason is kept."""
    assert review(desk, capsys)[0] == 0
    add_to_result(desk, major("f1", "wrong", "fixed"))
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=ACCEPTED, previous=[{"id": "P1", "outcome": "open"}])[0] == 0
    assert stamp(desk, capsys, "bowline-2")[0] == 1
    decision = '\n[[disposition]]\nfinding = "P1"\ndecision = "rejected"\nreason = "a convention"\nby = "human"\n'
    add_to_result(desk, decision, "bowline-2")
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    (kept,) = records.load_review(desk.root / "units/bowline/README.toml").rejected
    assert kept.reason == "a convention"


def test_earlier_findings_wait_for_the_attempt(desk, capsys):
    """A finding about the article may name the right answer: no earlier finding is served before the attempt."""
    assert review(desk, capsys)[0] == 0
    add_to_result(desk, major("f1", "the answer is SECRET", "fixed", "unit/README.md:9"))
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", "no json", "no json")
    work = Path(review(desk, capsys, "--mode", "change")[1].split("scratch folder ")[1].split(" ")[0])
    assert "SECRET" not in (work / "copy/changes.md").read_text(encoding="utf-8")
    assert "SECRET" in (work / "copy/changes-answers.md").read_text(encoding="utf-8")
    shutil.rmtree(work)


def test_hunk_must_name_a_known_finding(desk, capsys):
    """A hunk answered with a finding that is not there goes to the one retry."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    wrong = answer_with(impact_bounded=True, hunk=[{"id": "H1", "outcome": "finding", "finding": "ghost"}])
    fresh_answers(desk, wrong, answer_with(impact_bounded=True, hunk=ACCEPTED))  # no attempt: R24.16
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert "must name a finding" in desk.steps()[-1]["prompt"]


def test_answer_file_added_later(desk, capsys):
    """An answer file that did not exist at the first run does not spoil the chain."""
    solution = desk.root / "units/bowline/solution.md"
    text = solution.read_text(encoding="utf-8")
    solution.unlink()
    fresh_answers(desk, GOOD)
    assert review(desk, capsys)[0] == 0
    solution.write_text(text, encoding="utf-8")
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 0, printed


def test_latest_run_without_a_snapshot_is_not_passed_over(desk, capsys):
    """Going on to an older run would hide what the latest one found: a full review is asked for."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=ACCEPTED)[0] == 0
    (desk.root / ".azvedi/reviews/bowline-2/snapshot.json").unlink()
    desk.edit("units/bowline/README.md", "the knot", "the bowline")
    code, printed = change(desk, capsys, hunk=ACCEPTED)
    assert code == 2 and "bowline-2" in printed and "--mode full" in printed
