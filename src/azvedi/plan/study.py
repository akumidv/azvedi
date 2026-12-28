"""The study plan of a track: what its targets need, in order, and what cannot be reached."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence, Set

from azvedi.contract import study, units
from azvedi.graph import model, order
from azvedi.status import derived

UNREVIEWED, UNKNOWN = "unreviewed-ordering", "unknown-prerequisites"  # the flags of a step
STUDIED = "studied"  # a flag the learner state adds; it moves nothing
GAP, CIRCLE, UNVERIFIED = "gap", "cycle", "unverified"  # the kinds of blocker


@dataclasses.dataclass(frozen=True)
class Step:
    """One unit to study; `targets` are the targets that require it."""

    unit: str
    targets: tuple[str, ...]
    flags: tuple[str, ...]


@dataclasses.dataclass(frozen=True, order=True)
class Blocker:
    """Why targets cannot be reached: one gap, one circle of required edges or one unit that is not verified.

    `frees` lists the targets that resolving it alone would make available, `blocks` every target that needs it;
    `named_by` lists the units whose declarations name a gap.
    """

    kind: str
    units: tuple[str, ...]
    named_by: tuple[str, ...] = ()
    frees: tuple[str, ...] = ()
    blocks: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Blocked:
    """An unreachable target with the path to each thing that stops it."""

    target: str
    paths: tuple[tuple[str, tuple[str, ...]], ...]  # (kind of blocker, chain from the target)


@dataclasses.dataclass(frozen=True)
class Circle:
    """A circle the plan meets; `path` shows one cycle of a `required` circle."""

    kind: str  # `text`: its links became preferences; `required`: it blocks
    units: tuple[str, ...]
    path: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Conflict:
    """Two route entries, earlier one first, that a prerequisite turned round: `later` had to come before `unit`."""

    first: str
    second: str
    unit: str
    later: str


@dataclasses.dataclass(frozen=True)
class Proposal:
    """A proposed edge and what acknowledging it would change; `moved` holds (unit, old place, new place)."""

    unit: str
    needs: str
    need: str
    added: tuple[str, ...]
    removed: tuple[str, ...]
    moved: tuple[tuple[str, int, int], ...]


@dataclasses.dataclass(frozen=True)
class Plan:
    """A study plan."""

    track: study.Track
    verified_only: bool
    targets: tuple[str, ...]
    steps: tuple[Step, ...]
    blocked: tuple[Blocked, ...]
    blockers: tuple[Blocker, ...]
    circles: tuple[Circle, ...]
    route_conflicts: tuple[Conflict, ...]
    route_gaps: tuple[str, ...]
    proposals: tuple[Proposal, ...]
    notes: tuple[model.Note, ...]

    @property
    def is_blocked_by_circle(self) -> bool:
        """Whether a circle of required edges stops a target."""
        return any(blocker.kind == CIRCLE for blocker in self.blockers)


@dataclasses.dataclass(frozen=True)
class Scope:
    """What a track selects from the graph, before anything is ordered."""

    units: frozenset[str]
    edges: tuple[model.Edge, ...]  # those whose condition holds, proposals left out
    proposed: tuple[model.Edge, ...]
    relations: order.Relations
    targets: tuple[str, ...]
    needed: Mapping[str, Set[str]]  # target = it and everything it needs


def select_track(contract: study.Contract, track_id: str, outcomes: Sequence[str]) -> study.Track:
    """The track of a plan: the named one, an ad-hoc one for `outcomes`, else the default one, else every unit."""
    if outcomes:
        return study.Track("", contract.goal, targets=tuple(outcomes))
    name = track_id or contract.default_track
    if not name:
        return study.Track("", contract.goal)
    if name not in contract.tracks:
        declared = ", ".join(sorted(contract.tracks)) or "none"
        raise ValueError(f"no track {name!r} in [plan.tracks] of study.toml; declared: {declared}")
    return contract.tracks[name]


def covers(entry: str, unit: str) -> bool:
    """Whether an entry of `targets` or `route` names the unit, itself or through a folder above it."""
    return unit == entry or unit.startswith(f"{entry}/")


def scope(graph: model.Graph, track: study.Track, aliases: Mapping[str, str]) -> Scope:
    """Drop the edges whose condition does not hold, then settle circles and find what each target needs."""
    wanted = {"goal": track.goal, "role": track.role, "branch": track.branch}
    active = [
        edge
        for edge in graph.edges
        if all(not value or value == wanted[name] for name, value in dataclasses.asdict(edge.when).items())
    ]
    edges = tuple(edge for edge in active if edge.asserted_by != model.PROPOSED)
    relations = order.settle(edges)
    known = graph.units
    targets: list[str] = []
    for entry in (units.resolve(entry, aliases) for entry in track.targets):
        targets += sorted(unit for unit in known if covers(entry, unit)) or [entry]
    if not track.targets:
        targets = sorted(known)
    targets = list(dict.fromkeys(targets))
    return Scope(
        known,
        edges,
        tuple(edge for edge in active if edge.asserted_by == model.PROPOSED),
        relations,
        tuple(targets),
        {target: order.closure((target,), relations.adds) for target in targets},
    )


def route_places(
    route: Sequence[str], planned: Set[str], adds: order.Adjacency, aliases: Mapping[str, str]
) -> tuple[dict[str, int], dict[str, int]]:
    """Return each unit's own place in the route and the place it takes: the earliest of those that need it."""
    entries = [units.resolve(entry, aliases) for entry in route]
    own = {
        unit: place
        for unit in planned
        if (place := next((n for n, entry in enumerate(entries) if covers(entry, unit)), None)) is not None
    }
    inside = {unit: adds.get(unit, set()) & planned for unit in planned}
    taken: dict[str, int] = {}
    for unit in sorted(own, key=lambda unit: (own[unit], unit)):
        for needed in order.closure((unit,), inside):
            taken.setdefault(needed, own[unit])
    return own, taken


