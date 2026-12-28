"""What the reviews found: per unit, from the run folders and the `[review]` table of its data file.

A finding is one place and text of a unit; the newest run that reports it speaks for it. `late` is a finding
first reported in the last round of `review.max_rounds` or later, rounds counted from the latest full run. `open`
is a finding of the runs from the latest full run on and after the stamped one (a full review reads the whole unit
again, a stamp passed its gate) that no later run answered as resolved or obsolete and no decision closed: none
taken, or a major one marked fixed that waits for its confirmation. Findings record no kind. `days` run from the
first run to the stamp and are given only when every run of the unit holds its date and the runs the stamp names are
there.
"""

from __future__ import annotations

import collections
import dataclasses
import datetime
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.contract import schema, study, units
from azvedi.metrics import own
from azvedi.review import chain, records

DECISIONS = ("fixed", "rejected", "deferred", "undecided")
_NOTE = (
    "not recorded: a kind of a finding (only severity and blocking); days from the first run to the stamp are given "
    "only where every run of the unit holds its date"
)


@dataclasses.dataclass(frozen=True)
class UnitYield:
    """The reviews of one unit; `stamped` is the date of the stamp, empty without one; `days`: see the module."""

    unit: str
    runs: int
    full_runs: int
    rounds: int
    engines: tuple[str, ...]
    major: int
    minor: int
    blocking: int
    fixed: int
    rejected: int
    deferred: int
    undecided: int
    late: int
    open: int
    stamped: str
    days: int | None = None


@dataclasses.dataclass(frozen=True)
class _Finding:
    severity: str
    blocking: bool
    decision: str
    is_late: bool = False
    is_open: bool = False


def collect(root: Path, contract: study.Contract) -> list[UnitYield]:
    """One row per unit that was reviewed or stamped, ordered by id."""
    by_unit: dict[str, list[chain.ChainRun]] = collections.defaultdict(list)
    for folder, run in own.runs(root, contract):
        unit = units.resolve(run.unit, contract.aliases)
        by_unit[unit].append(chain.ChainRun(folder, run, records.load_result(folder)))
    stamps = {}
    for unit in units.discover(root, contract):
        if unit.data.is_file() and (review := records.load_review(unit.data)):
            stamps[unit.id] = review
    return [
        _unit(unit, by_unit.get(unit, []), stamps.get(unit), contract.max_rounds)
        for unit in sorted({*by_unit, *stamps})
    ]


def document(rows: Sequence[UnitYield]) -> dict[str, object]:
    """The report as one document."""
    counted = ("runs", "major", "minor", "blocking", *DECISIONS, "late", "open")
    total = {name: sum(getattr(row, name) for row in rows) for name in counted}
    return {
        "schema": 1,
        "report": "review",
        "units": [{n: v for n, v in dataclasses.asdict(row).items() if v is not None} for row in rows],
        "total": {"units": len(rows), "stamped": sum(bool(row.stamped) for row in rows), **total},
        "notes": [_NOTE],
    }


def text(report: Mapping[str, object]) -> list[str]:
    """The report as lines: one block per unit, then the totals."""
    lines = []
    for row in report["units"]:
        stamp = f"stamped {row['stamped']}" if row["stamped"] else "not stamped"
        stamp += f", {row['days']} days from the first run" if "days" in row else ""
        engines = ", ".join(row["engines"]) or "-"
        lines.append(row["unit"])
        lines.append(f"  runs {row['runs']} (full {row['full_runs']}), rounds {row['rounds']}, {engines}; {stamp}")
        lines.append(f"  {_counts(row)}")
    total = report["total"]
    lines.append(f"total: units {total['units']}, stamped {total['stamped']}, runs {total['runs']}")
    lines.append(f"  {_counts(total)}")
    return lines + [f"note  {note}" for note in report["notes"]]


def _counts(row: Mapping[str, object]) -> str:
    decided = ", ".join(f"{name} {row[name]}" for name in DECISIONS)
    return (
        f"findings major {row['major']}, minor {row['minor']}, blocking {row['blocking']}; {decided}; "
        f"late {row['late']}, open {row['open']}"
    )


