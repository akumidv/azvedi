def test_list_by_state(library):
    library.book("study/a.pdf", title="First book", authors=["Ann Lee"], year=2001)
    library.book("study/b.pdf", title="Second book")
    library.update()
    library.edit('title = "Second book"', 'title = "Second book"\ntopics = []')
    library.edit(
        'state = "proposed"\nkind = "book"\ntitle = "Second', 'state = "accepted"\nkind = "book"\ntitle = "Second'
    )
    assert library.run("list", "--state", "proposed")[1] == (
        "proposed  book   lee-first-book-2001  First book (2001)  Ann Lee\n"
        f"  {library.study / 'a.pdf'}\nsummary: 1 work(s)\n"
    )
    assert library.run("list")[1].endswith("summary: 2 work(s)\n")
    assert library.run("hints")[1] == "summary: 0 hint(s)\n"


def test_list_general(library):
    library.book("study/a.pdf", title="First book")
    library.book("study/b.pdf", title="Second book")
    library.update()
    library.edit('state = "proposed"', 'state = "accepted"')
    library.edit('title = "First book"', 'title = "First book"\ntopics = ["t"]\ngeneral = true')
    library.edit("[topics]", '[topics]\nt = "T"')
    code, output = library.run("list", "--general")
    assert code == 0
    assert "First book" in output and "Second book" not in output
    assert output.splitlines()[0].endswith("  general")
    assert "First book" in library.run("list", "--general", "--topic", "t")[1]
    assert library.run("list", "--general", "--topic", "none")[0] == 2
    assert library.run("list", "--general", "--state", "proposed")[1].endswith("summary: 0 work(s)\n")
    assert "Second book" in library.run("list")[1]


def test_library_needs_no_contract(library, monkeypatch):
    monkeypatch.chdir(library.root)
    assert not (library.root / "study.toml").exists()
    assert library.run("list")[0] == 0
