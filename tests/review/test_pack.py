"""R24: the change pack — what a change review is given, scoped by the tool's own computation."""

import hashlib
import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from support import GOOD, answer_with, fresh_answers, make_desk, review, stamp

from azvedi.review import changes

FINDING_REJECTED = """
[[finding]]
id = "f1"
severity = "major"
blocking = false
place = "README.md:3"
text = "wrong"

[[disposition]]
finding = "f1"
decision = "rejected"
reason = "it is right"
by = "verifier"
"""


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    return make_desk(reviewed, tmp_path_factory)


def run_record(desk, name: str) -> dict:
    return tomllib.loads((desk.root / ".azvedi/reviews" / name / "run.toml").read_text(encoding="utf-8"))


def git(desk, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(desk.root), *args], capture_output=True, text=True, check=True)
    return done.stdout


def test_change_pack_scoped(desk, capsys):
    """R24.4: the change pack holds the tool-computed hunks, the impact set and the previous findings verbatim."""
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(result.read_text(encoding="utf-8") + FINDING_REJECTED, encoding="utf-8")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, GOOD)  # the change touches neither the answer nor the self-check: one step, no attempt
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    record = run_record(desk, "bowline-2")
    assert record["mode"] == "change" and record["base"]["run"] == "bowline-1"
    assert [(row["id"], row["file"], row["section"]) for row in record["hunk"]] == [
        ("H1", "README.md", "1. Explanation")
    ]
    assert "holds" in record["impact"]["claims"] and record["impact"]["sections"]
    assert record["previous"][0]["run"] == "bowline-1"
    assert record["previous"][0]["finding"] == {
        "severity": "major",
        "blocking": False,
        "place": "README.md:3",
        "text": "wrong",
        "decision": "rejected",
        "reason": "it is right",
    }
    steps = desk.steps()
    assert len(steps) == 1
    assert "changes.md" in steps[0]["files"] and "changes-answers.md" in steps[0]["files"]


def test_impact_set_follows_depends_on(desk, capsys):
    """R24.9: a change to premise claim P reaches the unchanged claim C that depends on it, and the always parts."""
    plan = desk.root / "units/bowline/README.toml"
    claim = """
[[plan.claim]]
id = "rests"
kind = "definition"
outcome_required = false
planned_evidence = "E4"
section = "explanation"
depends_on = ["holds"]
sources = []
"""
    plan.write_text(plan.read_text(encoding="utf-8") + claim, encoding="utf-8")
    desk.edit("units/bowline/README.md", "Tie it.", "Tie it. <!-- azvedi:claim rests -->")
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", GOOD)
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    record = run_record(desk, "bowline-2")
    assert set(record["impact"]["claims"]) == {"holds", "rests"}
    assert {"Bowline", "2. Example (by hand)", "3. Check yourself"} <= set(record["impact"]["sections"])


def test_an_added_claim_statement_is_a_changed_claim(desk, capsys):
    """The base plan has no statement: it is read all the same, and the claim that gained one is reached."""
    desk.edit("units/bowline/README.toml", 'statement = "The knot holds under load."\n', "")
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.toml", 'id = "holds"\n', 'id = "holds"\nstatement = "It holds."\n')
    fresh_answers(desk, GOOD)
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    assert run_record(desk, "bowline-2")["impact"]["claims"] == ["holds"]


def test_change_without_snapshot_refused(desk, capsys):
    """R24.10: a changed unit none of whose runs stored a snapshot is refused, naming full; no model call."""
    assert review(desk, capsys)[0] == 0
    (desk.root / ".azvedi/reviews/bowline-1/snapshot.json").unlink()
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    steps = len(desk.steps())
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 2 and "no base" in printed and "full" in printed
    assert len(desk.steps()) == steps


