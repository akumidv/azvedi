import tomllib

from azvedi.review import toml


def test_round_trip():
    record = {
        "text": 'a "quoted" \\ back\\slash\nand\ttab \x7f \x01',
        "cyrillic": "Узел «булинь»",
        "key with space": "ключ",
        "yes": True,
        "no": False,
        "number": 7,
        "ratio": -1.5e-07,
        "empty": [],
        "table": {"inner": {"deeper": {"list": [1, 2], "none": []}}, "name": "x"},
        "rows": [{"id": "a", "values": [{"label": "load =", "got": 2.5}]}, {"id": "b", "values": []}],
    }
    text = toml.dumps(record, "heading")
    assert text.startswith("# heading\n")
    assert "[[rows]]" in text
    assert tomllib.loads(text) == record
