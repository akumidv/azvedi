import pytest

from azvedi.contract import schema, study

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