def test_answer_hunk_served_after_attempt(desk, capsys):
    """R24.13: the hunk of an answer file is not in the copy before the attempt; it is served after it."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/solution.md", "Around the post", "Around the other post")
    fresh_answers(desk, "I loop it.", "no json", "no json")  # the review fails on form, the scratch copy is kept
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 2
    work = Path(printed.split("scratch folder ")[1].split(" ")[0])
    steps = desk.steps()
    assert "changes.md" in steps[0]["files"] and "changes-answers.md" not in steps[0]["files"]
    assert "changes-answers.md" in steps[1]["files"]
    assert "solution.md" not in (work / "copy" / "changes.md").read_text(encoding="utf-8")
    assert "solution.md" in (work / "copy" / "changes-answers.md").read_text(encoding="utf-8")
    assert (work / "answer-1.md").read_text(encoding="utf-8") == "I loop it."  # the attempt itself stays


def test_base_text_from_git(desk, capsys):
    """R24.14: the base text of a stamped unit whose run folder is gone is found in git by its digest."""
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    git(desk, "-c", "core.hooksPath=none", "init", "-q")
    git(desk, "add", "-A")
    git(desk, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base", "--no-verify")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    shutil.rmtree(desk.root / ".azvedi/reviews")
    fresh_answers(desk, "I loop it.", GOOD)
    before = git(desk, "diff", "HEAD", "--stat") + git(desk, "diff", "--cached", "--stat")
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    record = run_record(desk, "bowline-2")
    assert record["base"]["run"] == "bowline-1"
    assert [(row["id"], row["file"]) for row in record["hunk"]] == [("H1", "README.md")]
    assert git(desk, "diff", "HEAD", "--stat") + git(desk, "diff", "--cached", "--stat") == before


def test_change_of_unchanged_text_refused(desk, capsys):
    """R24.15: a change review of text that did not change is refused before any model call."""
    assert review(desk, capsys)[0] == 0
    steps = len(desk.steps())
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 2 and "nothing changed" in printed
    assert len(desk.steps()) == steps


def test_full_review_hints_the_change_mode(desk, capsys):
    """A full review of a unit with a base prints one hint that --mode change would review only the changes."""
    assert review(desk, capsys)[0] == 0
    fresh_answers(desk, *(["I loop it.", GOOD] * 2))
    code, printed = review(desk, capsys)
    assert code == 0 and "--mode change" in printed


def test_untouched_self_check_is_not_solved_again(desk, capsys):
    """R24.16: a change that touches neither the answer files, the self-check part nor a claim marked in it
    asks no attempt; the run records why, the answer is in the copy from the start, and the stamp accepts it."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, answer_with(impact_bounded=True, hunk=[{"id": "H1", "outcome": "accepted"}]))
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    steps = desk.steps()
    assert len(steps) == 1  # no attempt: one step only
    assert "unit/solution.md" in steps[0]["files"]  # the answer is in the copy from the start
    assert "not solved again" in steps[0]["prompt"]
    assert run_record(desk, "bowline-2")["self_check"]["solved_again"] is False
    assert stamp(desk, capsys, "bowline-2")[0] == 0


def test_lost_self_check_part_asks_an_attempt():
    """R24.16: when no self-check part is found nothing shows that the change left it alone."""
    assert not changes.self_check_untouched((), (), ("solution.md",), set(), set())


def test_change_pack_holds_only_affected_sources(desk, capsys):
    """R24.17: a change pack serves the sources of the affected claims and the changed places,
    and names the others as not given."""
    plan = desk.root / "units/bowline/README.toml"
    claim = """
[[plan.claim]]
id = "calm"
kind = "definition"
outcome_required = false
planned_evidence = "E1"
section = "explanation"
sources = ["web:Calm"]
"""
    plan.write_text(plan.read_text(encoding="utf-8") + claim, encoding="utf-8")
    desk.edit(
        "units/bowline/README.md",
        "Tie it.",
        "Tie it.\n\n## 4. Calm\n\nThe calm one `web:calm`. <!-- azvedi:claim calm -->",
    )
    add_source(desk, "web:calm", "<p>Stay calm.</p>")
    assert review(desk, capsys)[0] == 0  # the full run serves both sources
    assert {row["key"] for row in run_record(desk, "bowline-1")["span"]} == {"web:knots", "web:calm"}
    desk.edit("units/bowline/README.md", "The calm one `web:calm`.", "The quiet one `web:calm`.")
    fresh_answers(desk, GOOD)
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert [row["key"] for row in run_record(desk, "bowline-2")["span"]] == ["web:calm"]
    files = [name for name in desk.steps()[0]["files"] if name.startswith("sources/")]
    assert files == ["sources/01.txt", "sources/INDEX.md"]  # the one served source, and the index


def test_required_impact_claim_keeps_its_source(desk, capsys):
    """R24.17: a required claim of the impact set with no known key at all takes the whole set with it."""
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds `web:knots` and `web:other`.")
    add_source(desk, "web:other", "<p>Other.</p>")
    assert review(desk, capsys)[0] == 0
    desk.edit(
        "units/bowline/README.md",
        "It holds `web:knots` and `web:other`.",
        "It holds the knot `web:knots` and `web:other`.",
    )
    fresh_answers(desk, GOOD)
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert {row["key"] for row in run_record(desk, "bowline-2")["span"]} == {"web:knots", "web:other"}


def add_source(desk, key: str, page: str) -> None:
    """One more source copy in the manifest: a file under sources/ and its row."""
    path = key.removeprefix("web:")
    desk.write(f"sources/web/{path}.html", page)
    manifest = desk.root / "sources/manifest.json"
    rows = json.loads(manifest.read_text(encoding="utf-8"))
    rows.append({"key": key, "path": f"web/{path}.html", "sha256": hashlib.sha256(page.encode()).hexdigest()})
    manifest.write_text(json.dumps(rows), encoding="utf-8")
