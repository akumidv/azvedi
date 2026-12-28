"""The attachment record `.azvedi.toml`: what `azvedi` wrote into the project, by hash (ADR 0005 D04)."""

from __future__ import annotations

import dataclasses
import hashlib
from collections.abc import Mapping
from pathlib import Path

import azvedi
from azvedi.attach import paths
from azvedi.contract import schema
from azvedi.library import catalogue
from azvedi.review import toml

FILE_NAME = ".azvedi.toml"
HEADING = "Written by `azvedi`; do not edit: `azvedi sync` replaces this file. Commit it."
MISSING, CHANGED, CLEAN = "missing", "changed", "unchanged"


@dataclasses.dataclass(frozen=True)
class Record:
    """The text the record should hold and how the one on disk compares."""

    text: str
    state: str


def plan(root: Path, files: Mapping[str, str]) -> Record:
    """Compare the record of these files (path from the root to the text written) with the one on disk."""
    path = root / FILE_NAME
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"{FILE_NAME} is a symlink that leaves the project; nothing was written")
    record = {
        "schema": 1,
        "version": azvedi.__version__,
        "mount": "package" if paths.source_folder().name == "_tree" else "path",
        "file": [
            {"path": name, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
            for name, text in sorted(files.items())
        ],
    }
    schema.validated(record, "record", FILE_NAME)
    text = toml.dumps(record, HEADING)
    if not path.exists():
        return Record(text, MISSING)
    return Record(text, CLEAN if path.read_text(encoding="utf-8", errors="replace") == text else CHANGED)


def write(record: Record, root: Path) -> None:
    """Write the record."""
    catalogue.write_atomic(record.text, root / FILE_NAME)