def plan(
    graph: model.Graph,
    track: study.Track,
    statuses: Mapping[str, str],
    aliases: Mapping[str, str],
    *,
    verified_only: bool = False,
) -> Plan:
    """Compute the study plan of a track; proposals are listed and order nothing."""
    computed = _computed(graph, track, statuses, aliases, verified_only=verified_only)
    proposals = []
    selected = scope(graph, track, aliases)
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    before = [step.unit for step in computed.steps]
    for edge in (edge for edge in selected.proposed if edge.unit in reached):
        acknowledged = dataclasses.replace(
            graph, edges=tuple(dataclasses.replace(e, asserted_by=model.HUMAN) if e == edge else e for e in graph.edges)
        )
        changed = _computed(acknowledged, track, statuses, aliases, verified_only=verified_only)
        after = [step.unit for step in changed.steps]
        proposals.append(
            Proposal(
                edge.unit,
                edge.needs,
                edge.need,
                tuple(unit for unit in after if unit not in set(before)),
                tuple(unit for unit in before if unit not in set(after)),
                _moved(before, after),
            )
        )
    return dataclasses.replace(computed, proposals=tuple(proposals))


def with_studied(computed: Plan, ready: Set[str]) -> Plan:
    """Flag the steps the learner has marked ready; the order and the membership stay."""
    steps = tuple(
        dataclasses.replace(step, flags=(*step.flags, STUDIED)) if step.unit in ready else step
        for step in computed.steps
    )
    return dataclasses.replace(computed, steps=steps)


def _computed(
    graph: model.Graph,
    track: study.Track,
    statuses: Mapping[str, str],
    aliases: Mapping[str, str],
    *,
    verified_only: bool,
) -> Plan:
    selected = scope(graph, track, aliases)
    relations = selected.relations
    circle_of = {unit: circle for circle in relations.hard_circles for unit in circle}
    stops = {}
    for target, needed in selected.needed.items():
        found = set()
        for unit in needed:
            if unit not in selected.units:
                found.add((GAP, (unit,)))
                continue
            if unit in circle_of:
                found.add((CIRCLE, circle_of[unit]))
            if verified_only and statuses.get(unit) != derived.VERIFIED:
                found.add((UNVERIFIED, (unit,)))
        stops[target] = sorted(found)
    reachable = [target for target in selected.targets if not stops[target]]
    planned = set().union(*(selected.needed[target] for target in reachable)) if reachable else set()
    own, taken = route_places(track.route, planned, relations.adds, aliases)
    last = len(track.route)
    sequence = order.ordered(
        planned,
        relations.hard,
        relations.soft,
        lambda unit: (taken.get(unit, last), statuses.get(unit) != derived.VERIFIED, unit),
        relations.text_circles,
    )
    steps = _steps(graph, selected, sequence, statuses)
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    circles = [Circle("text", circle) for circle in relations.text_circles if reached & set(circle)]
    circles += [
        Circle("required", circle, order.cycle(circle, relations.hard))
        for circle in relations.hard_circles
        if reached & set(circle)
    ]
    entries = [units.resolve(entry, aliases) for entry in track.route]
    return Plan(
        track,
        verified_only,
        selected.targets,
        steps,
        tuple(
            Blocked(target, tuple((kind, _chain(target, kind, held, relations)) for kind, held in stops[target]))
            for target in selected.targets
            if stops[target]
        ),
        _blockers(selected, stops),
        tuple(circles),
        _conflicts(entries, sequence, own, relations),
        tuple(entry for entry in entries if not any(covers(entry, unit) for unit in selected.units)),
        (),
        tuple(note for note in graph.notes if note.unit in reached),
    )


