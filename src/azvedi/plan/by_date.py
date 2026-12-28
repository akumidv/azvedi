"""The by-date plan: what a track needs, laid out week by week until a deadline.

Everything here is computed from values; the planning date, the deadline and the weekly minutes come in as arguments.
The order is the study plan's, the revision dates are those of `learner.ladder_step`.
"""

from __future__ import annotations

import collections
import dataclasses
import datetime
import heapq
from collections.abc import Callable, Mapping, Sequence, Set

from azvedi.contract import study
from azvedi.graph import order
from azvedi.plan import learner
from azvedi.plan import study as study_plan

HOURS, MATERIAL, CHAIN = "insufficient-hours", "missing-material", "chain-too-long"  # why a target is not covered
_WEEK = 7
_DAY = datetime.timedelta(days=1)


@dataclasses.dataclass(frozen=True)
class Budget:
    """The time of a plan. The deadline is not a study day; a missing effort is unknown."""

    date: datetime.date
    deadline: datetime.date
    weekly_minutes: int
    ladder: tuple[int, ...]
    study_minutes: int | None = None  # the default for a unit that declares no effort
    revision_minutes: int | None = None


@dataclasses.dataclass(frozen=True)
class Item:
    """The first study of one unit in one week; `minutes` is None when the effort is unknown.

    `added_for` is set for a unit that takes time the covered targets leave: the first uncovered target that needs it.
    """

    unit: str
    minutes: int | None
    continued: bool = False
    added_for: str = ""


@dataclasses.dataclass(frozen=True)
class Week:
    """Seven days from the planning date, or the shorter rest before the deadline; `end` is its last day."""

    start: datetime.date
    end: datetime.date
    available: int  # minutes
    used: int = 0
    items: tuple[Item, ...] = ()
    revisions: int = 0  # those finished in this week


@dataclasses.dataclass(frozen=True)
class Chain:
    """A chain of hard prerequisites, the first to study first."""

    units: tuple[str, ...] = ()
    minutes: int = 0  # of the known efforts
    unknown: int = 0  # units of the chain with no known effort


@dataclasses.dataclass(frozen=True)
class Uncovered:
    """A target the plan does not reach; `path` is the chain that is too long or the way to the missing material."""

    target: str
    reason: str
    path: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Plan:
    """A by-date plan; `needed_*` are the minutes of everything reachable, covered or not."""

    track: study.Track
    budget: Budget
    weeks: tuple[Week, ...]
    targets: tuple[str, ...]
    covered: tuple[str, ...]
    uncovered: tuple[Uncovered, ...]
    chain: Chain
    needed_study: int
    needed_revision: int
    unpaid_revisions: int
    unknown_effort: tuple[str, ...]  # scheduled units with no known effort
    on_default: int  # scheduled units on the default time
    lower_bound: bool
    practice: tuple[str, ...] = ()  # units of the track with a practice part
    with_state: bool = False
    unknown_ids: tuple[str, ...] = ()

    @property
    def available(self) -> int:
        """The minutes of all weeks."""
        return sum(week.available for week in self.weeks)

    @property
    def fits(self) -> bool:
        """Whether every target is covered and every revision is paid."""
        return not self.uncovered and not self.unpaid_revisions


@dataclasses.dataclass(frozen=True)
class _Run:
    """One layout of a set of units over the weeks."""

    weeks: tuple[Week, ...]
    waiting: frozenset[str]  # units given and not studied to their end
    unpaid: int  # revisions due before the deadline and not finished

    @property
    def fits(self) -> bool:
        return not self.waiting and not self.unpaid


