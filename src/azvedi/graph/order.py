"""Circles, closure, paths and the order of units. Pure functions of edges and ids."""

from __future__ import annotations

import collections
import dataclasses
from collections.abc import Callable, Collection, Iterable, Mapping, Set

from azvedi.graph import model

Adjacency = Mapping[str, Set[str]]  # unit id = the ids it needs


@dataclasses.dataclass(frozen=True)
class Relations:
    """The active edges sorted by what they do in a plan.

    `adds` brings prerequisites into a plan, `hard` orders them, `soft` only breaks ties. A circle of `adds` with a
    link of the text is a `text_circles` entry: its links became preferences. A circle left in `hard` is made of
    required edges.
    """

    adds: Adjacency
    hard: Adjacency
    soft: Adjacency
    text_circles: tuple[tuple[str, ...], ...]
    hard_circles: tuple[tuple[str, ...], ...]


def settle(edges: Iterable[model.Edge]) -> Relations:
    """Sort the edges; the conditions and proposals are filtered before this."""
    pairs: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for edge in edges:
        pairs[edge.need].add((edge.unit, edge.needs))
    adding = pairs[model.REQUIRED] | pairs[model.TEXT]
    links = pairs[model.TEXT] - pairs[model.REQUIRED]
    demoted: set[tuple[str, str]] = set()
    text_circles = []
    for circle in circles(_adjacency(adding)):
        inside = {(unit, needs) for unit, needs in links if unit in circle and needs in circle}
        if inside:
            demoted |= inside
            text_circles.append(circle)
    hard = _adjacency(adding - demoted)
    return Relations(
        _adjacency(adding),
        hard,
        _adjacency((demoted | pairs[model.HELPFUL]) - (adding - demoted)),
        tuple(text_circles),
        circles(hard),
    )


def _adjacency(pairs: Iterable[tuple[str, str]]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = collections.defaultdict(set)
    for unit, needs in pairs:
        found[unit].add(needs)
    return dict(found)


def circles(needs: Adjacency) -> tuple[tuple[str, ...], ...]:
    """Return the strongly connected components that hold a circle, each sorted, in the order of their first id."""
    needed_by: dict[str, set[str]] = collections.defaultdict(set)
    for unit, others in needs.items():
        for other in others:
            needed_by[other].add(unit)
    found, seen = [], set()
    for unit in sorted(needs):
        if unit in seen:
            continue
        component = closure((unit,), needs) & closure((unit,), needed_by)
        seen |= component
        if len(component) > 1 or unit in needs[unit]:
            found.append(tuple(sorted(component)))
    return tuple(found)


def closure(start: Iterable[str], needs: Adjacency) -> set[str]:
    """Return the ids with everything they need, directly or through others."""
    found = set(start)
    waiting = list(found)
    while waiting:
        for other in needs.get(waiting.pop(), ()):
            if other not in found:
                found.add(other)
                waiting.append(other)
    return found


def path(start: str, ends: Collection[str], needs: Adjacency) -> tuple[str, ...]:
    """Return the shortest chain from `start` to one of `ends`, ties by id; empty when there is none."""
    if start in ends:
        return (start,)
    came = {start: ""}
    waiting = collections.deque([start])
    while waiting:
        node = waiting.popleft()
        for other in sorted(needs.get(node, ())):
            if other in came:
                continue
            came[other] = node
            if other in ends:
                chain = [other]
                while came[chain[-1]]:
                    chain.append(came[chain[-1]])
                return tuple(reversed(chain))
            waiting.append(other)
    return ()


def cycle(circle: tuple[str, ...], needs: Adjacency) -> tuple[str, ...]:
    """Return one shortest cycle through the first id of a circle, the id repeated at its end."""
    first = circle[0]
    inside = {unit: needs.get(unit, set()) & set(circle) for unit in circle}
    if first in inside[first]:
        return (first, first)
    back = [(path(other, {first}, inside), other) for other in sorted(inside[first])]
    shortest = min((found for found, _ in back if found), key=len)
    return (first, *shortest)


def ordered(
    units: Set[str],
    hard: Adjacency,
    soft: Adjacency,
    key: Callable[[str], tuple],
    blocks: Iterable[Collection[str]] = (),
) -> list[str]:
    """Order the units: every hard prerequisite first, then preferences, then `key`.

    A preference never stops the order. A circle given in `blocks` is placed whole, its units one after another,
    after everything any of them needs from outside and before everything that needs one of them; otherwise a unit
    of the circle could come after a target it was planned for. `hard` must hold no circle among the units.
    """
    block_of = {unit: frozenset(block) for block in blocks for unit in block}
    waiting = {block_of.get(unit, frozenset((unit,))) & units for unit in units}
    remaining = set(units)
    result: list[str] = []
    while waiting:
        ready = [group for group in waiting if not _needed(group, hard) & (remaining - group)]
        if not ready:
            raise ValueError(f"a circle of required prerequisites among {', '.join(sorted(remaining))}")
        best = min(
            ready,
            key=lambda group: (bool(_needed(group, soft) & (remaining - group)), min(key(unit) for unit in group)),
        )
        waiting.remove(best)
        remaining -= best
        result += ordered(best, hard, soft, key) if len(best) > 1 else best
    return result


def _needed(group: Iterable[str], needs: Adjacency) -> set[str]:
    return set().union(*(needs.get(unit, ()) for unit in group))
