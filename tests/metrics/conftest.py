import json
from pathlib import Path

import pytest

from azvedi import cli

CONTRACT = """schema = 1

[goal]
kind = "learn"

[language]
texts = "en"

[[units]]
kind = "unit"
articles = ["knots/*/README.md"]

[own.claude]
strong = "large"
author = "writer (medium)"
worker = "mechanic (small)"

[own.qwen]
worker = "tiny-7b"
"""

RUN = """schema = 1
id = "{run}"
mode = "{mode}"
unit = "knots/bowline"
digest = "{hex}"
basis = "{hex}"
pack = "p"
checklist = "c"
method = "0.1"
check_errors = 0
copy = ["README.md"]
independence = "cross-family"
contaminated = "unknown"
author = {{ engine = "pen", family = "x", assumed = true }}
reviewer = {{ engine = "lens", family = "y", session = "{session}", level = "verifier", model = "lens-1" }}
"""
BASE = """
[base]
run = "knots_bowline-1"
digest = "{hex}"
"""
CALL = """
[[call]]
level = "verifier"
engine = "lens"
input = {input}
cached = {cached}
output = {output}
source = "reported"
"""


class Project:
    """A made-up project with one unit; runs, work lines and logs are written into it."""

    def __init__(self, root: Path) -> None:
        self.root = root
        (root / "study.toml").write_text(CONTRACT, encoding="utf-8")
        self.unit = root / "knots" / "bowline"
        self.unit.mkdir(parents=True)
        self.article("# Bowline\n")

    def article(self, text: str) -> None:
        (self.unit / "README.md").write_text(text, encoding="utf-8")

    def run(  # noqa: PLR0913 — one keyword per part of a run
        self, number: int, *, mode: str = "full", session: str = "", calls=(), result: str = "", at: str = ""
    ) -> Path:
        name = f"knots_bowline-{number}"
        folder = self.root / ".azvedi" / "reviews" / name
        folder.mkdir(parents=True)
        record = RUN.format(run=name, mode=mode, session=session or f"engine-{number}", hex="0" * 64)
        record += BASE.format(hex="0" * 64) if mode == "change" else ""
        record += "".join(CALL.format(input=i, cached=c, output=o) for i, c, o in calls)
        if at:
            record = record.replace("schema = 1\n", f'schema = 1\nat = "{at}"\n', 1)
        (folder / "run.toml").write_text(record, encoding="utf-8")
        head = "schema = 1\ninventory_complete = true\ncoverage_confirmed = true\n"
        (folder / "result.toml").write_text(head + result, encoding="utf-8")
        return folder

    def work(self, *lines: dict) -> None:
        path = self.root / ".azvedi" / "work.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines), encoding="utf-8")

    def log(self, name: str, *records: object) -> Path:
        path = self.root.parent / "logs" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = (one if isinstance(one, str) else json.dumps(one, ensure_ascii=False) for one in records)
        path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        return path

    def metrics(self, capsys, *args: object) -> tuple[int, str, str]:
        code = cli.main(["metrics", *map(str, args), "--root", str(self.root)])
        out, err = capsys.readouterr()
        return code, out, err


@pytest.fixture
def project(tmp_path, monkeypatch) -> Project:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    root = tmp_path / "project"
    root.mkdir()
    return Project(root)
