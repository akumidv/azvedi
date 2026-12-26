from azvedi import cli


def test_status_words_from_catalogue(consumer, capsys):
    assert cli.main(["status", "--root", str(consumer)]) == 0
    rows = capsys.readouterr().out.splitlines()
    assert rows[-1] == "summary: draft 9, unmarked 1"
    leaf = next(row for row in rows if "tea/questions/00_basics/01_leaf" in row)
    assert leaf.startswith("draft ")
    assert "no stamp stands behind it" in leaf
    assert all(row.split()[0].isascii() for row in rows)
