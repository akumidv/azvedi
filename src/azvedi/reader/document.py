"""One file of the project as the page shows it (R56.2, R56.3)."""

from __future__ import annotations

import dataclasses
import posixpath

from azvedi.reader import files, links, render, tree

MARKDOWN_LIMIT = 1_500_000
CODE_LIMIT = 500_000


def payload(path: str, project: tree.Project) -> dict[str, object]:
    """Return the JSON object of a document: its text rendered, and the unit around it.

    A picture, a chart and a PDF have no text here: the page asks for the file itself. The files of the unit
    are named, not quoted.
    """
    file = files.served(path, project.root, project.folders)
    found: dict[str, object] = {"path": path, "name": posixpath.basename(path), "kind": file.kind}
    found |= _around(path, project)
    if file.kind == "markdown":
        text, truncated = _read(path, MARKDOWN_LIMIT, project)
        page = render.page(text)
        folder = posixpath.dirname(path)
        found |= {
            "body": links.rewrite(page.body, folder, project),
            "contents": links.rewrite(page.contents, folder, project),
            "truncated": truncated,
        }
    elif file.kind in ("code", "data"):
        text, truncated = _read(path, CODE_LIMIT, project)
        found |= {
            "body": render.code(text, file.path.name),
            "lines": len(text.splitlines()),
            "size": file.path.stat().st_size,
            "truncated": truncated,
        }
    return found


def _around(path: str, project: tree.Project) -> dict[str, object]:
    """Return the unit a file belongs to, its place in the tree and its other files."""
    unit = tree.owner(path, project)
    if unit is None:
        entry, below = tree.folder_page(path, project) or (None, [])
        return {
            "unit": dataclasses.asdict(entry) if entry else None,
            "above": [],
            "below": [dataclasses.asdict(tree.link(other, project)) for other in below],
            "companions": [],
            "answers": [],
        }
    companions, answers = tree.companions(unit, project)
    return {
        "unit": dataclasses.asdict(tree.link(unit, project)),
        "above": [dataclasses.asdict(entry) for entry in tree.trail(unit, project)],
        "below": [dataclasses.asdict(tree.link(other, project)) for other in tree.children(unit, project)],
        "companions": [dataclasses.asdict(entry) for entry in companions],
        "answers": [dataclasses.asdict(entry) for entry in answers],
    }


def _read(path: str, limit: int, project: tree.Project) -> tuple[str, bool]:
    """Return at most `limit` bytes of a served file as text, and whether it was cut."""
    with files.served(path, project.root, project.folders).path.open("rb") as handle:
        data = handle.read(limit + 1)
    return data[:limit].decode("utf-8", errors="replace"), len(data) > limit
