from pathlib import Path

import pytest

CONTRACT = """schema = 1
goal = { kind = "learn" }
language = { texts = "en" }
[aliases]
"units/old/reef" = "units/knots/reef"
"""

ARTICLES = {
    "knots/bowline": "# Bowline\n\n**Status:** draft\n\nA loop at the end of a rope that holds a load.\n",
    "knots/reef": "# Reef\n\n**Status:** draft\n\nTwo ends of a rope tied around a sail.\n",
    "tea/green": "# Green tea\n\n**Status:** draft\n\nLeaves steeped in cool water.\n",
    "tea/black": "# Black tea\n\n**Status:** draft\n\nOxidised leaves steeped in boiling water.\n",
}


class Project:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.write("study.toml", CONTRACT)
        for unit, text in ARTICLES.items():
            self.write(f"units/{unit}/README.md", text)

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target


@pytest.fixture
def project(tmp_path: Path) -> Project:
    return Project(tmp_path / "project")
