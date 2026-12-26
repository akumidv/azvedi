"""The contract a new project starts with."""

from __future__ import annotations

import json
import string
import tomllib
from importlib import resources

from azvedi.contract import study


def new_contract(goal: str, language: str) -> str:
    """Return the text of a first `study.toml`, refused when the contract would not accept it."""
    template = resources.files("azvedi") / "templates" / "study.toml"
    values = {"goal": json.dumps(goal), "language": json.dumps(language)}
    text = string.Template(template.read_text(encoding="utf-8")).substitute(values)
    study.parse(tomllib.loads(text))
    return text
