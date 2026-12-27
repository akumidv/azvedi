"""Create the files of a new unit from the package templates and the contract's markers."""

from __future__ import annotations

import re
import string
from importlib import resources
from pathlib import Path

from azvedi.contract import schema, study, units

FILES = ("README.toml", "README.md", "solution.md")
# The sources part of the article template, with its comment; a contract without the alias must leave no `$sources`.
_SOURCES = re.compile(r"\n*\$sources\n+<!--.*?-->\n*", re.DOTALL)


def create(root: Path, contract: study.Contract, path: str, title: str) -> list[Path]:
    """Write the unit's files and return their paths; refuse to touch an existing file."""
    folder = root / units.unit_id(path)
    if not folder.resolve().is_relative_to(root):
        raise ValueError(f"{path!r} is outside the project {root}")
    existing = [name for name in FILES if (folder / name).exists()]
    if existing:
        raise ValueError(f"{path} already has {', '.join(existing)}")
    values = _values(contract, title)
    folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        (folder / name).write_text(_filled(contract, name, values), encoding="utf-8")
    return [folder / name for name in FILES]


def plan_beside(root: Path, contract: study.Contract, path: str) -> Path:
    """Write the data file with the empty plan beside the unit's article and return it; change nothing else (R48)."""
    unit_id = units.unit_id(path)
    found = units.discover(root, contract)
    unit = next((unit for unit in found if unit.id == unit_id and unit.kind == "unit"), None)
    if unit is None:
        raise ValueError(f"no article of a unit at {path!r}: `new --plan` adds a plan beside one that stands")
    if unit.data.exists():
        raise ValueError(f"{path} already has {unit.data.name}")
    unit.data.write_text(_filled(contract, "README.toml", _values(contract, "")), encoding="utf-8")
    return unit.data


def _filled(contract: study.Contract, name: str, values: dict[str, str]) -> str:
    """One template of a unit with the contract's values in it."""
    text = (resources.files("azvedi") / "templates" / "unit" / name).read_text(encoding="utf-8")
    if "sources" not in contract.markers:
        text = _SOURCES.sub("\n", text)
    return string.Template(text).substitute(values)


def _values(contract: study.Contract, title: str) -> dict[str, str]:
    names = ("status", "outcome", "prerequisites", "explanation", "example", "practice", "self-check")
    missing = [name for name in names if name not in contract.markers]
    if missing:
        raise schema.RecordError(f"{study.FILE_NAME} does not declare markers.{', markers.'.join(missing)}")
    values = {name.replace("-", "_"): contract.markers[name][0] for name in names}
    if "sources" in contract.markers:  # an optional marker: the template's part goes without it when undeclared
        values["sources"] = contract.markers["sources"][0]
    properties = schema.load_schema("skeleton")["properties"]
    claim, topic = (properties[name]["items"]["properties"] for name in ("claim", "topic"))
    enums = {name: claim[name]["enum"] for name in ("kind", "planned_evidence", "section")}
    enums["treat"] = topic["treat"]["enum"]
    allowed = {f"allowed_{name}": " | ".join(values) for name, values in enums.items()}
    return {**values, **allowed, "title": title, "draft": contract.status_words["draft"]}
