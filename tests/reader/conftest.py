"""Two invented projects for the reader: knots in English, a tea course in Russian with other folders."""

from pathlib import Path

import pytest

ARTICLE = """# Bowline

## Explanation

| Loop | Holds |
|------|-------|
| fixed | yes |

```python
def tie(rope):
    return rope
```

The load is `T = m * g`.

```mermaid
graph LR
    rope --> loop
```

See [the hitch](../hitch/README.md), [the hitch folder](../hitch/), [why](#why-it-holds-2-ends), \
[the drawing](charts/loop.svg), [the chart](charts/load.html) and [the code](tie.py).

![a loop](charts/loop.svg)

## Why it holds: 2 ends

<script>alert(1)</script>
<a href="javascript:alert(2)" onclick="alert(3)">press</a>
"""

CHART = (
    '<html><head><script src="https://cdn.plot.ly/plotly-4.1.1.min.js" integrity="sha256-x" crossorigin="anonymous">'
    '</script><script src="https://cdn.plot.ly/plotly-1.0.0.min.js"></script></head><body><div>load</div></body></html>'
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

KNOTS = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
TEA = """schema = 1
goal = { kind = "learn" }
language = { texts = "ru" }

[[units]]
kind = "theme"
articles = ["*/SUMMARY.md"]
digest_exclude = ["[!S]*"]

[[units]]
kind = "unit"
articles = ["*/brews/*/README.md"]
answers = ["answers/*"]
"""


def write(root: Path, path: str, content: str | bytes) -> Path:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    return target


@pytest.fixture
def knots(tmp_path: Path) -> Path:
    """A project with the default `[[units]]`, and files around it that nobody may read."""
    root = tmp_path / "knots"
    write(root, "study.toml", KNOTS)
    write(root, "units/bowline/README.md", ARTICLE)
    write(root, "units/bowline/solution.md", "# Answer\n\nA rabbit comes out of the hole.\n")
    write(root, "units/bowline/tie.py", "def tie():\n    return 'loop'\n")
    write(root, "units/bowline/table.csv", "load,holds\n1,yes\n")
    write(root, "units/bowline/charts/load.html", CHART)
    write(root, "units/bowline/charts/loop.svg", '<svg xmlns="http://www.w3.org/2000/svg"/>')
    write(root, "units/bowline/charts/loop.png", PNG)
    write(root, "units/bowline/book.pdf", b"%PDF-1.4\n")
    write(root, "units/bowline/tool.bin", b"\x00SECRET")
    write(root, "units/bowline/.env", "SECRET=1\n")
    write(root, "units/hitch/README.md", "# Hitch\n\nIt grips.\n")
    write(root, ".git/notes.md", "# SECRET\n")
    write(root, "settings.json", '{"token": "SECRET"}\n')
    write(root, "notes.md", "# Notes\n")
    write(tmp_path, "outside.md", "# SECRET outside\n")
    (root / "units/bowline/away.md").symlink_to(tmp_path / "outside.md")
    (root / "units/bowline/env.md").symlink_to(root / "units/bowline/.env")
    (root / "units/bowline/copy.md").symlink_to(root / "settings.json")
    return root


@pytest.fixture
def tea(tmp_path: Path) -> Path:
    root = tmp_path / "tea"
    write(root, "study.toml", TEA)
    write(root, "green/SUMMARY.md", "# Зелёный чай\n")
    write(root, "green/brews/02_cold/README.md", "# Холодная заварка\n")
    write(root, "green/brews/01_hot/README.md", "Без заголовка.\n")
    write(root, "green/brews/01_hot/answers/first.md", "# Ответ\n\nВосемьдесят градусов.\n")
    write(root, "green/brews/01_hot/solution.py", "# not an answer here\n")
    write(root, "units/other/README.md", "# Not a unit of this project\n")
    return root