def _steps(
    graph: model.Graph, selected: Scope, sequence: Sequence[str], statuses: Mapping[str, str]
) -> tuple[Step, ...]:
    requiring: dict[str, list[str]] = {}
    for target in selected.targets:
        for unit in selected.needed[target]:
            requiring.setdefault(unit, []).append(target)
    planned = set(sequence)
    ordering = {edge.unit for edge in selected.edges if edge.needs in planned and edge.needs != edge.unit}
    unknown = {node.id for node in graph.nodes if node.state == model.UNKNOWN}
    steps = []
    for unit in sequence:
        flags = []
        if unit in ordering and statuses.get(unit) != derived.VERIFIED:
            flags.append(UNREVIEWED)
        if unit in unknown:
            flags.append(UNKNOWN)
        steps.append(Step(unit, tuple(requiring[unit]), tuple(flags)))
    return tuple(steps)


def _chain(target: str, kind: str, held: tuple[str, ...], relations: order.Relations) -> tuple[str, ...]:
    """The path from the target to the blocker; a circle is followed by one trip round it."""
    chain = order.path(target, set(held), relations.adds)
    if kind != CIRCLE:
        return chain
    around = order.cycle(held, relations.hard)
    if chain[-1] in around:
        start = around.index(chain[-1])
        around = around[start:-1] + around[: start + 1]
        return chain + around[1:]
    return chain + around


def _blockers(selected: Scope, stops: Mapping[str, Sequence[tuple[str, tuple[str, ...]]]]) -> tuple[Blocker, ...]:
    blocked: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for target in selected.targets:
        for blocker in stops[target]:
            blocked.setdefault(blocker, []).append(target)
    found = [
        Blocker(
            kind,
            held,
            tuple(sorted({edge.unit for edge in selected.edges if edge.needs in held})) if kind == GAP else (),
            tuple(target for target in targets if len(stops[target]) == 1),
            tuple(targets),
        )
        for (kind, held), targets in blocked.items()
    ]
    return tuple(sorted(found, key=lambda blocker: (-len(blocker.blocks), blocker.kind, blocker.units)))


def _conflicts(
    entries: Sequence[str], sequence: Sequence[str], own: Mapping[str, int], relations: order.Relations
) -> tuple[Conflict, ...]:
    """Every pair of route entries that a prerequisite turned round, with the first units that show it."""
    place = {unit: number for number, unit in enumerate(sequence)}
    needs = {
        unit: (relations.adds.get(unit, set()) | relations.soft.get(unit, set())) & place.keys() for unit in sequence
    }
    found: dict[tuple[int, int], Conflict] = {}
    for unit in sequence:
        if unit not in own:
            continue
        for later in sorted(order.closure((unit,), needs), key=place.__getitem__):
            if later in own and own[later] > own[unit] and place[later] < place[unit]:
                pair = (own[unit], own[later])
                found.setdefault(pair, Conflict(entries[pair[0]], entries[pair[1]], unit, later))
    return tuple(found[pair] for pair in sorted(found))


def _moved(before: Sequence[str], after: Sequence[str]) -> tuple[tuple[str, int, int], ...]:
    """The fewest units that changed place between two orders: those outside their longest common subsequence."""
    common = set(before) & set(after)
    old = [unit for unit in before if unit in common]
    new = [unit for unit in after if unit in common]
    lengths = [[0] * (len(new) + 1) for _ in range(len(old) + 1)]
    for i in range(len(old) - 1, -1, -1):
        for j in range(len(new) - 1, -1, -1):
            lengths[i][j] = lengths[i + 1][j + 1] + 1 if old[i] == new[j] else max(lengths[i + 1][j], lengths[i][j + 1])
    kept = set()
    i = j = 0
    while i < len(old) and j < len(new):
        if old[i] == new[j]:
            kept.add(old[i])
            i, j = i + 1, j + 1
        elif lengths[i + 1][j] >= lengths[i][j + 1]:
            i += 1
        else:
            j += 1
    return tuple((unit, before.index(unit) + 1, after.index(unit) + 1) for unit in new if unit not in kept)
