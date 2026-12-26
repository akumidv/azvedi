import pytest

from azvedi.checks import run
from azvedi.contract import schema, study, units

ARTICLE = "units/bowline/README.md"
BRIEF = "units/bowline/brief.md"


def errors(project):
    report = run.run(project.root, study.load(project.root / "study.toml"))
    return [str(finding) for finding in report.findings if not finding.is_note]


def test_complete_unit_passes_without_practice_part(project):
    assert errors(project) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("## 3. Check yourself\n\nTie it.\n", "", "no marker.self-check part"),
        ("Tie it.\n", "", "(marker.self-check) is empty"),
        ("A line.", "<!-- later -->", "(marker.example) is empty"),
        ("**Status:** draft", "", "0 status lines"),
        ("**Status:** draft", "**Status:** draft\n\n**Status:** draft", "2 status lines"),
        ("**Status:** draft", "**Status:** drafty", "unknown status word"),
        ("<!-- azvedi:claim holds -->", "", "planned claim 'holds' has no"),
        ("It holds.", "It holds. <!-- azvedi:claim other -->", "README.md:11: claim 'other' is not planned"),
    ],
)
def test_article_defect_fails(project, old, new, expected):
    project.edit(ARTICLE, old, new)
    found = errors(project)
    assert len(found) == 1
    assert expected in found[0]


def test_status_line_in_a_fence_is_ignored(project):
    project.edit(ARTICLE, "A line.", "```text\n**Status:** draft\n```")
    assert errors(project) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('id = "holds"', 'id = "держит"', "claim[0].id = 'держит'"),
        ('kind = "definition"', 'kind = "guess"', "claim[0].kind = 'guess'"),
        ('outcome = "tie a bowline"', 'outcome = ""', "outcome: must not be empty"),
        ("```toml", "```text", "no ```toml block"),
        ('section = "explanation"', 'section = "explanation"\ndepends_on = ["x"]', "unknown claim 'x'"),
    ],
)
def test_brief_defect_fails(project, old, new, expected):
    project.edit(BRIEF, old, new)
    found = errors(project)
    assert len(found) == 1
    assert expected in found[0]


def test_author_family_is_optional_and_lower_case(project):
    project.edit(BRIEF, "schema = 1", 'schema = 1\nauthor_family = "human"')
    assert errors(project) == []
    project.edit(BRIEF, '"human"', '"Some Model"')
    assert "author_family = 'Some Model'" in errors(project)[0]


def test_duplicate_claim_id_fails(project):
    text = (project.root / BRIEF).read_text(encoding="utf-8")
    claim = text[text.index("[[claim]]") : text.rindex("```")]
    project.edit(BRIEF, claim, claim + "\n" + claim)
    assert errors(project) == ["ERROR units/bowline/brief.md: claim id 'holds' is declared 2 times"]


def test_unit_without_brief_is_counted_not_failed(consumer):
    report = run.run(consumer, study.load(consumer / "study.toml"))
    assert report.without_brief == 5
    assert not [finding for finding in report.findings if "marker." in finding.message]


def test_declared_prerequisite_must_be_linked(project):
    project.write("units/rope/README.md", "# Rope\n")
    project.edit(BRIEF, "prerequisites = []", 'prerequisites = ["units/rope"]')
    unit = [line for line in errors(project) if "bowline" in line]
    assert unit == [f"ERROR {ARTICLE}: no link to the prerequisite 'units/rope' that brief.md declares"]
    project.edit(ARTICLE, "**Prerequisites:** none", "**Prerequisites:** [Rope](../rope/README.md#rope)")
    assert not [line for line in errors(project) if "bowline" in line]


@pytest.mark.parametrize(
    ("claim", "execution", "expected"),
    [
        ('planned_evidence = "E5"', "", "plans E5 but names no execution"),
        ('planned_evidence = "E5"\nexecution = "run"', "", "unknown execution 'run'"),
        ('planned_evidence = "E5"\nexecution = "run"', 'expect = [{ label = "x =", value = 6.09 }]', ""),
        ('planned_evidence = "E5"\nexecution = "run"', 'expect = [{ label = "x =", value = "6" }]', "expected number"),
    ],
)
def test_computed_claim_names_its_run(project, claim, execution, expected):
    run_block = f'\n[[execution]]\nid = "run"\ncommand = "python x.py"\n{execution}\n' if execution else ""
    project.edit(BRIEF, 'planned_evidence = "E1"', claim)
    project.edit(BRIEF, 'section = "explanation"\n', f'section = "explanation"\n{run_block}')
    found = errors(project)
    assert len(found) == (1 if expected else 0)
    assert expected in "".join(found)


def test_fewer_expected_numbers_than_e5_claims_is_a_note(project):
    claims = "".join(
        f'[[claim]]\nid = "n{number}"\nkind = "computed"\noutcome_required = false\nplanned_evidence = "E5"\n'
        f'section = "example"\nexecution = "table"\n'
        for number in (1, 2)
    )
    row = '{ label = "a =", value = 1.0 }'
    run_block = f'[[execution]]\nid = "table"\ncommand = "x"\nexpect = [{row}]\n'
    project.edit(BRIEF, 'section = "explanation"\n', f'section = "explanation"\n{claims}{run_block}')
    contract = study.load(project.root / "study.toml")
    assert [str(finding) for finding in run.run(project.root, contract).findings] == [
        "note  units/bowline/brief.md: execution 'table' backs 2 E5 claims, but `expect` has 1"
    ]
    project.edit(BRIEF, f"[{row}]", f"[{row}, {row}]")
    assert run.run(project.root, contract).findings == ()


def test_new_unit_outside_the_legacy_list_needs_a_brief(consumer):
    contract = consumer / "study.toml"
    contract.write_text(contract.read_text(encoding="utf-8") + 'legacy_units = "old.txt"\n', encoding="utf-8")
    with pytest.raises(schema.RecordError, match=r"old\.txt, which does not exist"):
        run.run(consumer, study.load(contract))
    listed = [u.id for u in units.discover(consumer, study.load(contract)) if u.kind == "unit"]
    (consumer / "old.txt").write_text("# before azvedi\n" + "\n".join(listed[1:]), encoding="utf-8")
    messages = [str(f) for f in run.run(consumer, study.load(contract)).findings if "needs a brief.md" in f.message]
    assert messages == [f"ERROR {listed[0]}: a new unit needs a brief.md (it is not listed in old.txt)"]


def test_undeclared_marker_is_reported(project):
    project.write("study.toml", 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "ru" }\n')
    assert any("markers.self-check is not declared and no ru catalogue has it" in line for line in errors(project))
