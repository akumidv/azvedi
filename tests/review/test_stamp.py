import json
import re
import tomllib

import pytest
from support import GOOD, RESULT, answer_with, fresh_answers, make_desk, review

from azvedi import cli
from azvedi.contract import schema, study, units
from azvedi.review import records

FINDING = '\n[[finding]]\nid = "f1"\nseverity = "{}"\nblocking = {}\nplace = "README.md:1"\ntext = "wrong"\n'
DISPOSITION = '\n[[disposition]]\nfinding = "f1"\ndecision = "{}"\nreason = "r"\nby = "{}"\n'


def stamp(reviewed, capsys, run: str = "bowline-1"):
    code = cli.main(["stamp", run, "--root", str(reviewed.root)])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


@pytest.fixture
def desk(reviewed, tmp_path_factory):
    return make_desk(reviewed, tmp_path_factory)


def run_record(desk, name: str) -> dict:
    return tomllib.loads((desk.root / ".azvedi/reviews" / name / "run.toml").read_text(encoding="utf-8"))


def change(desk, capsys, **extra):
    """One change review of the edited text, answering every hunk and the earlier findings as given."""
    fresh_answers(desk, "I loop it.", answer_with(impact_bounded=True, **extra))
    return review(desk, capsys, "--mode", "change")


FIXED_FINDING = """
[[finding]]
id = "f1"
severity = "major"
blocking = false
place = "README.md:3"
text = "wrong"

[[disposition]]
finding = "f1"
decision = "fixed"
reason = "narrowed"
by = "verifier"
"""


def status(reviewed, capsys, *options):
    cli.main(["status", "--root", str(reviewed.root), *options])
    return capsys.readouterr().out.splitlines()[0]


def test_stamp_record_complete(reviewed, capsys):
    assert stamp(reviewed, capsys)[0] == 0
    folder = reviewed.root / reviewed.folder
    written = records.load_review(reviewed.root / "units/bowline/README.toml")
    run = records.load_run(folder)
    assert (written.run, written.digest, written.basis.id) == ("bowline-1", run.digest, run.basis)
    assert written.covered == ("README.md", "solution.md")
    assert [(row.claim, row.evidence, row.key, row.locator) for row in written.evidence] == [
        ("holds", "E1", "web:knots", "p. 1"),
        ("strength", "E5", "", ""),
    ]
    line = next(line for line in reviewed.article.split("\n") if line.startswith("**Status:**"))
    assert re.fullmatch(rf"\*\*Status:\*\* verified — \d{{4}}-\d{{2}}-\d{{2}} · Lens · `{run.digest[:12]}`", line)
    snapshot = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
    assert set(snapshot) == set(written.covered) | {"README.toml"}  # R41.13: the plan text, without [review]
    assert "It holds." in snapshot["README.md"]["text"]
    assert status(reviewed, capsys).startswith("verified ")


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ('mode = "full"', 'mode = "pre-check"', "(1) a `pre-check` run"),
        ('mode = "full"', 'mode = "editorial"', "(1) a `editorial` run"),
        ('family = "y"', 'family = "X"', "(3) the run says cross-family"),
        ('contaminated = "unknown"', 'contaminated = "yes"', "(3) the reviewer read files"),
        ('independence = "cross-family"', 'independence = "same-family-clean"', "(3) contaminated = unknown"),
        ("check_errors = 0", "check_errors = 2", "(4) `azvedi check` failed at the reviewed text: 2 error(s)"),
        (
            "check_errors = 0",
            'check_errors = 1\ncheck_findings = ["no marker.outcome part"]',
            "(4) `azvedi check` failed at the reviewed text: no marker.outcome part",
        ),
        ('"README.toml"]', '"README.toml", "solution.md"]', "(9) the answer file solution.md"),
        ("revealed_after_attempt = true", "revealed_after_attempt = false", "(9) no attempt"),
        (
            'locator = "p. 1"',
            'locator = "p. 9"',
            "(5) the claim 'holds' is not supported: the reviewer was never given",
        ),
        ("exit_status = 0", "exit_status = 1", "(7) the rerun 'load' ended with status 1"),
        ("got = 2.5", "got = 2.7", "(7) claim 'strength': 'load =' is 2.7, the article says 2.5"),
        ("got = 2.5", "got = nan", "(7) claim 'strength'"),
        ('execution = "load"', 'execution = "other"', "(7) the code behind the claim 'strength' was not rerun"),
    ],
)
def test_run_condition_refuses(reviewed, capsys, old, new, reason):
    reviewed.edit_run(old, new)
    before = reviewed.article
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert reason in printed
    assert reviewed.article == before
    assert "review" not in tomllib.loads((reviewed.root / "units/bowline/README.toml").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ("inventory_complete = true", "inventory_complete = false", "(5) the reviewer did not confirm"),
        ('outcome = "supports"', 'outcome = "partial"', "(5) the claim 'holds' is not supported"),
        ('outcome = "supports"', 'outcome = "contradicts"', "(5) a source contradicts the claim 'holds'"),
        ('evidence = "E1"', 'evidence = "E4"', "E4 is not enough for a claim of kind `definition`"),
        ('evidence = "E1"', 'evidence = "E6"', "cannot be accepted yet"),
        ('claim = "holds"', 'claim = "other"', "(5) the claim 'holds' is not supported: no evidence row"),
    ],
)
def test_result_condition_refuses(reviewed, capsys, old, new, reason):
    reviewed.edit_result(old, new)
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert reason in printed


