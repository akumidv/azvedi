import pytest

from azvedi.contract import schema, skeleton, study

MINIMAL = {"schema": 1, "goal": {"kind": "learn"}, "language": {"texts": "en"}}


def test_minimal_contract_defaults():
    contract = study.parse(MINIMAL)
    assert contract.units == (
        study.UnitGroup("unit", ("units/**/README.md",), (".*", "_*"), (".*", "__pycache__"), ("solution*",)),
    )
    assert contract.status_words == {"draft": "draft", "verified": "verified"}
    assert contract.markers["self-check"] == ("## Check yourself",)
    assert contract.rubric_for_all


def test_render_slug_default():
    assert schema.validated(MINIMAL, "study", "x")["render"] == {"slug": "github"}


def test_rules_default_empty_and_carry_the_list():
    assert study.parse(MINIMAL).rules == ()
    assert study.parse({**MINIMAL, "review": {"rules": ["_rules/review.md"]}}).rules == ("_rules/review.md",)


def test_work_defaults_empty_and_carries_the_list():
    default = study.parse(MINIMAL).work
    assert (default.review, default.retry_minutes) == ((), 30)
    chosen = study.parse({**MINIMAL, "work": {"review": ["lens:m1"], "retry_minutes": 5}}).work
    assert (chosen.review, chosen.retry_minutes) == (("lens:m1",), 5)


def test_work_takes_no_other_key():
    with pytest.raises(schema.RecordError, match=r"work.quote-card: unknown field"):
        study.parse({**MINIMAL, "work": {"quote-card": ["own"]}})


def test_one_status_word_keeps_the_other_default():
    assert study.parse({**MINIMAL, "status": {"draft": "черновик"}}).status_words["verified"] == "verified"


def test_unknown_schema_refused():
    with pytest.raises(schema.RecordError, match="schema = 99"):
        study.parse({**MINIMAL, "schema": 99})


def test_invalid_goal_kind():
    with pytest.raises(schema.RecordError, match=r"goal.kind = 'vacation'.*learn\|exam\|interview\|field-entry"):
        study.parse({**MINIMAL, "goal": {"kind": "vacation"}})


def test_every_problem_is_listed():
    with pytest.raises(schema.RecordError) as caught:
        study.parse({"schema": 1, "goal": {}, "language": {"texts": 5}, "colour": 1})
    for part in ("goal.kind: required", "language.texts = 5", "colour: unknown field"):
        assert part in str(caught.value)


def test_language_without_catalogue_gets_no_english_markers():
    assert study.parse({**MINIMAL, "language": {"texts": "ru"}}).markers == {}


def test_browser_defaults_to_empty_and_carries_a_name():
    assert study.parse(MINIMAL).sources.browser == ""
    assert study.parse({**MINIMAL, "sources": {"browser": "chrome"}}).sources.browser == "chrome"


def test_labels_default_from_the_language_catalogue():
    assert study.parse(MINIMAL).labels == study.Labels("not verified", "indirect", "none")
    assert study.parse({**MINIMAL, "labels": {"unverified": "не читано"}}).labels == study.Labels(
        "не читано", "indirect", "none"
    )


def test_a_language_without_catalogue_and_without_labels_keeps_none():
    assert study.parse({**MINIMAL, "language": {"texts": "ru"}}).labels == study.Labels()
    ru = study.parse({**MINIMAL, "language": {"texts": "ru"}, "labels": {"indirect": "из вторых рук"}})
    assert ru.labels == study.Labels("", "из вторых рук")


def test_engine_carries_level_model_and_effort():
    engines = {"lens": {"family": "y", "level": "verifier", "model": "m1", "effort": "medium", "command": ["run"]}}
    (engine,) = study.parse({**MINIMAL, "engines": engines}).engines
    assert (engine.name, engine.family, engine.level, engine.model, engine.effort) == (
        "lens",
        "y",
        "verifier",
        "m1",
        "medium",
    )


def test_engine_level_model_effort_are_empty_when_absent():
    (engine,) = study.parse({**MINIMAL, "engines": {"lens": {"family": "y", "command": ["run"]}}}).engines
    assert (engine.level, engine.model, engine.effort) == ("", "", "")


def test_engine_with_a_foreign_level_refused():
    engines = {"lens": {"family": "y", "level": "strong", "command": ["run"]}}
    with pytest.raises(schema.RecordError, match="level"):
        study.parse({**MINIMAL, "engines": engines})


PLAN_TEXT = """[plan]
schema = 1
outcome = "o"
prerequisites = []
example = "e"
self_check = "s"

[[plan.claim]]
id = "holds"
statement = "It holds."
kind = "definition"
outcome_required = true
planned_evidence = "E1"
section = "explanation"

[[plan.execution]]
id = "run"
command = "python x.py"
expect = [{ label = "x =" }]
"""


def test_claim_statement_is_read_and_empty_when_absent():
    assert skeleton.parse(PLAN_TEXT, "p").claims[0].statement == "It holds."
    assert skeleton.parse(PLAN_TEXT.replace('statement = "It holds."\n', ""), "p").claims[0].statement == ""


def test_an_empty_claim_statement_is_refused():
    with pytest.raises(schema.RecordError, match="statement"):
        skeleton.parse(PLAN_TEXT.replace('"It holds."', '""'), "p")


def test_an_expected_value_may_wait_for_the_code():
    assert skeleton.parse(PLAN_TEXT, "p").expected["run"] == (skeleton.Expectation("x =", None, 0),)


def test_a_topic_is_read_and_its_absent_fields_are_empty():
    text = PLAN_TEXT + '\n[[plan.topic]]\ntopic = "Length"\ntreat = "brief"\n'
    assert skeleton.parse(text, "p").topics == (skeleton.Topic("Length", "brief", (), "", "", ""),)
    assert skeleton.parse(PLAN_TEXT, "p").topics == ()


@pytest.mark.parametrize(
    ("topic", "expected"),
    [
        ('topic = "Length"\ntreat = "maybe"', "treat = 'maybe'"),
        ('topic = "Length"', "treat: required field is missing"),
        ('topic = ""\ntreat = "brief"', "topic: must not be empty"),
        ('topic = "Length"\ntreat = "brief"\nlead = ""', "lead: must not be empty"),
        ('topic = "Length"\ntreat = "brief"\nsource = "x"', "source: unknown field"),
    ],
)
def test_a_malformed_topic_is_refused(topic, expected):
    with pytest.raises(schema.RecordError, match=expected):
        skeleton.parse(f"{PLAN_TEXT}\n[[plan.topic]]\n{topic}\n", "p")


def test_ladder_and_learner_state():
    head = {"schema": 1, "goal": {"kind": "learn"}, "language": {"texts": "en"}}
    plain = study.parse(head)
    assert (plain.ladder, plain.learner_state) == ((3, 7, 14, 30, 60, 120), "")
    chosen = study.parse({**head, "plan": {"ladder": [1, 5], "learner_state": "reader/state.json"}})
    assert (chosen.ladder, chosen.learner_state) == ((1, 5), "reader/state.json")
    for plan in ({"ladder": [3, 3]}, {"ladder": [7, 3]}, {"ladder": [0]}, {"ladder": []}, {"learner_state": "/x.json"}):
        with pytest.raises(schema.RecordError, match=r"plan\."):
            study.parse({**head, "plan": plan})
