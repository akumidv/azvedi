import json
import re

import pytest

from azvedi import cli
from azvedi.review import records

FINDING = '\n[[finding]]\nid = "f1"\nseverity = "{}"\nblocking = {}\nplace = "README.md:1"\ntext = "wrong"\n'
DISPOSITION = '\n[[disposition]]\nfinding = "f1"\ndecision = "{}"\nreason = "r"\nby = "{}"\n'


def stamp(reviewed, capsys):
    code = cli.main(["stamp", "bowline-1", "--root", str(reviewed.root)])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def status(reviewed, capsys, *options):
    cli.main(["status", "--root", str(reviewed.root), *options])
    return capsys.readouterr().out.splitlines()[0]


def test_stamp_record_complete(reviewed, capsys):
    assert stamp(reviewed, capsys)[0] == 0
    folder = reviewed.root / reviewed.folder
    written = records.load_review(reviewed.root / "units/bowline/README.toml")
    run = records.load_run(folder)
    assert (written.run, written.digest, written.basis.id) == ("bowline-1", run.digest, run.basis)
    assert written.covered == ("README.md", "brief.md", "solution.md")
    assert [(row.claim, row.evidence, row.key, row.locator) for row in written.evidence] == [
        ("holds", "E1", "web:knots", "p. 1"),
        ("strength", "E5", "", ""),
    ]
    line = next(line for line in reviewed.article.split("\n") if line.startswith("**Status:**"))
    assert re.fullmatch(rf"\*\*Status:\*\* verified — \d{{4}}-\d{{2}}-\d{{2}} · Lens · `{run.digest[:12]}`", line)
    snapshot = json.loads((folder / "snapshot.json").read_text(encoding="utf-8"))
    assert set(snapshot) == set(written.covered)
    assert "It holds." in snapshot["README.md"]["text"]
    assert status(reviewed, capsys).startswith("verified ")


@pytest.mark.parametrize(
    ("old", "new", "reason"),
    [
        ('mode = "full"', 'mode = "pre-check"', "(1) a `pre-check` run"),
        ('mode = "full"', 'mode = "change"', "(1) a `change` run"),
        ('family = "y"', 'family = "X"', "(3) the run says cross-family"),
        ('contaminated = "unknown"', 'contaminated = "yes"', "(3) the reviewer read files"),
        ('independence = "cross-family"', 'independence = "same-family-clean"', "(3) contaminated = unknown"),
        ("check_errors = 0", "check_errors = 2", "(4) `azvedi check` failed at the reviewed text: 2 error(s)"),
        (
            "check_errors = 0",
            'check_errors = 1\ncheck_findings = ["no marker.outcome part"]',
            "(4) `azvedi check` failed at the reviewed text: no marker.outcome part",
        ),
        ('"brief.md"]', '"brief.md", "solution.md"]', "(9) the answer file solution.md"),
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
    assert not (reviewed.root / "units/bowline/README.toml").exists()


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


def test_worker_level_run_cannot_stamp(reviewed, capsys):
    """R12.14: a worker-level run never stamps; the refusal names the engine and its level."""
    reviewed.edit_run('level = "verifier"', 'level = "worker"')
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "worker-level" in printed and "Lens" in printed
    assert not (reviewed.root / "units/bowline/README.toml").exists()


def test_run_without_reviewer_level_cannot_stamp(reviewed, capsys):
    """R12.14: a run record without a reviewer's level never stamps."""
    reviewed.edit_run(', level = "verifier", model = "m1"', "")
    code, printed = stamp(reviewed, capsys)
    assert code == 1
    assert "Lens" in printed and "level" in printed
    assert not (reviewed.root / "units/bowline/README.toml").exists()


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


def test_unit_without_brief_is_refused(reviewed, capsys):
    (reviewed.root / "units/bowline/brief.md").unlink()
    reviewed.record()
    assert "has no brief.md" in stamp(reviewed, capsys)[1]


def test_run_id_is_not_a_path(reviewed, capsys):
    assert cli.main(["stamp", "../bowline-1", "--root", str(reviewed.root)]) == 2


def test_line_ends_of_the_article_are_kept(reviewed, capsys):
    article = reviewed.root / "units/bowline/README.md"
    article.write_bytes(article.read_bytes().replace(b"\n", b"\r\n"))
    assert stamp(reviewed, capsys)[0] == 0
    raw = article.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert status(reviewed, capsys).startswith("verified ")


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
