import pytest

from azvedi.checks import run
from azvedi.contract import schema, study, units

ARTICLE = "units/bowline/README.md"
PLAN = "units/bowline/README.toml"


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
        ("[plan]", "[plan", "is not valid TOML"),
        ('section = "explanation"', 'section = "explanation"\ndepends_on = ["x"]', "unknown claim 'x'"),
    ],
)
def test_plan_defect_fails(project, old, new, expected):
    project.edit(PLAN, old, new)
    found = errors(project)
    assert len(found) == 1
    assert expected in found[0]


def test_author_family_is_optional_and_lower_case(project):
    project.edit(PLAN, "schema = 1", 'schema = 1\nauthor_family = "human"')
    assert errors(project) == []
    project.edit(PLAN, '"human"', '"Some Model"')
    assert "author_family = 'Some Model'" in errors(project)[0]


def test_duplicate_claim_id_fails(project):
    text = (project.root / PLAN).read_text(encoding="utf-8")
    claim = text[text.index("[[plan.claim]]") :]
    project.edit(PLAN, claim, claim + "\n" + claim)
    assert errors(project) == ["ERROR units/bowline/README.toml: claim id 'holds' is declared 2 times"]


def test_unit_without_plan_is_counted_not_failed(consumer):
    report = run.run(consumer, study.load(consumer / "study.toml"))
    assert report.without_plan == 5
    assert not [finding for finding in report.findings if "marker." in finding.message]


def test_declared_prerequisite_must_be_linked(project):
    project.write("units/rope/README.md", "# Rope\n")
    project.edit(PLAN, "prerequisites = []", 'prerequisites = ["units/rope"]')
    unit = [line for line in errors(project) if "bowline" in line]
    assert unit == [f"ERROR {ARTICLE}: no link to the prerequisite 'units/rope' that {PLAN} declares"]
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
    run_block = f'\n[[plan.execution]]\nid = "run"\ncommand = "python x.py"\n{execution}\n' if execution else ""
    project.edit(PLAN, 'planned_evidence = "E1"', claim)
    project.edit(PLAN, 'kind = "definition"', 'kind = "computed"')  # the kind that allows E5
    project.edit(PLAN, 'section = "explanation"\n', f'section = "explanation"\n{run_block}')
    found = errors(project)
    assert len(found) == (1 if expected else 0)
    assert expected in "".join(found)


def test_claim_sources_are_cited(project):
    project.edit(ARTICLE, "It holds.", "It holds `web:knots`.")
    keys = '["web:knots", "doi:abc", "web:uncited.example/guide", "knots-guide"]'
    project.edit(PLAN, 'planned_evidence = "E1"', f'planned_evidence = "E1"\nsources = {keys}')
    assert errors(project) == [
        "ERROR units/bowline/README.toml: claim 'holds' names the malformed source key 'doi:abc'",
        "ERROR units/bowline/README.toml: claim 'holds' names the malformed source key 'knots-guide'",
        "ERROR units/bowline/README.toml: claim 'holds' names the source key "
        "'web:uncited.example/guide', which the article does not cite",
    ]


def test_claim_sources_compare_as_the_project_compares_them(project):
    project.edit(ARTICLE, "It holds.", "It holds `web:Knots` and `lib:book@ru`.")
    project.edit(PLAN, 'planned_evidence = "E1"', 'planned_evidence = "E1"\nsources = ["web:knots", "lib:book@en"]')
    environ = {"XDG_CONFIG_HOME": str(project.root / "nowhere")}  # no library on this machine, whatever it is
    found = [
        str(finding)
        for finding in run.run(project.root, study.load(project.root / "study.toml"), environ=environ).findings
        if not finding.is_note
    ]
    assert found == [
        "ERROR units/bowline/README.toml: claim 'holds' names the source key 'lib:book@en', "
        "which the article does not cite"
    ]  # letter case is one key; a lib format is part of it


def test_claims_without_sources_are_one_note(project):
    project.edit(
        PLAN,
        'section = "explanation"\n',
        'section = "explanation"\n\n[[plan.claim]]\nid = "other"\nstatement = "s"\nkind = "definition"\n'
        'outcome_required = false\nplanned_evidence = "E6"\nsection = "explanation"\n',
    )
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    assert [str(finding) for finding in found if finding.is_note] == [
        "note  units/bowline/README.toml: claims 'holds', 'other' planned at E1-E3 or E6 name no sources"
    ]
    assert not [finding for finding in found if not finding.is_note]


def test_e4_claims_need_no_sources(project):
    project.edit(PLAN, 'planned_evidence = "E1"', 'planned_evidence = "E4"')
    project.edit(PLAN, 'kind = "definition"', 'kind = "computed"')  # the kind that allows E4
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    assert not [finding for finding in found if finding.is_note]


