"""Running the `book_info` adapter and reading what it says."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi.contract import schema

TEXT_STATES = ("ok", "scan", "unknown")


@dataclasses.dataclass(frozen=True)
class BookInfo:
    """What the adapter found in one file."""

    title: str = ""
    authors: tuple[str, ...] = ()
    year: int | None = None
    isbn: tuple[str, ...] = ()
    pages: int | None = None
    text: str = "unknown"
    toc: tuple[tuple[int, int, str], ...] = ()
    sketch: tuple[int, ...] = ()
    error: str = ""


def describe(paths: Sequence[Path], command: Sequence[str]) -> dict[Path, BookInfo]:
    """Run the adapter once over the files; raise when it fails as a whole."""
    names = [str(path) for path in paths]
    try:
        # An empty working folder: the command must not pick up configuration from whatever folder we are in.
        with tempfile.TemporaryDirectory(prefix="azvedi-books-") as folder:
            done = subprocess.run(
                list(command),
                input=json.dumps(names),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                cwd=folder,
                check=False,
            )
    except OSError as error:
        raise schema.RecordError(f"book_info command {command[0]!r} could not start: {error}") from error
    if done.returncode:
        tail = "\n".join(done.stderr.strip().splitlines()[-5:])
        raise schema.RecordError(f"book_info failed with exit code {done.returncode}:\n{tail}")
    try:
        records = [json.loads(line) for line in done.stdout.split("\n") if line.strip()]
        found = {record["path"]: _info(record) for record in records}
    except (ValueError, KeyError, TypeError) as error:
        raise schema.RecordError(f"book_info printed something that is not its records: {error}") from error
    silent = BookInfo(error="book_info said nothing about this file")
    return {path: found.get(name, silent) for path, name in zip(paths, names, strict=True)}


def _info(record: Mapping[str, Any]) -> BookInfo:
    text = record.get("text")
    year, pages = record.get("year"), record.get("pages")
    return BookInfo(
        title=str(record.get("title") or ""),
        authors=tuple(str(name).strip() for name in record.get("authors") or () if str(name).strip()),
        year=year if isinstance(year, int) else None,
        isbn=tuple(str(value) for value in record.get("isbn") or ()),
        pages=pages if isinstance(pages, int) and pages >= 0 else None,
        text=text if text in TEXT_STATES else "unknown",
        toc=tuple((int(page), int(level), str(heading)) for page, level, heading in record.get("toc") or ()),
        sketch=tuple(int(value) for value in record.get("sketch") or ()),
        error=str(record.get("error") or ""),
    )
