"""The learner's progress: the state file the reader writes, the ladder step and what counts as demonstrated.

azvedi only reads the file (ADR 0003 D10). Its schema, version 2, is the package's; fields it does not name belong to
whoever writes the file and are passed over.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
import re
from collections.abc import Collection, Mapping, Sequence, Set
from pathlib import Path

from azvedi.contract import schema, units

VERSION = 2
READY, REVIEW = "ready", "review"  # the reader's words for where a unit stands
COMPLETED, NEEDS_REPEAT, NOT_ATTEMPTED = "completed", "needs-repeat", "not-attempted"
_TASK = re.compile(r"self-check|practice(/.+)?")


@dataclasses.dataclass(frozen=True)
class Attempt:
    """One try at the self-check or a practice task; `digest` is empty when the reader recorded none."""

    task: str
    result: str
    at: str
    digest: str = ""


@dataclasses.dataclass(frozen=True)
class Entry:
    """Where the learner stands with one unit; `due` is None for a unit with no date."""

    status: str
    box: int
    at: str
    due: datetime.date | None
    attempts: tuple[Attempt, ...] = ()


@dataclasses.dataclass(frozen=True)
class Progress:
    """The entries of the project's units by current id, and the ids of the file that name no unit."""

    entries: Mapping[str, Entry]
    unknown: tuple[str, ...]


def load(path: Path, ladder: Sequence[int]) -> dict[str, Entry]:
    """Read the state file; a file that is missing or breaks the schema is an error, never an empty state."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"no learner state file at {path}") from error
    except (OSError, ValueError) as error:  # unreadable, not UTF-8 or not JSON
        raise schema.RecordError(f"{path}: cannot be read as JSON: {error}") from error
    if not isinstance(raw, dict) or raw.get("version") != VERSION:
        version = raw.get("version") if isinstance(raw, dict) else raw
        raise schema.RecordError(f"{path}: version = {version!r}, expected {VERSION}")
    listed = raw.get("units")
    if not isinstance(listed, dict):
        raise schema.RecordError(f"{path}: units = {listed!r}, expected an object by unit id")
    return {unit: _entry(value, f"{path}: unit {unit!r}", len(ladder)) for unit, value in listed.items()}


def placed(entries: Mapping[str, Entry], aliases: Mapping[str, str], known: Set[str]) -> Progress:
    """Move the entries of moved units to their current ids and set apart the ids with no unit."""
    found: dict[str, Entry] = {}
    names: dict[str, str] = {}
    unknown = []
    for name, entry in sorted(entries.items()):
        unit = units.resolve(name, aliases)
        if unit not in known:
            unknown.append(name)
            continue
        if unit in names:
            raise schema.RecordError(f"the learner state names unit {unit!r} twice: {names[unit]!r} and {name!r}")
        names[unit], found[unit] = name, entry
    return Progress(found, tuple(unknown))


def ladder_step(entry: Entry | None, result: str, today: datetime.date, ladder: Sequence[int]) -> Entry | None:
    """The entry after a result; `entry` is None for a unit never marked, `not-attempted` changes nothing.

    As in the reference reader, a unit that is ready and not yet due keeps its box and date when it is completed
    again. `at` becomes the day of the step; a reader that keeps the time of day writes its own.
    """
    if result == NOT_ATTEMPTED:
        return entry
    if result not in (COMPLETED, NEEDS_REPEAT):
        raise ValueError(f"result {result!r}: expected {COMPLETED}, {NEEDS_REPEAT} or {NOT_ATTEMPTED}")
    now = today.isoformat()
    attempts = entry.attempts if entry else ()
    if result == NEEDS_REPEAT:
        return Entry(REVIEW, 0, now, today, attempts)
    if entry and entry.status == READY and entry.due and entry.due > today:
        return dataclasses.replace(entry, at=now)
    box = min((entry.box if entry else 0) + 1, len(ladder))
    return Entry(READY, box, now, today + datetime.timedelta(days=ladder[box - 1]), attempts)


def demonstrated(entry: Entry, digest: str, editorial: Collection[str] = ()) -> bool:
    """Whether a completed attempt was made at the text the unit has now.

    `digest` is the unit's current one; `editorial` holds the earlier digests that reach it through editorial
    restamps only. An attempt without a digest is history and counts for nothing.
    """
    reaching = {digest, *editorial}
    return any(attempt.result == COMPLETED and attempt.digest in reaching for attempt in entry.attempts)


def _entry(value: object, where: str, boxes: int) -> Entry:
    if not isinstance(value, dict):
        raise schema.RecordError(f"{where}: {value!r}, expected an object")
    status, box, due = value.get("status"), value.get("box"), value.get("due", "")
    if status not in (READY, REVIEW):
        raise schema.RecordError(f"{where}: status = {status!r}, expected {READY} or {REVIEW}")
    if type(box) is not int or not 0 <= box <= boxes:  # a bool is no box
        raise schema.RecordError(f"{where}: box = {box!r}, expected a number from 0 to {boxes} (plan.ladder)")
    listed = value.get("attempts", [])
    if not isinstance(listed, list):
        raise schema.RecordError(f"{where}: attempts = {listed!r}, expected a list")
    return Entry(
        status,
        box,
        _time(value.get("at"), where),
        None if due is None else _date(due, where),
        tuple(_attempt(item, where) for item in listed),
    )


def _attempt(value: object, where: str) -> Attempt:
    if not isinstance(value, dict):
        raise schema.RecordError(f"{where}: attempt {value!r}, expected an object")
    task, result, digest = value.get("task"), value.get("result"), value.get("digest")
    if not isinstance(task, str) or not _TASK.fullmatch(task):
        raise schema.RecordError(f"{where}: attempt task = {task!r}, expected self-check, practice or practice/<name>")
    if result not in (COMPLETED, NEEDS_REPEAT, NOT_ATTEMPTED):
        raise schema.RecordError(
            f"{where}: attempt result = {result!r}, expected {COMPLETED}, {NEEDS_REPEAT} or {NOT_ATTEMPTED}"
        )
    if digest is not None and not isinstance(digest, str):
        raise schema.RecordError(f"{where}: attempt digest = {digest!r}, expected a string")
    return Attempt(task, result, _time(value.get("at"), where), digest or "")


def _time(value: object, where: str) -> str:
    try:
        datetime.datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise schema.RecordError(f"{where}: at = {value!r}, expected an ISO time") from error
    return value


def _date(value: object, where: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise schema.RecordError(f"{where}: due = {value!r}, expected an ISO date or null") from error
