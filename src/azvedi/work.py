"""Who runs each kind of work (`[work]`, ADR 0006 D06) and the memory of engines out of reach."""

from __future__ import annotations

import dataclasses
import datetime
import os
import tomllib
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema, study
from azvedi.library import places
from azvedi.review import toml

SCHEMA = "work"
NAME = "work.toml"  # the machine's file, in the folder the library keeps its machine settings
MEMORY = ".azvedi/down.toml"  # engines remembered as out of reach, git-ignored like the runs folder
_AWAY = datetime.timedelta(days=8)  # a retry time further ahead than this is not believed
OWN = "own"  # the entry that stands for the model of the session's own harness
# The kinds of `azvedi work` and the level each needs.
LEVEL_OF: Mapping[str, str] = {
    "plan": "strong",
    "gap-check": "strong",
    "write": "author",
    "phrase-check": "strong",
    "source-search": "worker",
    "edit": "worker",
}
WRITING = ("write", "edit")  # these kinds are always done by the session's own harness


@dataclasses.dataclass(frozen=True)
class Entry:
    """One `[work]` entry, `engine[:model][@effort]`; an empty model or effort replaces nothing."""

    engine: str
    model: str = ""
    effort: str = ""


@dataclasses.dataclass(frozen=True)
class Down:
    """One engine remembered as out of reach: why, since when, and until the time it named (None: none)."""

    engine: str
    model: str
    reason: str
    since: datetime.datetime
    until: datetime.datetime | None = None


@dataclasses.dataclass(frozen=True)
class MachineWork:
    """What the machine's file names; a key it does not hold is None and the project's decides."""

    review: tuple[str, ...] | None = None
    retry_minutes: int | None = None
    routes: Mapping[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)
    own: Mapping[str, study.Levels] = dataclasses.field(default_factory=dict)


def parse_entry(text: str, source: str) -> Entry:
    """One entry, split at the first `:` and the last `@`; an error names the file it was read from."""
    head, at, effort = text.rpartition("@")
    if not at:  # no `@`: the whole entry is `engine[:model]`
        head, effort = text, ""
    engine, colon, model = head.partition(":")
    if not engine.strip() or (colon and not model.strip()) or (at and not effort.strip()):
        raise ValueError(f"{source}: work entry {text!r}: use engine[:model][@effort]")
    return Entry(engine, model, effort)


def machine_path(environ: Mapping[str, str]) -> Path:
    """The machine's file, in the folder the library keeps its machine settings (`places.config_file`)."""
    return places.config_file(environ).parent / NAME


def machine(environ: Mapping[str, str]) -> MachineWork | None:
    """The machine's work file; None when the machine holds none. Unknown keys and bad TOML are errors naming it."""
    path = machine_path(environ)
    if not path.is_file():
        return None
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    record = schema.validated(raw, SCHEMA, str(path))
    return MachineWork(
        review=tuple(record["review"]) if "review" in raw else None,
        retry_minutes=record["retry_minutes"] if "retry_minutes" in raw else None,
        routes={kind: tuple(record[kind]) for kind in LEVEL_OF if kind in raw},
        own=study.levels_by_harness(record["own"]),
    )


def engine_of(contract: study.Contract, text: str, source: str) -> study.Engine:
    """The engine an entry read from `source` names, with the entry's model and effort.

    An effort in the entry holds for every mode; the engine's `effort_by_mode` only when the entry holds none.
    """
    entry = parse_entry(text, source)
    engine = next((one for one in contract.engines if one.name == entry.engine), None)
    if engine is None:
        raise ValueError(f"unknown engine {entry.engine!r} in {source}")
    model = entry.model or engine.model
    if entry.effort:
        return dataclasses.replace(engine, model=model, effort=entry.effort, effort_by_mode={})
    return dataclasses.replace(engine, model=model)


def route(contract: study.Contract, kind: str, environ: Mapping[str, str]) -> tuple[tuple[str, ...], str]:
    """The executors of a kind of `azvedi work`, `own` when none is named, and the file the list was read from."""
    machine_work = machine(environ)
    if machine_work and kind in machine_work.routes:
        return machine_work.routes[kind] or (OWN,), str(machine_path(environ))
    return contract.work.routes.get(kind) or (OWN,), study.FILE_NAME


def own_levels(contract: study.Contract, environ: Mapping[str, str]) -> Mapping[str, study.Levels]:
    """The `[own]` tables that decide on this machine: the machine's table of a harness replaces the project's."""
    machine_work = machine(environ)
    return {**contract.work.own, **(machine_work.own if machine_work else {})}


def retry_minutes(contract: study.Contract, environ: Mapping[str, str] | None = None) -> int:
    """How long an engine out of reach is remembered: the machine's setting when it names one, else the project's."""
    machine_work = machine(os.environ if environ is None else environ)
    if machine_work and machine_work.retry_minutes is not None:
        return machine_work.retry_minutes
    return contract.work.retry_minutes


def load(path: Path) -> tuple[Down, ...]:
    """The remembered failures; a broken file reads as none — the memory never stops a review."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, tomllib.TOMLDecodeError):
        return ()
    down = []
    for row in raw.get("down", []):
        try:
            since = datetime.datetime.fromisoformat(row["since"])
            until = datetime.datetime.fromisoformat(row["until"]) if row.get("until") else None
            if since.tzinfo is None or (until and until.tzinfo is None):
                continue  # a time without an offset is not believed
            down.append(
                Down(row["engine"], row.get("model", ""), row.get("reason") or "no reason was kept", since, until)
            )
        except (KeyError, TypeError, ValueError):
            continue  # a broken row is not believed
    return tuple(down)


def next_try(down: Down, now: datetime.datetime, retry_minutes: int) -> datetime.datetime | None:
    """When the engine may be tried again, or None when it is not down.

    The time it named when that was believable at the failure (later than it, by 8 days at most), else the setting
    counted from the failure.
    """
    until = down.since + datetime.timedelta(minutes=retry_minutes)
    if down.until and down.since < down.until <= down.since + _AWAY:
        until = down.until
    return until if until > now else None


def remember(path: Path, down: Down) -> None:
    """Remember one engine as out of reach; a memory that cannot be written never stops a review."""
    try:
        rows = [row for row in load(path) if (row.engine, row.model) != (down.engine, down.model)]
        rows.append(down)
        _save(path, rows)
    except OSError:
        pass


def forget(path: Path, engine: str, model: str) -> None:
    """A success forgets the failure; a memory that cannot be written never stops a review."""
    try:
        before = load(path)
        rows = [row for row in before if (row.engine, row.model) != (engine, model)]
        if len(rows) != len(before):
            _save(path, rows)
    except OSError:
        pass


def ignored_folder(path: Path) -> None:
    """Make azvedi's folder of a project, git-ignored as the runs folder is."""
    path.mkdir(parents=True, exist_ok=True)
    ignore = path / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")


def _save(path: Path, rows: list[Down]) -> None:
    """Write the memory, git-ignored as the runs folder is."""
    ignored_folder(path.parent)
    record = {
        "down": [
            {
                "engine": row.engine,
                "model": row.model,
                "reason": row.reason,
                "since": row.since.isoformat(),
                **({"until": row.until.isoformat()} if row.until else {}),
            }
            for row in rows
        ]
    }
    heading = "Engines azvedi remembers as out of reach; azvedi writes it, do not edit."
    path.write_text(toml.dumps(record, heading), encoding="utf-8")