class _Ledger:
    """What is still to do while the weeks of one layout are filled."""

    def __init__(
        self,
        units: Sequence[str],
        efforts: Mapping[str, int | None],
        entries: Mapping[str, learner.Entry],
        budget: Budget,
    ) -> None:
        self.budget = budget
        self.efforts = efforts
        self.waiting = collections.deque(units)
        self.rest = 0  # minutes left of the first waiting unit, once it is started
        self.owed = 0  # minutes left of the first revision, once it is started
        self.due = [(entry.due, unit, entry) for unit, entry in entries.items() if entry.due]
        heapq.heapify(self.due)

    def week(self, span: Week) -> Week:
        """Fill one week: revisions first, then new units."""
        left, revisions = self._revise(span)
        items, left = ((), left) if self.owed else self._study(left)
        for item in items:
            if not self.waiting or item.unit != self.waiting[0]:  # it was studied to its end
                self._enter(item.unit, learner.ladder_step(None, learner.COMPLETED, span.end, self.budget.ladder))
        return dataclasses.replace(span, used=span.available - left, items=items, revisions=revisions)

    def unpaid(self) -> int:
        """The revisions due before the deadline that no week has finished."""
        return sum(due < self.budget.deadline for due, _, _ in self.due)

    def _revise(self, span: Week) -> tuple[int, int]:
        """Pay the revisions due by the end of the week; return the minutes left and the revisions finished."""
        left, finished, cost = span.available, 0, self.budget.revision_minutes
        while self.due and self.due[0][0] <= span.end:
            if cost is not None:
                owed = self.owed or cost
                paid = min(owed, left)
                left -= paid
                self.owed = owed - paid
                if self.owed:
                    break
            due, unit, entry = heapq.heappop(self.due)
            done = max(due, span.start)  # on its date, or as soon as the plan reaches an overdue one
            self._enter(unit, learner.ladder_step(entry, learner.COMPLETED, done, self.budget.ladder))
            finished += 1
        return left, finished

    def _study(self, left: int) -> tuple[tuple[Item, ...], int]:
        items = []
        while self.waiting:
            unit = self.waiting[0]
            effort = self.efforts[unit]
            if effort is None:
                items.append(Item(unit, None))
                self.waiting.popleft()
                continue
            if not left:
                break
            rest = self.rest or effort
            spent = min(left, rest)
            items.append(Item(unit, spent, rest < effort))
            left -= spent
            self.rest = rest - spent
            if not self.rest:
                self.waiting.popleft()
        return tuple(items), left

    def _enter(self, unit: str, entry: learner.Entry) -> None:
        if entry.due < self.budget.deadline:
            heapq.heappush(self.due, (entry.due, unit, entry))


def plan(
    computed: study_plan.Plan,
    selected: study_plan.Scope,
    budget: Budget,
    entries: Mapping[str, learner.Entry],
    declared: Mapping[str, int],
) -> Plan:
    """Lay the study plan of a track out until the deadline.

    `entries` is the learner's progress by unit: a unit in it is not studied again, it is only revised. `declared` holds
    the `effort_minutes` of the units that have one. Targets are taken in the order of the track, which is their
    priority; one is covered when it, all it needs and the revisions still fit. The time left then goes to the units of
    the targets that hours or a chain left uncovered.
    """
    spans = _spans(budget)
    available = sum(span.available for span in spans)
    new = [step.unit for step in computed.steps if step.unit not in entries]
    efforts = {unit: declared.get(unit, budget.study_minutes) for unit in new}
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    revised = {unit: entry for unit, entry in entries.items() if unit in reached}
    hard = selected.relations.hard
    blocked = {row.target: row.paths[0][1] for row in computed.blocked}
    kept: set[str] = set()
    covered, uncovered = [], []
    for target in computed.targets:
        if target in blocked:
            uncovered.append(Uncovered(target, MATERIAL, blocked[target]))
            continue
        needed = selected.needed[target]
        own = _longest([unit for unit in new if unit in needed], hard, efforts)
        if own.minutes > available:
            uncovered.append(Uncovered(target, CHAIN, own.units))
            continue
        if not needed.isdisjoint(set(new) - kept):
            trial = [unit for unit in new if unit in kept or unit in needed]
            if not _run(spans, trial, efforts, revised, budget).fits:
                uncovered.append(Uncovered(target, HOURS))
                continue
            kept = set(trial)
        covered.append(target)
    chosen = [unit for unit in new if unit in kept]
    short = {row.target: selected.needed[row.target] for row in uncovered if row.reason != MATERIAL}
    added = _fill(chosen, new, short, hard, lambda given: _run(spans, given, efforts, revised, budget))
    scheduled = [*chosen, *added]
    final = _run(spans, scheduled, efforts, revised, budget)
    full = _run(spans, new, efforts, revised, budget)
    revisions = sum(week.revisions for week in full.weeks) + full.unpaid
    return Plan(
        computed.track,
        budget,
        _marked(final.weeks, added),
        computed.targets,
        tuple(covered),
        tuple(uncovered),
        _longest(new, hard, efforts),
        sum(efforts[unit] or 0 for unit in new),
        revisions * (budget.revision_minutes or 0),
        final.unpaid,
        tuple(unit for unit in scheduled if efforts[unit] is None),
        sum(unit not in declared and efforts[unit] is not None for unit in scheduled),
        any(efforts[unit] is None for unit in new) or (budget.revision_minutes is None and revisions > 0),
    )


