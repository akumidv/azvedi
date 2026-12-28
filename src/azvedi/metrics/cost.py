"""What the work spent: the records of every origin, the level of a logged model and the totals."""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from azvedi.contract import study
from azvedi.metrics import claude, logs, own, qwen, records

READERS: Mapping[str, Callable[[Path, str], logs.LogRead]] = {"claude": claude.read, "qwen": qwen.read}
_TOP = 10
_WORD_BREAK = re.compile(r"[()\[\],;\s]+")
_SEGMENT_BREAK = re.compile(r"[-_./:@\[\]]+")


@dataclasses.dataclass(frozen=True)
class Spend:
    """The records of a project and what the reader of them should know."""

    records: tuple[records.CostRecord, ...]
    notes: tuple[str, ...]


def collect(
    root: Path,
    contract: study.Contract,
    given: Sequence[tuple[str, Path]],
    since: str,
    own_levels: Mapping[str, study.Levels],
) -> Spend:
    """Read azvedi's own records and the logs given as `(harness, path)`, from the date `since` on."""
    found = own.runs(root, contract)
    kept = own.review_spend(found, contract) + own.work_spend(root)
    notes = []
    if since:
        undated = sum(not record.at for record in kept)
        kept = [record for record in kept if record.at[:10] >= since]
        if undated:
            notes.append(f"{undated} records of review runs left out: their run records hold no date for --since")
    # A review by an engine whose log is read too is in the run record already.
    reviewed = {run.reviewer_session for _, run in found if run.reviewer_session}
    for harness, path in given:
        read = READERS[harness](path, since)
        requests = [request for request in read.requests if request.session not in reviewed]
        if twice := {request.session for request in read.requests} & reviewed:
            notes.append(f"{harness}: {len(twice)} sessions left out, the records of review runs hold their spend")
        if read.broken:
            notes.append(f"{harness}: {read.broken} unreadable lines or files of {path} left out")
        if any(record.origin == "work" and record.harness == harness for record in kept):
            notes.append(f"{harness}: a log of an engine run by `azvedi work` counts that spend a second time")
        levels = own_levels.get(harness, study.Levels())
        kept += [
            dataclasses.replace(record, level=level_of(record.model, levels))
            for record in logs.summed(requests, harness)
        ]
    order = sorted(kept, key=lambda r: (r.origin, r.harness, r.run, r.model, r.level))
    return Spend(tuple(order), tuple(notes))


def level_of(model: str, levels: study.Levels) -> str:
    """The level whose entry of `[own.<harness>]` names the model; empty when none or more than one does.

    An entry names a model when one of its words is the model id or a whole run of its `-`, `.` or `/` parts.
    """
    named = {"verifier": levels.strong, "author": levels.author, "worker": levels.worker}
    hits = [level for level, value in named.items() if _names(value, model)]
    return hits[0] if len(hits) == 1 else ""


def _names(value: str, model: str) -> bool:
    parts = f"-{'-'.join(_SEGMENT_BREAK.split(model.casefold()))}-"
    return any(
        f"-{'-'.join(_SEGMENT_BREAK.split(word))}-" in parts for word in _WORD_BREAK.split(value.casefold()) if word
    )


def totals(spent: Sequence[records.CostRecord], *names: str) -> list[dict[str, object]]:
    """Sum the records by the named fields, ordered by those fields."""
    groups: dict[tuple[str, ...], list[records.CostRecord]] = collections.defaultdict(list)
    for record in spent:
        groups[tuple(getattr(record, name) for name in names)].append(record)
    return [{**dict(zip(names, key, strict=True)), **_summed(group)} for key, group in sorted(groups.items())]


def most_expensive(spent: Sequence[records.CostRecord]) -> list[dict[str, object]]:
    """The ten runs with the most input and output tokens; equal ones in the order of their names."""
    groups: dict[tuple[str, str, str], list[records.CostRecord]] = collections.defaultdict(list)
    for record in spent:
        groups[record.origin, record.harness, record.run].append(record)
    runs = []
    for (origin, harness, run), group in groups.items():
        head = group[0]
        runs.append(
            {
                "origin": origin,
                "harness": harness,
                "run": run,
                "kind": head.kind,
                "about": head.unit or head.description or head.agent,
                "failed": head.outcome == "failed",
                "models": sorted({record.model for record in group if record.model}),
                **_summed(group),
            }
        )
    runs.sort(key=lambda row: (-row["input"] - row["output"], row["origin"], row["harness"], row["run"]))
    return runs[:_TOP]


def _summed(group: Sequence[records.CostRecord]) -> dict[str, object]:
    return {
        "runs": len({(record.origin, record.harness, record.run) for record in group}),
        "input": sum(record.input for record in group),
        "cached": sum(record.cached or 0 for record in group),
        "cache_write": sum(record.cache_write or 0 for record in group),
        "output": sum(record.output for record in group),
        "estimated": any(record.source == "estimated" for record in group),
    }


def document(spend: Spend, since: str) -> dict[str, object]:
    """The report as one document."""
    return {
        "schema": 1,
        "report": "cost",
        "since": since or None,
        "records": len(spend.records),
        "total": _summed(spend.records),
        "failed_runs": len({record.run for record in spend.records if record.outcome == "failed"}),
        "by_level_kind": totals(spend.records, "level", "kind"),
        "by_model": totals(spend.records, "model"),
        "top_runs": most_expensive(spend.records),
        "notes": list(spend.notes),
    }


def text(report: Mapping[str, object]) -> list[str]:
    """The report as lines: totals by level and kind, by model, then the most expensive runs."""
    lines = [f"cost: {report['records']} records" + (f" since {report['since']}" if report["since"] else "")]
    lines += ["", "by level and kind", _head("level", "kind")]
    lines += [_line(row, row["level"] or "-", row["kind"]) for row in report["by_level_kind"]]
    lines += [_line(report["total"], "total", "")]
    if report["failed_runs"]:
        lines.append(f"failed runs, counted above: {report['failed_runs']}")
    lines += ["", "by model", _head("model", "")]
    lines += [_line(row, row["model"] or "-", "") for row in report["by_model"]]
    lines += ["", f"most expensive runs, by input + output tokens (at most {_TOP})"]
    for row in report["top_runs"]:
        lines.append(_line(row, row["harness"] or "-", row["kind"]))
        about = f"  {row['about']}" if row["about"] else ""
        about += "  failed" if row["failed"] else ""
        lines.append(f"    {row['run']}  {', '.join(row['models']) or '-'}{about}")
    lines += ["", "input includes cached and cache-write tokens; ~ marks an estimate"] if report["records"] else []
    return lines + [f"note  {note}" for note in report["notes"]]


def _head(first: str, second: str) -> str:
    columns = "".join(f"{name:>16}" for name in ("input", "cached", "cache write", "output"))
    return f"{first:<28}{second:<16}{'runs':>6}{columns}"


def _line(row: Mapping[str, object], first: str, second: str) -> str:
    columns = "".join(f"{row[name]:>16,}" for name in ("input", "cached", "cache_write", "output"))
    mark = " ~" if row["estimated"] else ""
    return f"{first:<28}{second:<16}{row['runs']:>6,}{columns}{mark}"