def _unit(unit: str, runs: Sequence[chain.ChainRun], stamp: records.ReviewFile | None, max_rounds: int) -> UnitYield:
    """Count one unit; `runs` are its runs, oldest first."""
    findings = _findings(runs, stamp, max_rounds)
    decisions = collections.Counter(finding.decision for finding in findings)
    engines = {entry.run.reviewer for entry in runs}
    if stamp:
        engines |= {stamp.reviewer.engine, *(note.engine for note in stamp.runs)}
    rounds = _round_numbers(runs)
    return UnitYield(
        unit=unit,
        runs=len(runs),
        full_runs=sum(entry.run.mode == "full" for entry in runs),
        rounds=rounds[-1] if rounds else stamp.rounds,
        engines=tuple(sorted(engines)),
        major=sum(finding.severity == "major" for finding in findings),
        minor=sum(finding.severity == "minor" for finding in findings),
        blocking=sum(finding.blocking for finding in findings),
        late=sum(finding.is_late for finding in findings),
        open=sum(finding.is_open for finding in findings),
        stamped=stamp.date if stamp else "",
        days=_days(runs, stamp),
        **{name: decisions[name] for name in DECISIONS},
    )


def _days(runs: Sequence[chain.ChainRun], stamp: records.ReviewFile | None) -> int | None:
    """The days from the first run to the stamp; None when a date or a run the stamp names is missing.

    A run records UTC and the stamp the local date, so the run's time is read as a local date too.
    """
    if not stamp or not runs or not all(entry.run.at for entry in runs):
        return None
    if not {stamp.run, *(note.id for note in stamp.runs)} <= {entry.run.id for entry in runs}:
        return None
    try:
        first = min(datetime.datetime.fromisoformat(entry.run.at) for entry in runs)
        days = (datetime.date.fromisoformat(stamp.date) - first.astimezone().date()).days
    except ValueError as error:
        raise schema.RecordError(f"the runs or the stamp {stamp.run} hold a date that is none: {error}") from error
    return days if days >= 0 else None


def _round_numbers(runs: Sequence[chain.ChainRun]) -> list[int]:
    """The round of each run: counted from the latest full run of a reviewer that can stamp (R49.1)."""
    numbers, number = [], 0
    for entry in runs:
        is_start = entry.run.mode == "full" and entry.run.reviewer_level != "worker"
        number = 1 if is_start else number + 1
        numbers.append(number)
    return numbers


def _findings(runs: Sequence[chain.ChainRun], stamp: records.ReviewFile | None, max_rounds: int) -> list[_Finding]:
    """Every finding of the runs once, then the remarks only the data file still holds."""
    newest_first = tuple(reversed(runs))
    rounds = _round_numbers(runs)[::-1]
    kept = {}
    if stamp:
        for remarks, decision in ((stamp.rejected, "rejected"), (stamp.deferred, "deferred")):
            kept.update({(remark.place, remark.text): (remark, decision) for remark in remarks})
    speaking: dict[tuple[str, str], tuple[int, records.ReviewFinding]] = {}
    first_round: dict[tuple[str, str], int] = {}
    for index, entry in enumerate(newest_first):
        for finding in entry.result.findings:
            key = (finding.place, finding.text)
            speaking.setdefault(key, (index, finding))
            first_round[key] = rounds[index]  # an older run overwrites: the first report stays
    standing = _standing(newest_first, stamp)
    found = []
    for key, (index, finding) in speaking.items():
        disposition = chain.latest(newest_first[index], newest_first[:index], finding)
        decision = disposition.decision if disposition else (kept[key][1] if key in kept else "undecided")
        waits = decision == "undecided" or (decision == "fixed" and finding.is_major)
        found.append(
            _Finding(
                finding.severity,
                finding.blocking,
                decision,
                is_late=first_round[key] >= max_rounds,
                is_open=index < standing and waits and not chain.settled(newest_first, index, finding),
            )
        )
    found += [
        _Finding(remark.severity, blocking=False, decision=decision)
        for key, (remark, decision) in kept.items()
        if key not in speaking
    ]
    return found


def _standing(newest_first: Sequence[chain.ChainRun], stamp: records.ReviewFile | None) -> int:
    """How many of the newest runs may hold open findings: down to the latest full one, above the stamped one."""
    for index, entry in enumerate(newest_first):
        if stamp and entry.run.id == stamp.run:
            return index
        if entry.run.mode == "full" and entry.run.reviewer_level != "worker":
            return index + 1
    return len(newest_first)