def _fill(
    chosen: Sequence[str],
    unstudied: Sequence[str],
    short: Mapping[str, Set[str]],
    hard: order.Adjacency,
    lay: Callable[[Sequence[str]], _Run],
) -> dict[str, str]:
    """Return the units that take the time `chosen` leaves, each with its target, in the order they are laid out.

    `short` holds what each uncovered target needs, in the order of the track; `unstudied` is in the study order. A unit
    goes after all others, so it delays no study of them. It is taken when its prerequisites are, it is begun before
    the deadline and every revision is still paid. The first one not finished by the deadline is the last one taken.
    """
    added: dict[str, str] = {}
    placed, tried, new = set(chosen), set(chosen), set(unstudied)
    for target, needed in short.items():
        for unit in unstudied:
            if unit not in needed or unit in tried or not hard.get(unit, set()) & new <= placed:
                continue
            tried.add(unit)
            run = lay([*chosen, *added, unit])
            if run.unpaid or not any(item.unit == unit for week in run.weeks for item in week.items):
                continue
            added[unit] = target
            placed.add(unit)
            if unit in run.waiting:
                return added
    return added


def _marked(weeks: Sequence[Week], added: Mapping[str, str]) -> tuple[Week, ...]:
    """Return the weeks with the target of each added unit at its items."""
    return tuple(
        dataclasses.replace(
            week, items=tuple(dataclasses.replace(item, added_for=added.get(item.unit, "")) for item in week.items)
        )
        for week in weeks
    )


def _spans(budget: Budget) -> tuple[Week, ...]:
    """The empty weeks up to the deadline; a shorter last one gets its share of the weekly minutes by days."""
    spans = []
    start = budget.date
    while start < budget.deadline:
        days = min(_WEEK, (budget.deadline - start).days)
        spans.append(Week(start, start + (days - 1) * _DAY, budget.weekly_minutes * days // _WEEK))
        start += days * _DAY
    return tuple(spans)


def _run(
    spans: Sequence[Week],
    units: Sequence[str],
    efforts: Mapping[str, int | None],
    entries: Mapping[str, learner.Entry],
    budget: Budget,
) -> _Run:
    ledger = _Ledger(units, efforts, entries, budget)
    weeks = tuple(ledger.week(span) for span in spans)
    return _Run(weeks, frozenset(ledger.waiting), ledger.unpaid())


def _longest(units: Sequence[str], hard: order.Adjacency, efforts: Mapping[str, int | None]) -> Chain:
    """The chain of the most known minutes, then of the most units, among `units`, which are in the study order."""
    ending: dict[str, Chain] = {}
    empty = Chain()
    for unit in units:
        needs: Set[str] = hard.get(unit, set())
        before = max((ending[other] for other in sorted(needs) if other in ending), key=_length, default=empty)
        effort = efforts[unit]
        ending[unit] = Chain((*before.units, unit), before.minutes + (effort or 0), before.unknown + (effort is None))
    return max(ending.values(), key=_length, default=empty)


def _length(chain: Chain) -> tuple[int, int]:
    return chain.minutes, len(chain.units)