@pytest.mark.parametrize(
    ("finding", "disposition", "reason"),
    [
        (("major", "false"), None, "(6) the major finding 'f1' has no disposition"),
        (("major", "false"), ("rejected", "author"), "(6) the disposition of 'f1' was written by the author"),
        (("major", "false"), ("fixed", "verifier"), "(6) 'f1' is marked fixed"),
        (("major", "true"), ("deferred", "verifier"), "(6) the blocking finding 'f1'"),
        (("major", "false"), ("rejected", "verifier"), ""),
        (("minor", "false"), None, ""),
    ],
)
def test_findings_need_triage(reviewed, capsys, finding, disposition, reason):
    text = FINDING.format(*finding) + (DISPOSITION.format(*disposition) if disposition else "")
    path = reviewed.root / reviewed.folder / "result.toml"
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")
    code, printed = stamp(reviewed, capsys)
    assert code == bool(reason)
    assert reason in printed


def test_a_value_not_filled_in_yet_cannot_stamp(reviewed, capsys):
    reviewed.project.edit("units/bowline/README.toml", "value = 2.5, ", "")
    reviewed.record()  # the run saw the plan as it is now
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "(7) claim 'strength': 'load =' is 2.5, and the plan has no value for it yet" in printed
    assert "review" not in tomllib.loads((reviewed.root / "units/bowline/README.toml").read_text(encoding="utf-8"))


def test_worker_level_run_cannot_stamp(reviewed, capsys):
    """R12.14: a worker-level run never stamps; the refusal names the engine and its level."""
    reviewed.edit_run('level = "verifier"', 'level = "worker"')
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "worker-level" in printed and "Lens" in printed
    assert "review" not in tomllib.loads((reviewed.root / "units/bowline/README.toml").read_text(encoding="utf-8"))


def test_run_without_reviewer_level_cannot_stamp(reviewed, capsys):
    """R12.14: a run record without a reviewer's level never stamps."""
    reviewed.edit_run(', level = "verifier", model = "m1"', "")
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "Lens" in printed and "level" in printed
    assert "review" not in tomllib.loads((reviewed.root / "units/bowline/README.toml").read_text(encoding="utf-8"))


def test_refuse_on_digest_mismatch(reviewed, capsys):
    reviewed.edit_article("It holds.", "It may hold.")
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "(2) the review saw digest" in printed


def test_refuse_report_without_driver_run(reviewed, capsys):
    (reviewed.root / reviewed.folder / "run.toml").unlink()
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "(1)" in printed


def test_unit_without_plan_is_refused(reviewed, capsys):
    (reviewed.root / "units/bowline/README.toml").unlink()
    reviewed.record()
    assert "has no plan" in stamp(reviewed, capsys)[1]


def test_run_id_is_not_a_path(reviewed, capsys):
    assert cli.main(["stamp", "../bowline-1", "--root", str(reviewed.root)]) == 2


def test_line_ends_of_the_article_are_kept(reviewed, capsys):
    article = reviewed.root / "units/bowline/README.md"
    article.write_bytes(article.read_bytes().replace(b"\n", b"\r\n"))
    assert stamp(reviewed, capsys)[0] == 0
    raw = article.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert status(reviewed, capsys).startswith("verified ")


