"""The project as the reader shows it: the tree of units, the files beside an article, the answers (R56.1, R56.3)."""

from __future__ import annotations

import dataclasses
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import markers, study, units
from azvedi.reader import files
from azvedi.status import digest


@dataclasses.dataclass(frozen=True)
class Project:
    """One discovery of the project; `root` is resolved."""

    root: Path
    contract: study.Contract
    found: tuple[units.Unit, ...]
    folders: frozenset[Path]
    """The resolved unit folders. The root is left out: a unit there would open every data file of the project."""


@dataclasses.dataclass(frozen=True)
class Link:
    """An entry of the tree as a place to go; `article` is empty when there is nothing to open."""

    id: str
    article: str
    title: str


@dataclasses.dataclass(frozen=True)
class Node:
    """An entry of the tree with those below it: a unit, or a folder that groups units (kind `folder`)."""

    id: str
    kind: str
    article: str
    title: str
    children: list[Node]


@dataclasses.dataclass(frozen=True)
class Entry:
    """A file of a unit: its name from the unit folder, its path from the root and its kind."""

    name: str
    path: str
    kind: str


def scan(root: Path, contract: study.Contract) -> Project:
    """Discover the project anew; a unit whose article the guard refuses is left out."""
    root = root.resolve()
    found = tuple(unit for unit in units.discover(root, contract) if _may_read(unit, root))
    folders = {unit.article.parent.resolve() for unit in found} - {root}
    return Project(root, contract, found, frozenset(folders))


def nodes(project: Project) -> list[Node]:
    """Return the units by parent: a unit hangs below the nearest unit above its folder, in discovery order.

    Units with no unit above them that lie below one top folder hang below an entry for it (R56.12), which
    stands in the place of its first unit.
    """
    roots: list[Node] = []
    above: dict[str, Node] = {}
    grouped: dict[str, Node] = {}
    # Discovery orders by id, and an id begins with its parent's, so a parent is always met first.
    for unit in project.found:
        node = Node(unit.id, unit.kind, _path(unit.article, project), title(unit), [])
        parts = unit.id.split("/")
        parents = ("/".join(parts[:end]) for end in range(len(parts) - 1, 0, -1))
        parent = next((above[name] for name in parents if name in above), None)
        if parent is None and len(parts) > 1:
            parent = grouped.get(parts[0])
            if parent is None:
                entry = _folder(unit, project)
                parent = grouped[parts[0]] = Node(entry.id, "folder", entry.article, entry.title, [])
                roots.append(parent)
        (parent.children if parent else roots).append(node)
        above.setdefault(unit.id, node)
    return roots


def title(unit: units.Unit) -> str:
    """Return the article's heading; the folder's name when it has none."""
    text = unit.article.read_text(encoding="utf-8", errors="replace")
    return markers.title(text) or unit.article.parent.name


def link(unit: units.Unit, project: Project) -> Link:
    """Return the unit as a place to go."""
    return Link(unit.id, _path(unit.article, project), title(unit))


def trail(unit: units.Unit, project: Project) -> list[Link]:
    """Return what stands above a unit in the tree, the outermost first."""
    above = ancestors(unit, project)
    links = [link(other, project) for other in above]
    outermost = above[0] if above else unit
    return [_folder(outermost, project), *links] if "/" in outermost.id else links


def folder_page(path: str, project: Project) -> tuple[Link, list[units.Unit]] | None:
    """Return the folder entry that opens this page and the units directly below it; None for any other path."""
    below = [
        unit
        for unit in project.found
        if "/" in unit.id and not ancestors(unit, project) and _folder(unit, project).article == path
    ]
    return (_folder(below[0], project), below) if below else None


def owner(path: str, project: Project) -> units.Unit | None:
    """Return the unit a file belongs to: the one whose article it is, else the deepest one above it."""
    target = project.root / path
    above = None
    for unit in project.found:
        if unit.article == target:
            return unit
        deeper = above is None or len(unit.article.parent.parts) > len(above.article.parent.parts)
        if deeper and target.is_relative_to(unit.article.parent):
            above = unit
    return above


def ancestors(unit: units.Unit, project: Project) -> list[units.Unit]:
    """Return the units above this one, the outermost first."""
    parts = unit.id.split("/")
    names = {"/".join(parts[:end]) for end in range(1, len(parts))}
    return list(_first_by_id([other for other in project.found if other.id in names]))


def children(unit: units.Unit, project: Project) -> list[units.Unit]:
    """Return the units that hang directly below this one."""
    ids = {other.id for other in project.found}
    found = []
    for other in project.found:
        if not other.id.startswith(unit.id + "/"):
            continue
        rest = other.id[len(unit.id) + 1 :].split("/")
        if not any(f"{unit.id}/{'/'.join(rest[:end])}" in ids for end in range(1, len(rest))):
            found.append(other)
    return found


def companions(unit: units.Unit, project: Project) -> tuple[list[Entry], list[Entry]]:
    """Return the unit's files beside its article, and apart from them those the contract names as answers."""
    others: list[Entry] = []
    answers: list[Entry] = []
    patterns = project.contract.answers(unit.kind)
    for name, file in digest.covered(unit, project.found, digest.basis(unit.kind, project.contract)):
        if file == unit.article:
            continue
        path = _path(file, project)
        try:
            kind = files.served(path, project.root, project.folders).kind
        except files.RefusedError:
            continue
        place = answers if units.matches(unicodedata.normalize("NFC", name), patterns) else others
        place.append(Entry(name, path, kind))
    return others, answers


def _folder(unit: units.Unit, project: Project) -> Link:
    """Return the entry of the top folder a unit lies in: its README.md when the guard gives it out."""
    name = unit.article.relative_to(project.root).parts[0]
    page = f"{name}/README.md"
    try:
        text = files.served(page, project.root, ()).path.read_text(encoding="utf-8", errors="replace")
    except (files.RefusedError, OSError):
        return Link(unit.id.split("/")[0], "", name)
    return Link(unit.id.split("/")[0], page, markers.title(text) or name)


def _first_by_id(found: Sequence[units.Unit]) -> Sequence[units.Unit]:
    """Keep one unit of each id: two kinds may share a folder."""
    return tuple({unit.id: unit for unit in reversed(found)}.values())[::-1]


def _may_read(unit: units.Unit, root: Path) -> bool:
    try:
        files.served(unit.article.relative_to(root).as_posix(), root, ())
    except files.RefusedError:
        return False
    return True


def _path(file: Path, project: Project) -> str:
    return file.relative_to(project.root).as_posix()
