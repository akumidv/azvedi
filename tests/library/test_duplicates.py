from azvedi.library import duplicates

ISBN = "9780306406157"


def test_signals(library):
    library.book("study/a/copy.pdf", title="Copied once")
    (library.study / "b.pdf").write_bytes((library.study / "a" / "copy.pdf").read_bytes())
    library.book("study/hull.pdf", title="Options, Futures and Other Derivatives", isbn=[ISBN])
    library.book("disk/x/hull-9.epub", title="Options Futures and Other Derivatives", isbn=["0306406152"])
    library.book("disk/y/series.pdf", title="Advances in Cryptography", isbn=[ISBN])
    library.update()
    code, output = library.run("duplicates")
    assert code == 0
    lines = output.splitlines()
    assert lines == [
        "same-file     copied-once: study:a/copy.pdf, study:b.pdf (same sha256, redundant in study)",
        "same-edition  options-futures-and-other-derivatives <-> options-futures-and-other-derivatives-2 "
        f"(isbn {ISBN}, similar titles)",
        "summary: 2 candidate(s)",
    ]


def test_copies_in_two_places_are_normal(library):
    library.book("study/a.pdf", title="One title")
    (library.disk / "a.pdf").write_bytes((library.study / "a.pdf").read_bytes())
    library.update()
    assert library.run("duplicates")[1] == "summary: 0 candidate(s)\n"


def test_same_text(library):
    library.book("study/a.pdf", title="First name", text="ok", sketch=list(range(100)))
    library.book("study/b.pdf", title="Second name", text="ok", sketch=list(range(2, 102)))
    library.book("study/c.pdf", title="Third name", text="ok", sketch=list(range(60, 160)))
    library.update()
    output = library.run("duplicates")[1]
    assert "same-text     first-name <-> second-name (96% of the middle pages in common)" in output
    assert "summary: 1 candidate(s)" in output
    (library.cache / "library-sketch.json").unlink()
    assert "text of 3 file(s) was not compared" in library.run("duplicates")[1]


def test_titles():
    assert duplicates.similar_titles("Python for Finance", "Python for Finance: Mastering Data-Driven Finance")
    assert not duplicates.similar_titles("Python", "Python Cookbook")
    assert not duplicates.similar_titles("Опционы и фьючерсы Python", "Options and futures Python")
    assert not duplicates.similar_titles("Calculus volume 1", "Calculus volume 2")
