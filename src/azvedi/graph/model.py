"""The graph as frozen values, and its building from declarations."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence

from azvedi.contract import skeleton

REQUIRED, TEXT, HELPFUL = "required", "text", "helpful"  # the three strengths of a prerequisite
HUMAN, PROPOSED = "human", "model-proposed"
DECLARED, NOTHING, UNKNOWN = "declared", "nothing", "unknown"  # what a unit says about its prerequisites
UNIT, GAP = "unit", "gap"
MISSING = "missing"  # why a gap is one; else the kind of page that was named: `section` or `theme`


@dataclasses.dataclass(frozen=True, order=True)
class Edge:
    """`unit` needs `needs`."""

    unit: str
    needs: str
    need: str
    when: skeleton.Condition = dataclasses.field(default_factory=skeleton.Condition)
    asserted_by: str = HUMAN
    extracted_by: str = "parser"


@dataclasses.dataclass(frozen=True, order=True)
class Note:
    """A link of a prerequisites part to a section or theme page: it draws no edge."""

    unit: str
    page: str


@dataclasses.dataclass(frozen=True)
class Declaration:
    """What one unit says about its prerequisites."""

    unit: str
    state: str
    edges: tuple[Edge, ...] = ()
    notes: tuple[Note, ...] = ()


@dataclasses.dataclass(frozen=True, order=True)
class Node:
    """A unit with its declaration state, or a gap with the reason it is one."""

    id: str
    kind: str
    state: str


@dataclasses.dataclass(frozen=True)
class Graph:
    """Nodes, edges and notes, each sorted."""

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    notes: tuple[Note, ...] = ()

    @property
    def units(self) -> frozenset[str]:
        """The ids of the units."""
        return frozenset(node.id for node in self.nodes if node.kind == UNIT)


def build(declarations: Sequence[Declaration], pages: Mapping[str, str]) -> Graph:
    """Join the declarations; a named prerequisite that is no unit becomes a gap. `pages`: section and theme ids."""
    known = {declaration.unit for declaration in declarations}
    edges = {edge for declaration in declarations for edge in declaration.edges}
    nodes = [Node(declaration.unit, UNIT, declaration.state) for declaration in declarations]
    nodes += [Node(missing, GAP, pages.get(missing, MISSING)) for missing in {edge.needs for edge in edges} - known]
    notes = {note for declaration in declarations for note in declaration.notes}
    return Graph(tuple(sorted(nodes)), tuple(sorted(edges)), tuple(sorted(notes)))
