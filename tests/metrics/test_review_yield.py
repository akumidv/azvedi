import json

FINDING = """
[[finding]]
id = "{name}"
severity = "{severity}"
blocking = false
place = "README.md:1, §"
text = "{name}"
"""
DECIDED = """
[[disposition]]
finding = "{name}"
decision = "{decision}"
reason = "r"
by = "verifier"
"""


def test_findings_and_what_became_of_them(project, capsys):
    first = FINDING.format(name="wrong", severity="major") + FINDING.format(name="style", severity="minor")
    first += FINDING.format(name="doubt", severity="minor") + DECIDED.format(name="wrong", decision="fixed")
    first += DECIDED.format(name="style", decision="rejected")
    project.run(1, result=first)
    project.run(2, mode="change")
    project.run(3, mode="change", result=FINDING.format(name="late-one", severity="major"))
    code, out, err = project.metrics(capsys, "review", "--json")
    assert code == 0, err
    report = json.loads(out)
    (unit,) = report["units"]
    assert unit["unit"] == "knots/bowline"
    assert (unit["runs"], unit["full_runs"], unit["rounds"], unit["engines"]) == (3, 1, 3, ["lens"])
    assert (unit["major"], unit["minor"], unit["blocking"]) == (2, 2, 0)
    assert [unit[name] for name in ("fixed", "rejected", "deferred", "undecided")] == [1, 1, 0, 2]
    assert (unit["late"], unit["open"], unit["stamped"]) == (1, 3, "")
    code, out, _ = project.metrics(capsys, "review")
    assert code == 0
    assert "not stamped" in out


def test_a_later_full_review_supersedes_what_waited(project, capsys):
    project.run(1, result=FINDING.format(name="old", severity="major"))
    project.run(2, result=FINDING.format(name="new", severity="minor"))
    code, out, err = project.metrics(capsys, "review", "--json")
    assert code == 0, err
    (unit,) = json.loads(out)["units"]
    assert (unit["undecided"], unit["open"], unit["rounds"]) == (2, 1, 1)


def test_no_reviews(project, capsys):
    code, out, _ = project.metrics(capsys, "review")
    assert code == 0
    assert out.startswith("total: units 0")


def test_broken_run_record(project, capsys):
    folder = project.run(1)
    (folder / "run.toml").write_text("schema = ", encoding="utf-8")
    code, _, err = project.metrics(capsys, "review")
    assert code == 2
    assert "run.toml" in err
