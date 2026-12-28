"""The graph as byte-stable lines: nodes and edges sorted by id, fields in a fixed order, tab-separated."""

from __future__ import annotations

from azvedi.graph import model


def lines(graph: model.Graph) -> list[str]:
    """Return one line per node and per edge."""
    found = [
        f"{node.kind}\t{node.id}\t{'reason' if node.kind == model.GAP else 'prerequisites'}={node.state}"
        for node in sorted(graph.nodes)
    ]
    found += [
        "\t".join(
            (
                "requires",
                edge.unit,
                edge.needs,
                f"need={edge.need}",
                f"goal={edge.when.goal}",
                f"role={edge.when.role}",
                f"branch={edge.when.branch}",
                f"asserted_by={edge.asserted_by}",
                f"extracted_by={edge.extracted_by}",
            )
        )
        for edge in sorted(graph.edges)
    ]
    return found