def test_planned_evidence_must_fit_the_kind(project):
    """R29.11: a required claim's planned evidence must fit its kind; E6, which the gate cannot accept yet,
    gets a note."""
    project.edit(PLAN, 'kind = "definition"', 'kind = "inference"')
    project.edit(PLAN, 'planned_evidence = "E1"', 'planned_evidence = "E5"')
    project.edit(
        PLAN,
        'section = "explanation"\n',
        'section = "explanation"\nexecution = "run"\n\n[[plan.execution]]\nid = "run"\ncommand = "python x.py"\n'
        'expect = [{ label = "x =", value = 1.0 }]\n',
    )
    assert errors(project) == [
        "ERROR units/bowline/README.toml: claim 'holds' of kind 'inference' is planned at E5, "
        "which the kind does not allow: E1, E2, E3, E4"
    ]
    project.edit(PLAN, 'planned_evidence = "E5"', 'planned_evidence = "E6"')
    project.edit(PLAN, 'kind = "inference"', 'kind = "definition"')  # the kind that allows E6
    notes = [
        str(finding)
        for finding in run.run(project.root, study.load(project.root / "study.toml")).findings
        if finding.is_note and "cannot accept" in finding.message
    ]
    assert notes == [
        "note  units/bowline/README.toml: claim 'holds' is planned at E6, which the gate cannot accept yet"
    ]


def test_missing_copies_are_one_note(project):
    """R29.12: one note per unit names the cited keys with no local copy, in a claim or not; without a library
    on this machine `lib:` keys are left out."""
    project.edit(ARTICLE, "tie a bowline.", "tie a bowline; see `web:knots.example/guide` and `lib:book`.")
    environ = {"XDG_CONFIG_HOME": str(project.root / "nowhere")}  # no library on this machine
    notes = [
        str(finding)
        for finding in run.run(project.root, study.load(project.root / "study.toml"), environ=environ).findings
        if "local copies" in str(finding)
    ]
    assert notes == [
        "note  units/bowline/README.md: a review will ask for local copies of web:knots.example/guide: "
        "sources/manifest.json has none"
    ]


def test_fewer_expected_numbers_than_e5_claims_is_a_note(project):
    claims = "".join(
        f'[[plan.claim]]\nid = "n{number}"\nstatement = "s"\nkind = "computed"\noutcome_required = false\n'
        f'planned_evidence = "E5"\nsection = "example"\nexecution = "table"\n'
        for number in (1, 2)
    )
    row = '{ label = "a =", value = 1.0 }'
    run_block = f'[[plan.execution]]\nid = "table"\ncommand = "x"\nexpect = [{row}]\n'
    project.edit(PLAN, 'section = "explanation"\n', f'section = "explanation"\n{claims}{run_block}')
    contract = study.load(project.root / "study.toml")
    assert [str(finding) for finding in run.run(project.root, contract).findings] == [
        "note  units/bowline/README.toml: claims 'holds' planned at E1-E3 or E6 name no sources",
        "note  units/bowline/README.toml: execution 'table' backs 2 E5 claims, but `expect` has 1",
    ]
    project.edit(PLAN, f"[{row}]", f"[{row}, {row}]")
    assert [str(finding) for finding in run.run(project.root, contract).findings] == [
        "note  units/bowline/README.toml: claims 'holds' planned at E1-E3 or E6 name no sources"
    ]


def test_new_unit_outside_the_legacy_list_needs_a_plan(consumer):
    contract = consumer / "study.toml"
    contract.write_text(contract.read_text(encoding="utf-8") + 'legacy_units = "old.txt"\n', encoding="utf-8")
    with pytest.raises(schema.RecordError, match=r"old\.txt, which does not exist"):
        run.run(consumer, study.load(contract))
    listed = [u.id for u in units.discover(consumer, study.load(contract)) if u.kind == "unit"]
    (consumer / "old.txt").write_text("# before azvedi\n" + "\n".join(listed[1:]), encoding="utf-8")
    messages = [str(f) for f in run.run(consumer, study.load(contract)).findings if "needs a plan" in f.message]
    assert messages == [
        f"ERROR {listed[0]}: a new unit needs a plan ([plan] in its data file), and it is not listed in old.txt"
    ]


def test_undeclared_marker_is_reported(project):
    project.write("study.toml", 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "ru" }\n')
    assert any("markers.self-check is not declared and no ru catalogue has it" in line for line in errors(project))


