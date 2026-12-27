"""The content digest of a unit, generation `d1` (ADR 0001 D01)."""

from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import os
import tomllib
import unicodedata
from collections.abc import Iterator, Sequence
from pathlib import Path

from azvedi.contract import study, units
from azvedi.status import canonical

GENERATION = "d1"


@dataclasses.dataclass(frozen=True)
class Basis:
    """The contract keys that shape a digest."""

    status: tuple[str, ...]
    exclude: tuple[str, ...]

    @property
    def id(self) -> str:
        """The hash of these keys; the order in which the contract lists them does not matter."""
        keys = {"generation": GENERATION, "status": sorted(self.status), "digest_exclude": sorted(self.exclude)}
        return hashlib.sha256(json.dumps(keys, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def basis(kind: str, contract: study.Contract) -> Basis:
    """Return the current basis for units of this kind."""
    return Basis(tuple(contract.markers.get("status", ())), contract.digest_exclude(kind))


def digest(unit: units.Unit, found: Sequence[units.Unit], rests_on: Basis) -> str:
    """Return the sha256 of the unit's covered files; `found` is the whole discovery.

    The values of the unit's `[plan]` are one more entry (R41.13): its comments, layout and key order do not count,
    and nothing of `[review]` or of the other tables does; a unit without a plan keeps its digest.
    """
    result = hashlib.sha256()
    for path, file in covered(unit, found, rests_on):
        for field in (path.encode("utf-8"), content(file, unit, rests_on)):
            result.update(len(field).to_bytes(8, "big") + field)
    plan = plan_values(unit)
    if plan:
        result.update(len(plan).to_bytes(8, "big") + plan)
    return result.hexdigest()


def plan_values(unit: units.Unit) -> bytes:
    """The canonical JSON of the `[plan]` values of the unit's data file; empty when no plan stands there."""
    try:
        raw = tomllib.loads(unit.data.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # an unreadable file has no readable plan; `check` reports it
        return b""
    plan = raw.get("plan")
    if plan is None:
        return b""
    return json.dumps(plan, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")  # a TOML date is no JSON


def covered(unit: units.Unit, found: Sequence[units.Unit], rests_on: Basis) -> list[tuple[str, Path]]:
    """List the covered files as (NFC path from the unit folder, file), in digest order.

    The data file of a discovered article is never covered, of its own unit or of another one in the folder; every
    other file stays covered whatever the contract says.
    """
    folder = unit.article.parent
    nested = {other.article.parent for other in found} - {folder}
    data = {
        unicodedata.normalize("NFC", other.data.relative_to(folder).as_posix())
        for other in found
        if other.article.parent.is_relative_to(folder)
    }
    files = _files(folder, folder, nested, rests_on.exclude, data)
    return sorted((unicodedata.normalize("NFC", file.relative_to(folder).as_posix()), file) for file in files)


def content(file: Path, unit: units.Unit, rests_on: Basis) -> bytes:
    """Return what the digest sees of a covered file."""
    raw = file.read_bytes()
    text = canonical.text_of(raw)
    if text is None:
        return raw
    if file.suffix.lower() == ".md":
        if file == unit.article:
            text = canonical.without_status_line(text, rests_on.status)
        text = canonical.markdown(canonical.without_generated(text))
    return text.encode("utf-8")


def _files(folder: Path, top: Path, nested: set[Path], excluded: Sequence[str], data: set[str]) -> Iterator[Path]:
    with os.scandir(folder) as entries:
        for entry in entries:
            path = Path(entry.path)
            name = unicodedata.normalize("NFC", path.relative_to(top).as_posix())
            if is_excluded(name, excluded) or name in data:
                continue
            if entry.is_dir(follow_symlinks=False):
                if path not in nested:
                    yield from _files(path, top, nested, excluded, data)
            elif entry.is_file():
                yield path


def leaves_out(path: str, patterns: Sequence[str]) -> bool:
    """Whether the patterns leave out the file or a folder above it."""
    parts = path.split("/")
    return any(is_excluded("/".join(parts[:end]), patterns) for end in range(1, len(parts) + 1))


def is_excluded(path: str, patterns: Sequence[str]) -> bool:
    """Match a pattern with a slash against the whole path, any other against the last name in it."""
    name = path.rpartition("/")[2]
    return any(fnmatch.fnmatchcase(path if "/" in pattern else name, pattern) for pattern in patterns)
