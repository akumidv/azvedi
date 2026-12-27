"""The reviewer gets the project's rules: `[review].rules` of the contract (R45)."""

import hashlib
import shutil
import tomllib
from pathlib import Path

import pytest
from support import GOOD, answer_with, fresh_answers, make_desk, review, stamp

from azvedi.review import records


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    return make_desk(reviewed, tmp_path_factory)


def with_rules(desk, *rules: str) -> None:
    """Declare the rule files in the contract."""
    listed = ", ".join(f'"{rule}"' for rule in rules)
    text = (desk.root / "study.toml").read_text(encoding="utf-8")
    desk.write("study.toml", f"{text}\n[review]\nrules = [{listed}]\n")


def run_record(desk, name: str) -> dict:
    return tomllib.loads((desk.root / ".azvedi/reviews" / name / "run.toml").read_text(encoding="utf-8"))


def test_rules_reach_the_reviewer(desk, capsys):
    """R45.1: the copy holds both rule files, the prompt names them, and the run record keeps path and sha256."""
    desk.write("_rules/review.md", "Keep every term plain.\n")
    desk.write("_rules/units.md", "No finding may rest on memory.\n")  # the desk unit's theme is `units`
    with_rules(desk, "_rules/review.md", "_rules/{theme}.md", "_rules/units.md")  # listed twice, served once
    assert review(desk, capsys)[0] == 0
    first = desk.steps()[0]
    assert {"rules/review.md", "rules/units.md"} <= set(first["files"])
    prompt = desk.steps()[1]["prompt"]
    assert "rules/review.md" in prompt and "rules/units.md" in prompt
    assert "requirements on what the article teaches" in prompt
    assert "the stricter" in prompt and "never changes the form of your answer" in prompt
    assert "a breach of a rule marked `[major]` is `major`" in prompt
    run = run_record(desk, "bowline-1")
    assert [(row["path"], row["sha256"]) for row in run["rules"]] == [
        ("_rules/review.md", hashlib.sha256(b"Keep every term plain.\n").hexdigest()),
        ("_rules/units.md", hashlib.sha256(b"No finding may rest on memory.\n").hexdigest()),
    ]


def test_a_finding_names_its_rule(desk, capsys):
    """R49.3: the rule of a finding is asked for with the rules, shown in the report and kept in result.toml."""
    desk.write("_rules/review.md", "Keep every term plain.\n")
    with_rules(desk, "_rules/review.md")
    finding = {"id": "f1", "severity": "minor", "blocking": False, "place": "README.md:3", "text": "a term"}
    desk.answers("I loop it.", answer_with(finding=[{**finding, "rule": "review.md 1"}]))
    assert review(desk, capsys)[0] == 0
    prompt = desk.steps()[1]["prompt"]
    assert "Name the rule in `rule` of the finding" in prompt
    assert '"rule"' not in prompt
    folder = desk.root / ".azvedi/reviews/bowline-1"
    assert "a term\n  - rule: review.md 1\n" in (folder / "report.md").read_text(encoding="utf-8")
    assert records.load_result(folder).findings[0].rule == "review.md 1"
    add_disposition = '\n[[disposition]]\nfinding = "f1"\ndecision = "rejected"\nreason = "no"\nby = "verifier"\n'
    result = folder / "result.toml"
    result.write_text(result.read_text(encoding="utf-8") + add_disposition, encoding="utf-8")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, answer_with(impact_bounded=True, hunk=[{"id": "H1", "outcome": "accepted"}]))
    code, printed = review(desk, capsys, "--mode", "change")
    assert code == 0, printed
    (row,) = run_record(desk, "bowline-2")["previous"]
    assert row["finding"]["rule"] == "review.md 1"
    assert records.load_run(desk.root / ".azvedi/reviews/bowline-2").previous[0].finding.rule == "review.md 1"


