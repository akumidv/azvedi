"""What the readers of harness logs share: the files of a log, its lines and the requests summed into records."""

from __future__ import annotations

import collections
import dataclasses
import datetime
import json
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

from azvedi.contract import schema
from azvedi.metrics import records

DESCRIPTION_LIMIT = 80  # characters of a subagent's description that are kept


@dataclasses.dataclass(frozen=True)
class Request:
    """One answer of a model as a log records it."""

    run: str
    session: str
    model: str
    at: str
    input: int
    output: int
    cached: int
    cache_write: int | None = None
    kind: str = "session"
    agent: str = ""
    description: str = ""


@dataclasses.dataclass(frozen=True)
class LogRead:
    """The requests of one log and what could not be read of it."""

    requests: tuple[Request, ...]
    broken: int = 0


def files(path: Path) -> list[Path]:
    """The `.jsonl` files of a folder, or the file itself; a path that holds none is an error."""
    if path.is_file():
        return [path]
    if not path.is_dir():
        raise ValueError(f"no log at {path}")
    if not (found := sorted(path.rglob("*.jsonl"))):
        raise ValueError(f"no .jsonl log under {path}")
    return found


def lines(path: Path, marks: Sequence[str], broken: collections.Counter[str]) -> Iterator[dict[str, Any]]:
    """The objects of the lines that hold one of the marks; a broken one is counted in `broken`.

    A file whose first line is no JSON object is no log at all and stops the reading.
    """
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            is_first = True
            for line in handle:
                if not line.strip():
                    continue
                wanted = any(mark in line for mark in marks)
                if not (wanted or is_first):
                    continue
                record = _object(line)
                if is_first and record is None:
                    raise schema.RecordError(f"{path} is not a log of JSON lines: its first line is no JSON object")
                is_first = False
                if record is None:
                    broken["lines"] += 1
                elif wanted:
                    yield record
    except OSError as error:
        raise ValueError(f"{path}: {error.strerror}") from error


def count(usage: object, name: str) -> int:
    """A token count of a usage table; 0 when it holds none."""
    value = usage.get(name) if isinstance(usage, dict) else None
    return value if isinstance(value, int) else 0


def modified_before(path: Path, since: str) -> bool:
    """Whether a file was last written before the date, so it can hold nothing from then on."""
    if not since:
        return False
    written = datetime.datetime.fromtimestamp(path.stat().st_mtime, tz=datetime.UTC)
    return written.date().isoformat() < since


def summed(requests: Iterable[Request], harness: str) -> list[records.CostRecord]:
    """One record per run and model: the sums over its requests, from the first of them to the last."""
    groups: dict[tuple[str, str], list[Request]] = collections.defaultdict(list)
    for request in requests:
        groups[request.run, request.model].append(request)
    return [_record(harness, group) for _, group in sorted(groups.items())]


def _record(harness: str, group: Sequence[Request]) -> records.CostRecord:
    head = group[0]
    moments = sorted(request.at for request in group if request.at)
    writes = [request.cache_write for request in group if request.cache_write is not None]
    return records.CostRecord(
        origin="log",
        harness=harness,
        run=head.run,
        session=head.session,
        kind=head.kind,
        agent=head.agent,
        description=head.description,
        model=head.model,
        at=moments[0] if moments else "",
        input=sum(request.input for request in group),
        cached=sum(request.cached for request in group),
        cache_write=sum(writes) if writes else None,
        output=sum(request.output for request in group),
        source="reported",
        seconds=_seconds(moments),
    )


def _seconds(moments: Sequence[str]) -> float | None:
    """The time between the first and the last answer; None when the log gave no readable time."""
    try:
        first, last = (datetime.datetime.fromisoformat(moments[end]) for end in (0, -1))
        return round((last - first).total_seconds(), 1)
    except (IndexError, ValueError, TypeError):
        return None


def _object(line: str) -> dict[str, Any] | None:
    try:
        record = json.loads(line)
    except ValueError:
        return None
    return record if isinstance(record, dict) else None
