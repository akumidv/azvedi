"""The catalogue, `library.toml`, and its tables of contents."""

from __future__ import annotations

import collections
import contextlib
import dataclasses
import os
import tomllib
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi.contract import schema
from azvedi.review import toml

FILE_NAME = "library.toml"
TOC_FOLDER = "library/toc"
HEADING = "The azvedi library catalogue. Comments are not kept when `azvedi library update` rewrites this file."


@dataclasses.dataclass(frozen=True)
class Work:
    """One edition in one language; `general` marks a book too general to be a source for a serious statement."""

    key: str
    state: str
    kind: str
    title: str
    authors: tuple[str, ...] = ()
    year: int | None = None
    edition: str | None = None
    isbn: tuple[str, ...] = ()
    topics: tuple[str, ...] = ()
    general: bool = False


@dataclasses.dataclass(frozen=True)
class File:
    """One file, identified by its sha256; `at` lists every copy as `<place>:<path>`."""

    work: str
    sha256: str
    bytes: int
    format: str
    pages: int | None = None
    text: str = "unknown"
    at: tuple[str, ...] = ()
    old_keys: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Catalogue:
    """Everything `library.toml` holds, in the order it is written."""

    topics: Mapping[str, str] = dataclasses.field(default_factory=dict)
    folders: Mapping[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)
    works: tuple[Work, ...] = ()
    files: tuple[File, ...] = ()


def build(
    works: Iterable[Work],
    files: Iterable[File],
    topics: Mapping[str, str],
    folders: Mapping[str, Sequence[str]],
) -> Catalogue:
    """Return a catalogue in its deterministic order."""
    return Catalogue(
        topics=dict(sorted(topics.items())),
        folders={name: tuple(ids) for name, ids in sorted(folders.items())},
        works=tuple(sorted(works, key=lambda work: work.key)),
        files=tuple(sorted(files, key=lambda file: (file.work, file.sha256))),
    )


def load(folder: Path) -> Catalogue:
    """Read and validate the catalogue of a folder."""
    path = folder / FILE_NAME
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"no catalogue at {path}; run `azvedi library init {folder}`") from error
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    record = schema.validated(raw, "library", str(path))
    works = [Work(**_typed(row)) for row in record["work"]]
    files = []
    for row in record["file"]:
        row["at"] = sorted({unicodedata.normalize("NFC", at) for at in row["at"]})
        files.append(File(**_typed(row)))
    return build(works, files, record["topics"], record["folders"])


def _typed(row: Mapping[str, Any]) -> dict[str, Any]:
    return {key: tuple(value) if isinstance(value, list) else value for key, value in row.items()}


def save(catalogue: Catalogue, folder: Path) -> None:
    """Write the catalogue in one step."""
    record: dict[str, Any] = {"schema": 1, "topics": dict(catalogue.topics)}
    record["folders"] = {name: list(ids) for name, ids in catalogue.folders.items()}
    record["work"] = [_row(work) for work in catalogue.works]
    record["file"] = [_row(file) for file in catalogue.files]
    write_atomic(toml.dumps(record, HEADING), folder / FILE_NAME)


def _row(value: Work | File) -> dict[str, Any]:
    row = {field.name: getattr(value, field.name) for field in dataclasses.fields(value)}
    kept = {key: list(item) if isinstance(item, tuple) else item for key, item in row.items() if item not in (None, ())}
    if kept.get("general") is False:
        # An absent mark and `general = false` are the same; only `true` is written back.
        del kept["general"]
    return kept


def save_toc(entries: Sequence[tuple[int, int, str]], sha256: str, folder: Path) -> None:
    """Write the table of contents of a file next to the catalogue."""
    lines = ["page\tlevel\theading"]
    lines += [f"{page}\t{level}\t{' '.join(heading.split())}" for page, level, heading in entries]
    write_atomic("\n".join(lines) + "\n", folder / TOC_FOLDER / f"{sha256[:16]}.tsv")


def load_toc(sha256: str, folder: Path) -> list[tuple[int, int, str]]:
    """Read the table of contents of a file as `(page, level, heading)`; empty when it has none."""
    path = folder / TOC_FOLDER / f"{sha256[:16]}.tsv"
    try:
        lines = path.read_text(encoding="utf-8").split("\n")[1:]
    except FileNotFoundError:
        return []
    try:
        rows = [line.split("\t", 2) for line in lines if line]
        return [(int(page), int(level), heading) for page, level, heading in rows]
    except ValueError as error:
        raise schema.RecordError(f"{path} is not a table of contents: {error}") from error


def write_atomic(text: str, path: Path) -> None:
    """Replace a file with the text, so that a reader never sees half of it."""
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    scratch = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        scratch.write_text(text, encoding="utf-8", errors="replace")
        if target.exists():
            # Some mounted filesystems refuse chmod; the default mode is good enough there.
            with contextlib.suppress(OSError):
                scratch.chmod(target.stat().st_mode & 0o777)
        scratch.replace(target)
    finally:
        scratch.unlink(missing_ok=True)


def problems(catalogue: Catalogue) -> list[str]:
    """Return every inconsistency of the catalogue, one line each."""
    keys = collections.Counter(work.key for work in catalogue.works)
    found = [f"duplicate key: {key}" for key, count in keys.items() if count > 1]
    shas = collections.Counter(file.sha256 for file in catalogue.files)
    found += [f"duplicate file row: {sha[:16]}" for sha, count in shas.items() if count > 1]
    old = collections.Counter(key for file in catalogue.files for key in file.old_keys)
    found += [f"duplicate old key: {key}" for key, count in old.items() if count > 1]
    for file in catalogue.files:
        name = f"file {file.sha256[:16]}"
        if file.work not in keys:
            found.append(f"{name}: unknown work {file.work}")
        if not file.at:
            found.append(f"{name} of {file.work}: no copy left")
        found += [
            f"{name}: old key {key} is the key of another work"
            for key in file.old_keys
            if key in keys and key != file.work
        ]
    for work in catalogue.works:
        found += [f"work {work.key}: undeclared topic {t}" for t in work.topics if t not in catalogue.topics]
    for folder, topics in catalogue.folders.items():
        found += [f"folder {folder}: undeclared topic {t}" for t in topics if t not in catalogue.topics]
    return found