def test_stamp_leaves_the_plan_byte_for_byte(reviewed, capsys):
    """R41.14: stamp replaces the text of [review] only; comments, line ends and tables after it stay."""
    path = reviewed.root / "units/bowline/README.toml"
    plan = path.read_text(encoding="utf-8")
    assert stamp(reviewed, capsys)[0] == 0
    stamped = path.read_text(encoding="utf-8")
    assert stamped.startswith(plan)  # the heading, the plan and its comments, byte for byte
    path.write_text(stamped + '\n[notes]\nused = "by hand"\n', encoding="utf-8")
    assert stamp(reviewed, capsys)[0] == 0  # a repeat stamp of the same run replaces [review] in place
    again = path.read_text(encoding="utf-8")
    assert again.startswith(plan)
    assert '[notes]\nused = "by hand"' in again  # the table after [review] stays


def test_a_repeated_stamp_keeps_what_follows_the_review(reviewed, capsys):
    """R41.14: the comment above the next table and the end of the file are not part of [review]."""
    path = reviewed.root / "units/bowline/README.toml"
    assert stamp(reviewed, capsys)[0] == 0
    first = path.read_text(encoding="utf-8")
    assert stamp(reviewed, capsys)[0] == 0
    assert path.read_text(encoding="utf-8") == first
    path.write_text(first + "\n# my notes\n[notes]\na = 1\n", encoding="utf-8")
    assert stamp(reviewed, capsys)[0] == 0
    assert path.read_text(encoding="utf-8") == first + "\n# my notes\n[notes]\na = 1\n"


def test_a_scattered_review_table_never_reaches_the_reviewer(reviewed):
    """R41.13: a [review] the scan cannot cut out whole is refused, not shown."""
    path = reviewed.root / "units/bowline/README.toml"
    path.write_text('review = { run = "x" }\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
    contract = study.load(reviewed.root / "study.toml")
    (unit,) = units.discover(reviewed.root, contract)
    with pytest.raises(schema.RecordError, match="is not one table"):
        records.plan_text(unit)


def test_a_review_line_inside_a_string_is_no_table(reviewed, capsys):
    """R41.14: the tables are found by a string-aware scan: a line [review] in a multi-line string is no table."""
    path = reviewed.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    text = text.replace('self_check = "tie it around a post"', 'self_check = """\n[review]\nfake\n"""')
    path.write_text(text, encoding="utf-8")
    reviewed.record()  # the plan changed: the run must review the new text
    assert stamp(reviewed, capsys)[0] == 0
    stamped = path.read_text(encoding="utf-8")
    assert '[review]\nfake\n"""' in stamped  # the string survived byte for byte
    written = records.load_review(path)  # the real table is the one stamp wrote
    assert written is not None and written.run == "bowline-1"


def test_a_crlf_data_file_keeps_its_line_ends(reviewed, capsys):
    """R41.14: stamp keeps the line ends of the data file, CRLF included."""
    path = reviewed.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8", newline="")
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
    reviewed.record()
    assert stamp(reviewed, capsys)[0] == 0
    raw = path.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert records.load_review(path) is not None


@pytest.mark.parametrize("path", ["README.md", "solution.md"])
def test_edit_after_stamp_derived(reviewed, capsys, path):
    stamp(reviewed, capsys)
    target = reviewed.root / "units/bowline" / path
    target.write_text(target.read_text(encoding="utf-8") + "\nMore.\n", encoding="utf-8")
    assert status(reviewed, capsys).startswith("changed-after-review ")


def test_generated_block_change_keeps_stamp(reviewed, capsys):
    reviewed.edit_article("A line.", "A line.\n\n<!-- azvedi:generated -->\n1\n<!-- /azvedi:generated -->")
    reviewed.record()
    stamp(reviewed, capsys)
    reviewed.edit_article("-->\n1\n", "-->\n2\n")
    assert status(reviewed, capsys).startswith("verified ")


def test_hand_written_line_is_no_stamp(reviewed, capsys):
    reviewed.edit_article("**Status:** draft", "**Status:** verified")
    assert status(reviewed, capsys).startswith("draft ")
    reviewed.edit_article(
        "**Status:** verified", "**Status:** verified — 2020-01-01 · x · `000000000000` · `bowline-1`"
    )
    assert status(reviewed, capsys).startswith("draft ")
    stamp(reviewed, capsys)
    digest12 = records.load_run(reviewed.root / reviewed.folder).digest[:12]
    reviewed.edit_article(f"`{digest12}`", "`" + "0" * 12 + "`")
    assert status(reviewed, capsys).startswith("draft ")


def test_restamp_basis_rebinds(reviewed, capsys):
    stamp(reviewed, capsys)
    root = str(reviewed.root)
    assert cli.main(["restamp", "units/bowline", "--basis", "--root", root]) == 1
    contract = reviewed.root / "study.toml"
    contract.write_text(
        contract.read_text(encoding="utf-8")
        + '\n[[units]]\nkind = "unit"\narticles = ["units/**/README.md"]\ndigest_exclude = [".*", "solution.md"]\n',
        encoding="utf-8",
    )
    capsys.readouterr()
    assert status(reviewed, capsys).startswith("digest-basis-changed ")
    assert cli.main(["restamp", "units/bowline", "--basis", "--root", root]) == 0
    capsys.readouterr()
    assert status(reviewed, capsys).startswith("verified ")
    assert records.load_review(reviewed.root / "units/bowline/README.toml").rebased_from


def test_restamp_basis_refused_on_content_change(reviewed, capsys):
    stamp(reviewed, capsys)
    reviewed.edit_article("It holds.", "It may hold.")
    assert cli.main(["restamp", "units/bowline", "--basis", "--root", str(reviewed.root)]) == 1
    assert "the text changed since the review" in capsys.readouterr().err


def test_refuse_hunk_without_disposition(desk, capsys):
    """R6.3: a change run whose tool-computed hunks include one without a disposition is refused naming the hunk."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", GOOD)  # the answer carries no hunk row
    assert review(desk, capsys, "--mode", "change")[0] == 0
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "(10) the hunk H1 (README.md) has no disposition" in printed


def test_refuse_unbounded_impact(desk, capsys):
    """R6.13: a change run whose result answers impact_bounded = no is refused, naming a full review."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    fresh_answers(desk, "I loop it.", answer_with(impact_bounded=False, hunk=[{"id": "H1", "outcome": "accepted"}]))
    assert review(desk, capsys, "--mode", "change")[0] == 0
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "(10)" in printed and "full" in printed


def test_stamp_rests_on_a_chain_of_runs(desk, capsys):
    """R6.18: a full run at X with a major finding marked fixed, and a change run to Y answering it.

    The stamp rests on the chain.
    """
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(result.read_text(encoding="utf-8") + FIXED_FINDING, encoding="utf-8")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    code, printed = change(
        desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}], previous=[{"id": "P1", "outcome": "resolved"}]
    )
    assert code == 0, printed
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 0, printed
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert written.digest == run_record(desk, "bowline-2")["digest"]
    assert not written.rejected and not written.deferred  # the fixed finding is settled, not kept


