"""Create the files of a new unit from the package templates and the contract's markers."""

from __future__ import annotations

import string
from importlib import resources
from pathlib import Path

from azvedi.contract import schema, study, units

FILES = ("brief.md", "README.md", "solution.md")


def create(root: Path, contract: study.Contract, path: str, title: str) -> list[Path]:
    """Write the unit's files and return their paths; refuse to touch an existing file."""
    folder = root / units.unit_id(path)
    if not folder.resolve().is_relative_to(root):
        raise ValueError(f"{path!r} is outside the project {root}")
    existing = [name for name in FILES if (folder / name).exists()]
    if existing:
        raise ValueError(f"{path} already has {', '.join(existing)}")
    values = _values(contract, title)
    templates = resources.files("azvedi") / "templates" / "unit"
    folder.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        text = string.Template((templates / name).read_text(encoding="utf-8")).substitute(values)
        (folder / name).write_text(text, encoding="utf-8")
    return [folder / name for name in FILES]


def _values(contract: study.Contract, title: str) -> dict[str, str]:
    names = ("status", "outcome", "prerequisites", "explanation", "example", "practice", "self-check")
    missing = [name for name in names if name not in contract.markers]
    if missing:
        raise schema.RecordError(f"{study.FILE_NAME} does not declare markers.{', markers.'.join(missing)}")
    values = {name.replace("-", "_"): contract.markers[name][0] for name in names}
    claim = schema.load_schema("skeleton")["properties"]["claim"]["items"]["properties"]
    allowed = {f"allowed_{name}": " | ".join(claim[name]["enum"]) for name in ("kind", "planned_evidence", "section")}
    return {**values, **allowed, "title": title, "draft": contract.status_words["draft"]}
