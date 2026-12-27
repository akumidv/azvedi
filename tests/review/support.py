"""The fake review engine and the desk project, shared by the driver, stamp and pack tests."""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

from azvedi import cli

ADAPTER = """
import json, pathlib, sys
request = json.load(sys.stdin)
state = pathlib.Path(__file__).with_name("state.json")
steps = json.loads(state.read_text()) if state.exists() else []
copy = pathlib.Path(request["copy"])
files = sorted(str(p.relative_to(copy)) for p in copy.rglob("*") if p.is_file())
row = {"files": files, "prompt": request["prompt"], "session": request["session"],
       "model": request.get("model"), "effort": request.get("effort")}
steps.append(row)
state.write_text(json.dumps(steps))
answers = json.loads(pathlib.Path(__file__).with_name("answers.json").read_text())
pathlib.Path(request["answer"]).write_text(answers[len(steps) - 1])
reply = {"session": "s1"}
if not pathlib.Path(__file__).with_name("nouse").exists():
    reply["usage"] = {"input": 10, "cached": 4, "output": 2}
print(json.dumps(reply))
"""
RESULT = {
    "schema": 1,
    "inventory_complete": True,
    "coverage_confirmed": True,
    "source": [
        {"claim": "holds", "evidence": "E1", "key": "web:knots", "locator": "p. 1", "outcome": "supports"},
        {"claim": "strength", "evidence": "E5", "outcome": "supports"},
    ],
    "finding": [],
}
GOOD = f"Done.\n\n```json\n{json.dumps(RESULT)}\n```\n"
PAGE = "<p>A bowline holds.</p>"


def answer_with(**extra: object) -> str:
    """One engine answer: the standard result plus the given keys, as a JSON block."""
    return "```json\n" + json.dumps({**RESULT, **extra}) + "\n```\n"


def make_desk(reviewed: Any, tmp_path_factory: Any) -> Any:
    """A reviewed-like project without any run, with a source copy, article code and a fake engine."""
    project, tools = reviewed.project, tmp_path_factory.mktemp("tools")
    for name in ("run.toml", "result.toml", "snapshot.json"):
        (project.root / reviewed.folder / name).unlink()
    (project.root / reviewed.folder).rmdir()
    (tools / "engine.py").write_text(ADAPTER, encoding="utf-8")
    command = json.dumps([sys.executable, str(tools / "engine.py")])
    study_text = (project.root / "study.toml").read_text(encoding="utf-8")
    engine = f'[engines.lens]\nfamily = "y"\nlevel = "verifier"\nmodel = "m1"\ncommand = {command}\n'
    project.write("study.toml", f"{study_text}\n{engine}")
    project.edit("units/bowline/README.md", "It holds.", "It holds `web:knots`.")
    project.edit("units/bowline/README.md", "A line.", "A line takes 2.5. <!-- azvedi:claim strength -->")
    project.edit("units/bowline/README.toml", "python load.py", f"{sys.executable} units/bowline/load.py")
    project.edit("units/bowline/README.toml", 'outcome = "tie', 'author_family = "x"\noutcome = "tie')
    project.write("units/bowline/load.py", 'print("load = 2.5")\n')
    project.write("sources/web/knots.html", PAGE)
    row = {"key": "web:knots", "path": "web/knots.html", "sha256": hashlib.sha256(PAGE.encode()).hexdigest()}
    project.write("sources/manifest.json", json.dumps([row]))
    project.tools = tools
    project.answers = lambda *texts: (tools / "answers.json").write_text(json.dumps(texts))
    project.steps = lambda: json.loads((tools / "state.json").read_text())
    project.answers("I loop it.", GOOD)
    return project


def fresh_answers(project: Any, *texts: str) -> None:
    """Reset the engine's step state and answers: the next review starts at step 1 with these answers."""
    (project.tools / "state.json").unlink(missing_ok=True)
    project.answers(*texts)


def review(project: Any, capsys: Any, *options: str) -> tuple[int, str]:
    """One `azvedi review` of units/bowline; the printed output and the exit code."""
    code = cli.main(["review", "units/bowline", "--root", str(project.root), *options])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def stamp(project: Any, capsys: Any, run: str = "bowline-1") -> tuple[int, str]:
    """One `azvedi stamp` of a run; the printed output and the exit code."""
    code = cli.main(["stamp", run, "--root", str(project.root)])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def add_engine(project: Any, name: str, family: str, lines: str) -> None:
    """Declare one more engine in the contract."""
    text = (project.root / "study.toml").read_text(encoding="utf-8")
    project.write("study.toml", f'{text}\n[engines.{name}]\nfamily = "{family}"\n{lines}')