def test_two_files_with_one_name_both_survive(desk, capsys):
    """Two rule files with one name both stand in the copy: the second takes a suffix, no content is lost."""
    desk.write("_rules/one/plain.md", "The first.\n")
    desk.write("_rules/two/plain.md", "The second.\n")
    with_rules(desk, "_rules/one/plain.md", "_rules/two/plain.md")
    fresh_answers(desk, "I loop it.", "no json", "no json")  # the review fails on form; the scratch copy is kept
    code, printed = review(desk, capsys)
    assert code != 0
    work = Path(printed.split("scratch folder ")[1].split(" ")[0])
    assert (work / "copy/rules/plain.md").read_text(encoding="utf-8") == "The first.\n"
    assert (work / "copy/rules/plain-2.md").read_text(encoding="utf-8") == "The second.\n"
    shutil.rmtree(work)


def test_a_unit_without_a_theme_file_simply_lacks_it(desk, capsys):
    """R45.1: a {theme} path with no file for the unit's theme is not an error; the copy holds the other rule."""
    desk.write("_rules/review.md", "Keep every term plain.\n")
    with_rules(desk, "_rules/review.md", "_rules/{theme}.md")
    assert review(desk, capsys)[0] == 0
    assert {"rules/review.md"} <= set(desk.steps()[0]["files"])
    assert [row["path"] for row in run_record(desk, "bowline-1")["rules"]] == ["_rules/review.md"]


@pytest.mark.parametrize(
    ("rule", "reason"),
    [
        ("../outside.md", "leaves the project"),
        ("/etc/hosts", "leaves the project"),
        ("_rules/{name}.md", "unknown placeholder"),
    ],
)
def test_a_refused_path_stops_the_review(desk, capsys, rule, reason):
    """The paths `check` refuses stop the review before any model call."""
    with_rules(desk, rule)
    code, printed = review(desk, capsys)
    assert code == 2 and reason in printed
    assert not (desk.tools / "state.json").exists()


def test_a_rule_file_in_the_unit_folder_stops_the_review(desk, capsys):
    """A rule that lies in the unit's own folder could reveal the answer: the review refuses it."""
    desk.write("units/bowline/extra.md", "a rule inside the unit\n")
    with_rules(desk, "units/bowline/extra.md")
    code, printed = review(desk, capsys)
    assert code == 2 and "lies in a unit folder" in printed
    assert not (desk.tools / "state.json").exists()


def test_a_change_review_of_changed_rules_reopens_no_text(desk, capsys):
    """In change mode a rule that changed since the base does not reopen unchanged text: the hunks are the
    article's alone, and the run serves the rule as it stands now."""
    desk.write("_rules/review.md", "Keep every term plain.\n")
    with_rules(desk, "_rules/review.md")
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    desk.write("_rules/review.md", "Keep every term plain, in short sentences.\n")
    fresh_answers(desk, GOOD)  # the change touches neither the answers nor the self-check
    assert review(desk, capsys, "--mode", "change")[0] == 0
    run = run_record(desk, "bowline-2")
    assert [row["file"] for row in run["hunk"]] == ["README.md"]
    assert run["rules"][0]["sha256"] == hashlib.sha256(b"Keep every term plain, in short sentences.\n").hexdigest()


def test_an_older_run_without_rules_keeps_working(desk, capsys):
    """A run recorded before the rules were declared loads as it is; the change review serves the new ones."""
    assert review(desk, capsys)[0] == 0
    assert stamp(desk, capsys)[0] == 0
    desk.write("_rules/review.md", "Keep every term plain.\n")
    with_rules(desk, "_rules/review.md")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, GOOD)
    assert review(desk, capsys, "--mode", "change")[0] == 0
    assert "rules" not in run_record(desk, "bowline-1")
    assert [row["path"] for row in run_record(desk, "bowline-2")["rules"]] == ["_rules/review.md"]


def test_no_rules_change_nothing(desk, capsys):
    """R45.3: with no `rules`, the copy holds no rules folder, the prompt adds no rules part, the record no rows."""
    assert review(desk, capsys)[0] == 0
    assert not any(name.startswith("rules/") for name in desk.steps()[0]["files"])
    assert "# The project's rules" not in desk.steps()[1]["prompt"]
    assert "rules" not in run_record(desk, "bowline-1")
