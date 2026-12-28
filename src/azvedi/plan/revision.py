"""The revision plan of a track: which of its units are due on the planning date, the longest overdue first."""

from __future__ import annotations

import dataclasses
import datetime
from collections.abc import Mapping, Set

from azvedi.contract import study
from azvedi.graph import model
from azvedi.plan import learner
from azvedi.plan import study as study_plan


@dataclasses.dataclass(frozen=True)
class Due:
    """One unit due for revision."""

    unit: str
    entry: learner.Entry
    due: datetime.date
    overdue: int  # days
    demonstrated: bool = False


@dataclasses.dataclass(frozen=True)
class Plan:
    """A revision plan; the counts cover the units of the track that are not due."""

    track: study.Track
    date: datetime.date
    due: tuple[Due, ...]
    later: int
    nearest: datetime.date | None  # the first date after the planning date
    undated: int  # studied, with no date
    not_studied: int
    targets_without_units: tuple[str, ...]
    unknown: tuple[str, ...]  # ids of the state file with no unit in the project


def plan(
    graph: model.Graph,
    track: study.Track,
    aliases: Mapping[str, str],
    progress: learner.Progress,
    date: datetime.date,
) -> Plan:
    """Compute what is due among the targets of the track and all they need."""
    selected = study_plan.scope(graph, track, aliases)
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    chosen = reached & selected.units
    studied = {unit: entry for unit, entry in progress.entries.items() if unit in chosen}
    dated = {unit: entry for unit, entry in studied.items() if entry.due}
    due = [Due(unit, entry, entry.due, (date - entry.due).days) for unit, entry in dated.items() if entry.due <= date]
    later = [entry.due for entry in dated.values() if entry.due > date]
    return Plan(
        track,
        date,
        tuple(sorted(due, key=lambda row: (row.due, row.entry.box, row.unit))),
        len(later),
        min(later, default=None),
        len(studied) - len(dated),
        len(chosen) - len(studied),
        tuple(target for target in selected.targets if target not in selected.units),
        progress.unknown,
    )


def with_demonstrated(revision: Plan, shown: Set[str]) -> Plan:
    """Mark the due units whose outcome is demonstrated."""
    due = tuple(dataclasses.replace(row, demonstrated=row.unit in shown) for row in revision.due)
    return dataclasses.replace(revision, due=due)