def test_claims_without_a_statement_are_one_note(project):
    project.edit(PLAN, 'statement = "The knot holds under load."\n', "")
    project.edit(
        PLAN,
        'section = "explanation"\n',
        'section = "explanation"\n\n[[plan.claim]]\nid = "other"\nkind = "definition"\n'
        'outcome_required = false\nplanned_evidence = "E4"\nsection = "explanation"\n',
    )
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    assert [str(finding) for finding in found if "statement" in finding.message] == [
        "note  units/bowline/README.toml: claims 'holds', 'other' have no statement"
    ]
    assert not [finding for finding in found if not finding.is_note]


def test_a_value_not_filled_in_yet_is_an_error_and_the_plan_is_still_checked(project):
    project.edit(
        PLAN,
        'section = "explanation"\n',
        'section = "explanation"\n\n[[plan.execution]]\nid = "run"\ncommand = "python x.py"\n'
        'expect = [{ label = "x =" }, { label = "y =", value = 1.0 }]\n',
    )
    project.edit(ARTICLE, "<!-- azvedi:claim holds -->", "")
    assert errors(project) == [
        "ERROR units/bowline/README.md: planned claim 'holds' has no <!-- azvedi:claim holds --> marker",
        "ERROR units/bowline/README.toml: execution 'run': label 'x =' has no value yet; "
        "take it from the program's output",
    ]


def add_topics(project, *topics):
    blocks = "".join(f"\n[[plan.topic]]\n{topic}\n" for topic in topics)
    project.edit(PLAN, 'section = "explanation"\n', f'section = "explanation"\n{blocks}')


def findings(project):
    report = run.run(project.root, study.load(project.root / "study.toml"))
    return [str(finding) for finding in report.findings if "topic" in finding.message]


HELD = 'topic = "Holding"\ntreat = "required"\nclaims = ["holds"]'


@pytest.mark.parametrize(
    ("topic", "expected"),
    [
        (
            'topic = "Length"\ntreat = "required"',
            "topic 'Length' is required but names no claim: name one in `claims`, or choose another `treat`",
        ),
        ('topic = "Length"\ntreat = "brief"\nclaims = ["x"]', "topic 'Length' names the unknown claim 'x'"),
        ('topic = "Length"\ntreat = "elsewhere"', "topic 'Length' is treated elsewhere but names no `unit`"),
        ('topic = "Length"\ntreat = "left-out"', "topic 'Length' is left out but gives no `why`"),
    ],
)
def test_topic_defect_fails(project, topic, expected):
    add_topics(project, HELD, topic)
    assert findings(project) == [f"ERROR {PLAN}: {expected}"]


@pytest.mark.parametrize(
    "topic",
    [
        'topic = "Length"\ntreat = "brief"',
        'topic = "Length"\ntreat = "left-out"\nwhy = "out of scope"',
    ],
)
def test_topic_that_needs_no_claim_is_silent(project, topic):
    add_topics(project, HELD, topic)
    assert findings(project) == []


def test_topic_unit_that_does_not_exist_is_a_note(project):
    add_topics(project, HELD, 'topic = "Length"\ntreat = "elsewhere"\nunit = "units/rope"')
    assert findings(project) == [f"note  {PLAN}: topic 'Length': 'units/rope' is not an existing unit (a gap)"]
    project.write("units/rope/README.md", "# Rope\n")
    assert findings(project) == []


def test_topic_unit_is_resolved_through_aliases(project):
    project.write("units/rope/README.md", "# Rope\n")
    contract = (project.root / "study.toml").read_text(encoding="utf-8")
    project.write("study.toml", f'{contract}\n[aliases]\n"units/cord" = "units/rope"\n')
    add_topics(project, HELD, 'topic = "Length"\ntreat = "elsewhere"\nunit = "units/cord"')
    assert findings(project) == []


def test_claims_no_topic_names_are_one_note(project):
    project.edit(
        PLAN,
        'section = "explanation"\n',
        'section = "explanation"\n\n[[plan.claim]]\nid = "other"\nstatement = "s"\nkind = "definition"\n'
        'outcome_required = false\nplanned_evidence = "E4"\nsection = "explanation"\n',
    )
    project.edit(
        PLAN,
        'planned_evidence = "E4"\nsection = "explanation"\n',
        'planned_evidence = "E4"\nsection = "explanation"\n\n[[plan.topic]]\ntopic = "Length"\ntreat = "brief"\n',
    )
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    assert [str(finding) for finding in found if "topic" in finding.message] == [
        f"note  {PLAN}: claims 'holds', 'other' are named by no topic"
    ]


def test_plan_with_only_theses_gives_no_topic_finding(project):
    project.edit(PLAN, "prerequisites = []", 'prerequisites = []\ntheses = ["It holds: memory."]')
    assert errors(project) == []
    assert findings(project) == []