def test_refuse_broken_chain(desk, capsys):
    """R6.19: a change run whose base digest no earlier run reviewed is refused, naming condition 2 and the digest."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    path = desk.root / ".azvedi/reviews/bowline-2/run.toml"
    text = path.read_text(encoding="utf-8")
    head, sep, tail = text.partition("[base]\n")
    base = records.load_run(desk.root / ".azvedi/reviews/bowline-1").digest
    path.write_text(head + sep + tail.replace(f'digest = "{base}"', f'digest = "{"0" * 64}"', 1), encoding="utf-8")
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "(2)" in printed and "000000000000" in printed


def test_chain_takes_lowest_independence(desk, capsys):
    """R6.20: a cross-family full run followed by a same-family-clean change run.

    The stamp records same-family-clean, the lowest in the chain.
    """
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    path = desk.root / ".azvedi/reviews/bowline-2/run.toml"
    path.write_text(
        path.read_text(encoding="utf-8")
        .replace('independence = "cross-family"', 'independence = "same-family-clean"')
        .replace('contaminated = "unknown"', 'contaminated = "no"'),
        encoding="utf-8",
    )
    assert stamp(desk, capsys, "bowline-2")[0] == 0
    assert records.load_review(desk.root / "units/bowline/README.toml").independence == "same-family-clean"


@pytest.mark.parametrize("answer", [None, "open"])
def test_fixed_finding_needs_an_answer(desk, capsys, answer):
    """R6.21: a major finding marked fixed needs a later run that answers it resolved or obsolete.

    Silence and an `open` answer both refuse.
    """
    assert review(desk, capsys)[0] == 0
    result = desk.root / ".azvedi/reviews/bowline-1/result.toml"
    result.write_text(result.read_text(encoding="utf-8") + FIXED_FINDING, encoding="utf-8")
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    extra = {} if answer is None else {"previous": [{"id": "P1", "outcome": answer}]}
    code, printed = change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}], **extra)
    assert code == 0, printed
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "'f1'" in printed and "bowline-1" in printed


def test_affected_claim_needs_a_new_row(desk, capsys):
    """R6.22: a claim in the impact set of the change run needs a row of that run.

    An unaffected claim keeps its earlier row.
    """
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    weaker = {**RESULT, "source": [row for row in RESULT["source"] if row["claim"] == "strength"]}
    fresh_answers(desk, "I loop it.", "```json\n" + json.dumps(weaker) + "\n```\n")
    assert review(desk, capsys, "--mode", "change")[0] == 0
    code, printed = stamp(desk, capsys, "bowline-2")
    assert code == 1 and "the claim 'holds'" in printed and "claim 'strength'" not in printed


def test_section_requires_all_children(reviewed, capsys):
    root = reviewed.root
    contract = root / "study.toml"
    contract.write_text(
        contract.read_text(encoding="utf-8")
        + '\n[[units]]\nkind = "unit"\narticles = ["units/*/README.md"]\n'
        + '\n[[units]]\nkind = "section"\narticles = ["units/README.md"]\n',
        encoding="utf-8",
    )
    reviewed.project.write("units/README.md", "# Knots\n\n**Status:** draft\n")
    assert cli.main(["status", "units", "--root", str(root)]) == 0
    assert capsys.readouterr().out.startswith("draft ")
    reviewed.record_section()
    assert cli.main(["stamp", "knots-1", "--root", str(root)]) == 0
    capsys.readouterr()
    assert "children 0/1" in status(reviewed, capsys)
    stamp(reviewed, capsys)
    assert status(reviewed, capsys).startswith("verified ")


def late_chain(desk, capsys, place: str = "README.md:3") -> None:
    """Runs 1 to 4 of one unit: three change rounds, and a major, not blocking finding in the last one."""
    assert review(desk, capsys)[0] == 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "Tie it.", "Tie it around the post.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "A line takes 2.5.", "A line takes 2.5 kg.")
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": place, "text": "wrong"}
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}], finding=[finding])[0] == 0


def defer(desk, run: str, reason: str, finding: str = "f1") -> None:
    """The triage decision on a finding, appended to the run's result."""
    result = desk.root / f".azvedi/reviews/{run}/result.toml"
    result.write_text(
        result.read_text(encoding="utf-8")
        + f'\n[[disposition]]\nfinding = "{finding}"\ndecision = "deferred"\nreason = "{reason}"\nby = "verifier"\n',
        encoding="utf-8",
    )


