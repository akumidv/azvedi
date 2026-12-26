"""access.json: what is known about a source that has no registered copy, or one nobody read."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema
from azvedi.library import catalogue

NAME = "access.json"
STATES = ("needs-human", "paywalled", "dead")


@dataclasses.dataclass(frozen=True)
class Record:
    """What access.json holds for one key; an empty field means "not recorded"."""

    state: str = ""
    note: str = ""
    read: tuple[str, ...] = ()

    def row(self) -> dict[str, object]:
        """Return the JSON object of this record, without the empty fields."""
        row: dict[str, object] = {}
        if self.state:
            row["state"] = self.state
        if self.note:
            row["note"] = self.note
        if self.read:
            row["read"] = list(self.read)
        return row


def path_of(manifest: Path) -> Path:
    """Return the access file that lies beside a source manifest."""
    return manifest.parent / NAME


def load(path: Path) -> dict[str, Record]:
    """Read access.json; an empty set when the file is absent."""
    if not path.is_file():
        return {}
    record = schema.validated(json.loads(path.read_text(encoding="utf-8")), "sources-access", str(path))
    return {
        key: Record(state=str(row.get("state", "")), note=str(row.get("note", "")), read=tuple(row.get("read", ())))
        for key, row in record["sources"].items()
    }


def save(records: Mapping[str, Record], path: Path) -> None:
    """Write access.json with sorted keys, UTF-8 unescaped, in one step; empty records are left out."""
    rows = {key: record.row() for key, record in sorted(records.items())}
    rows = {key: row for key, row in rows.items() if row}
    text = json.dumps({"schema": 1, "sources": rows}, indent=2, ensure_ascii=False) + "\n"
    catalogue.write_atomic(text, path)
