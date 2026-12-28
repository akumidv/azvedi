import unicodedata

from azvedi.contract import study
from azvedi.similarity import bm25, port, propose


def _rank(text, documents, unit=None):
    return bm25.rank(port.Question(port.Point.DUPLICATE, text, unit), documents)


def test_lexical_default(project):
    contract = study.load(project.root / "study.toml")
    draft = project.write("drafts/idea.md", "How long to steep leaves in boiling water.\n")
    answer = propose.propose(str(draft), project.root, contract, port.Point.PLACEMENT)
    first = answer.proposals[0]
    assert (first.unit, first.rank, first.ranker, first.asserted_by) == ("units/tea", 1, "bm25", "model-proposed")
    assert [speaker.unit for speaker in first.speakers] == ["units/tea/black", "units/tea/green"]


def test_words_fold_case_form_and_yo():
    decomposed = unicodedata.normalize("NFD", "Ёлка")
    assert bm25.words(f"{decomposed}, ЁЖ_2 Straße") == ["елка", "еж", "2", "strasse"]


def test_rank_orders_equal_scores_by_unit_and_leaves_the_subject_out():
    documents = [port.Document(unit, "узел держит груз") for unit in ("c", "a", "self", "b")]
    ranked = _rank("Узел", documents, "self")
    assert [(proposal.unit, proposal.rank) for proposal in ranked] == [("a", 1), ("b", 2), ("c", 3)]
    assert len({proposal.score for proposal in ranked}) == 1
    assert ranked == _rank("Узел", list(reversed(documents)), "self")


def test_rank_prefers_the_rarer_word_and_drops_the_unrelated():
    documents = [
        port.Document("common", "rope rope"),
        port.Document("rare", "rope splice"),
        port.Document("other", "rope knot"),
        port.Document("unrelated", "tea"),
    ]
    ranked = _rank("rope splice", documents)
    assert ranked[0].unit == "rare"
    assert "unrelated" not in [proposal.unit for proposal in ranked]


def test_rank_of_nothing():
    assert _rank("rope", []) == []
    assert _rank("rope", [port.Document("empty", "")]) == []
    assert _rank("", [port.Document("a", "rope")]) == []
