import json

ARTICLE = """# Bowline

See https://knots.example.org/free and `doi:10.1000/knot` (https://doi.org/10.1000/knot).
Again `doi:10.1000/knot`, a broken `arxiv:12` and https://пример.example/узел.

- A paper, https://mirror.example.org/paper,
  under `doi:10.1000/knot`.
- Another, https://loose.example.org/paper,
  with nothing.

```
https://in.code.example/x
```

## Sources

1. [Rope](https://rope.example.org/book) `web:rope.example.org/book`
2. Indirect: [Hitch](https://hitch.example.org/a) `web:hitch.example.org/a`
"""
PLAN = """[plan]
schema = 1
outcome = "tie it"
prerequisites = []
example = "a line"
self_check = "tie it"

[[plan.claim]]
id = "holds"
statement = "It holds."
kind = "definition"
outcome_required = true
planned_evidence = "E1"
section = "explanation"
"""


def test_what_the_articles_rest_on(project, capsys):
    project.article(ARTICLE)
    (project.unit / "README.toml").write_text(PLAN, encoding="utf-8")
    out = project.root.parent / "sources.jsonl"
    code, text, err = project.metrics(capsys, "sources", "--json", "--out", out)
    assert code == 0, err
    report = json.loads(text)
    assert [(row["scheme"], row["keys"], row["citations"]) for row in report["schemes"]] == [
        ("doi", 1, 3),
        ("arxiv", 1, 1),
        ("web", 2, 2),
    ]
    assert report["malformed"] == [{"unit": "knots/bowline", "key": "arxiv:12"}]
    assert [row["address"] for row in report["bare_addresses"]] == [
        "https://knots.example.org/free",
        "https://пример.example/узел",
        "https://loose.example.org/paper",
    ]
    assert report["planned_evidence"] == {"E1": 1}
    assert report["accepted_evidence"] == {}
    assert sum(report["not_read"].values()) == 1
    assert len(out.read_text(encoding="utf-8").splitlines()) == 7


def test_article_that_is_no_text(project, capsys):
    (project.unit / "README.md").write_bytes(b"\xff\xfe\x00")
    code, _, err = project.metrics(capsys, "sources")
    assert code == 2
    assert "README.md" in err
