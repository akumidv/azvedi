"""The author plan: what to write or finish next, the most unblocking first."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping

from azvedi.contract import study, units
from azvedi.graph import model, order
from azvedi.plan import study as study_plan
from azvedi.status import derived

MISSING = "missing"  # a row's `what`; else the derived status of the unit


@dataclasses.dataclass(frozen=True)
class Row:
    """A unit to write or finish; `targets` are the targets it holds up, `named_by` the units that name a gap."""

    unit: str
    what: str
    targets: tuple[str, ...]
    named_by: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Plan:
    """An author plan."""

    track: study.Track
    targets: tuple[str, ...]
    rows: tuple[Row, ...]
    circles: tuple[study_plan.Circle, ...]


def plan(graph: model.Graph, track: study.Track, statuses: Mapping[str, str], aliases: Mapping[str, str]) -> Plan:
    """List the gaps and the units not verified among the targets and what they need."""
    selected = study_plan.scope(graph, track, aliases)
    relations = selected.relations
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    entries = [units.resolve(entry, aliases) for entry in track.route]
    reached |= {entry for entry in entries if not any(study_plan.covers(entry, unit) for unit in selected.units)}
    # A circle of required edges blocks a learner, not the order of writing: inside it the edges only break ties.
    hard = {unit: set(needs) for unit, needs in relations.hard.items()}
    soft = {unit: set(needs) for unit, needs in relations.soft.items()}
    for circle in relations.hard_circles:
        for unit in circle:
            inside = hard[unit] & set(circle)
            hard[unit] -= inside
            soft.setdefault(unit, set()).update(inside)
    _, taken = study_plan.route_places(track.route, reached, relations.adds, aliases)
    last = len(track.route)
    sequence = order.ordered(
        reached,
        hard,
        soft,
        lambda unit: (taken.get(unit, last), statuses.get(unit) != derived.VERIFIED, unit),
        (*relations.text_circles, *relations.hard_circles),
    )
    rows = [
        Row(
            unit,
            statuses[unit] if unit in selected.units else MISSING,
            tuple(target for target in selected.targets if unit in selected.needed[target]),
            ()
            if unit in selected.units
            else tuple(sorted({edge.unit for edge in selected.edges if edge.needs == unit})),
        )
        for unit in sequence
        if unit not in selected.units or statuses[unit] != derived.VERIFIED
    ]
    circles = [
        study_plan.Circle("required", circle, order.cycle(circle, relations.hard))
        for circle in relations.hard_circles
        if reached & set(circle)
    ]
    # the sort is stable: rows that unblock equally many keep the study order
    return Plan(track, selected.targets, tuple(sorted(rows, key=lambda row: -len(row.targets))), tuple(circles))