def test_late_major_finding_may_be_deferred(desk, capsys):
    """R6.23: from the last round on, a major, not blocking finding deferred with a reason passes and is kept,
    when the line it names stood in the text an earlier run reviewed."""
    late_chain(desk, capsys)
    defer(desk, "bowline-4", "an edge case; it is recorded")
    code, printed = stamp(desk, capsys, "bowline-4")
    assert code == 0, printed
    written = records.load_review(desk.root / "units/bowline/README.toml")
    assert [row.id for row in written.deferred] == ["f1"]


def test_deferred_major_needs_a_reason(desk, capsys):
    """R6.23: a deferred major finding without a reason is refused, naming the finding and what is missing."""
    late_chain(desk, capsys)
    defer(desk, "bowline-4", " ")
    code, printed = stamp(desk, capsys, "bowline-4")
    assert code == 1 and "without a reason" in printed and "'f1'" in printed


def test_deferred_major_needs_the_last_round(desk, capsys):
    """R6.23: a finding made in an earlier round cannot be deferred; a decision on its P-id obeys the same rule."""
    finding = {"id": "f1", "severity": "major", "blocking": False, "place": "README.md:3", "text": "wrong"}
    desk.answers("I loop it.", answer_with(finding=[finding]))
    assert review(desk, capsys)[0] == 0  # bowline-1, full, round 0
    desk.edit("units/bowline/README.md", "It holds `web:knots`.", "It holds the knot `web:knots`.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "Tie it.", "Tie it around the post.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    desk.edit("units/bowline/README.md", "A line takes 2.5.", "A line takes 2.5 kg.")
    assert change(desk, capsys, hunk=[{"id": "H1", "outcome": "accepted"}])[0] == 0
    defer(desk, "bowline-4", "an edge case", finding="P1")  # a decision on the P-id, not on the run that made it
    code, printed = stamp(desk, capsys, "bowline-4")
    assert code == 1 and "before the last round" in printed and "'f1'" in printed


def test_deferred_major_on_new_text_is_refused(desk, capsys):
    """R6.23: a deferred major finding about text no earlier run read is refused: a finding about changed
    text is fixed. The place names the line of the run's snapshot, where the changed line stands."""
    late_chain(desk, capsys, place="README.md:13")
    defer(desk, "bowline-4", "an edge case")
    code, printed = stamp(desk, capsys, "bowline-4")
    assert code == 1 and "on new text" in printed and "'f1'" in printed
