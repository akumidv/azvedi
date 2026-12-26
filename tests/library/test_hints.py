import dataclasses

from azvedi.library import catalogue, hints


def listed(folders, at, topics):
    work = catalogue.Work("k", "accepted", "book", "T", topics=topics)
    file = catalogue.File("k", "a" * 64, 1, "pdf", at=at)
    names = {t: t for t in ("options", "risk", "python")}
    return catalogue.build([work], [file], names, folders)


def test_a_marked_work_gets_no_move_line():
    plain = listed({"disk:Algo": ["algo"]}, ("disk:Algo/General/a.pdf",), ("algo",))
    marked = dataclasses.replace(plain.works[0], general=True)
    assert hints.find(plain) == []
    assert hints.find(dataclasses.replace(plain, works=(marked,))) == hints.find(plain)


def test_better_folder():
    folders = {"disk:Options": ["options"], "disk:Options/Risk": ["options", "risk"], "study:All": ["options", "risk"]}
    found = hints.find(listed(folders, ("disk:Options/sub/a.pdf",), ("options", "risk")))
    assert found == ["move       disk:Options/sub/a.pdf -> disk:Options/Risk (shares: options, risk)"]
    folders = {"disk:Valuation": ["risk"], "disk:Excel": ["python"]}
    found = hints.find(listed(folders, ("disk:_inbox/a.pdf",), ("risk", "python")))
    assert found == ["move       disk:_inbox/a.pdf -> disk:Valuation (shares: risk)"]


def test_main_topic_beats_more_shared_topics():
    folders = {"disk:Excel": ["python", "options"], "disk:Valuation": ["risk"]}
    found = hints.find(listed(folders, ("disk:Excel/a.pdf",), ("risk", "python", "options")))
    assert found == ["move       disk:Excel/a.pdf -> disk:Valuation (shares: risk)"]


def test_tie_keeps_the_file_where_it_is():
    folders = {"disk:A": ["risk", "python"], "disk:B": ["risk", "options"]}
    assert hints.find(listed(folders, ("disk:B/a.pdf",), ("risk", "python", "options"))) == []


def test_inbox_matches_nothing_and_homeless_topic_is_reported_once():
    folders = {"disk:Options/": ["options"]}
    found = hints.find(listed(folders, ("disk:_inbox/a.pdf", "disk:Options/a.pdf"), ("options", "python")))
    assert found == [
        "move       disk:_inbox/a.pdf -> disk:Options (shares: options)",
        "no-folder  topic python: 1 file(s)",
    ]


def test_no_hint_across_places_or_on_a_tie():
    folders = {"disk:A": ["options"], "disk:B": ["risk"], "study:C": ["options", "risk"]}
    assert hints.find(listed(folders, ("disk:A/a.pdf",), ("options", "risk"))) == []
