"""What each unit declares: the `[plan]` of its data file, else the links of its prerequisites part.

`from_plan` and `from_text` compute from values; `read` is the only place that opens files.
"""

from __future__ import annotations

import collections
import dataclasses
import posixpath
import re
import unicodedata
from collections.abc import Mapping, Sequence, Set
from pathlib import Path

from azvedi.checks import links
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.graph import model

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_LEAD = " \t\r\n:*_->+\N{EM DASH}\N{EN DASH}"


@dataclasses.dataclass(frozen=True)
class Index:
    """What a link can lead to: the unit ids, and the section and theme pages by id and by article path."""

    units: Set[str]
    pages: Mapping[str, str]
    page_files: Mapping[str, str]


@dataclasses.dataclass(frozen=True)
class Material:
    """The graph of a project, the title of each of its units and the data files whose plan is not filled in yet.

    `efforts` holds the minutes of the units that declare `effort_minutes`; `practice` the units with a practice part.
    """

    graph: model.Graph
    titles: Mapping[str, str]
    unfinished: tuple[str, ...] = ()
    efforts: Mapping[str, int] = dataclasses.field(default_factory=dict)
    practice: frozenset[str] = frozenset()


def read(root: Path, contract: study.Contract, found: Sequence[units.Unit]) -> Material:
    """Read every unit's declaration and build the graph; a broken file is an error that names it.

    A plan still being filled in is no error: until it names prerequisites, the links of the article count.
    """
    index = indexed(root, found)
    declared = []
    titles = {}
    unfinished = []
    efforts = {}
    practice = set()
    for unit in (unit for unit in found if unit.kind == model.UNIT):
        text = _article(unit, root)
        titles[unit.id] = markers.title(text) or ""
        if any(part.marker == "practice" and not part.is_empty for part in markers.parts(text, contract.markers)):
            practice.add(unit.id)
        plan, empty = _plan(unit, root)
        if plan is not None and plan.effort_minutes is not None:
            efforts[unit.id] = plan.effort_minutes
        if empty:
            unfinished.append(unit.data.relative_to(root).as_posix())
        if plan is None or (empty and not plan.prerequisites and not plan.entries):
            declared.append(from_text(unit.id, text, contract, index))
            continue
        if twice := named_twice(plan, contract.aliases):
            data = unit.data.relative_to(root).as_posix()
            raise schema.RecordError(f"{data}: prerequisite {twice[0]!r} of unit {unit.id!r} is named twice in [plan]")
        declared.append(from_plan(unit.id, plan, contract.aliases))
    graph = model.build(declared, index.pages)
    return Material(graph, titles, tuple(sorted(unfinished)), efforts, frozenset(practice))


def indexed(root: Path, found: Sequence[units.Unit]) -> Index:
    """Index the discovered units and pages."""
    pages = [unit for unit in found if unit.kind != model.UNIT]
    return Index(
        frozenset(unit.id for unit in found if unit.kind == model.UNIT),
        {page.id: page.kind for page in pages},
        {units.unit_id(page.article.relative_to(root).as_posix()): page.id for page in pages},
    )


def from_plan(unit: str, plan: skeleton.Skeleton, aliases: Mapping[str, str]) -> model.Declaration:
    """The declaration of a unit that has a plan; its article is not read."""
    edges = [model.Edge(unit, units.resolve(name, aliases), model.REQUIRED) for name in plan.prerequisites]
    edges += [
        model.Edge(unit, units.resolve(entry.unit, aliases), entry.need, entry.when, entry.asserted_by)
        for entry in plan.entries
    ]
    return model.Declaration(unit, model.DECLARED if edges else model.NOTHING, tuple(dict.fromkeys(edges)))


def named_twice(plan: skeleton.Skeleton, aliases: Mapping[str, str]) -> list[str]:
    """The units named in the list and in an entry, or in two entries with the same `when`."""
    listed = {units.resolve(name, aliases) for name in plan.prerequisites}
    entries = collections.Counter((units.resolve(entry.unit, aliases), entry.when) for entry in plan.entries)
    return sorted({unit for (unit, _), count in entries.items() if count > 1 or unit in listed})


def from_text(unit: str, text: str, contract: study.Contract, index: Index) -> model.Declaration:
    """The declaration of a unit without a plan: the links of its prerequisites parts, or the word for none."""
    parts = markers.parts(text, contract.markers)
    needs, pages = [], []
    nothing = False
    spans = []
    for part in (part for part in parts if part.marker == "prerequisites"):
        if _says_none(part.text, contract.labels.none):
            nothing = True
        else:
            spans.append(range(part.line, part.end + 1))
    for number, target in links.relative_targets(text):
        if not any(number in span for span in spans) or not (named := links.location(target)):
            continue
        path = units.unit_id(posixpath.normpath(posixpath.join(unit, named)))
        if owner := _owner(path, contract.aliases, index):
            if owner != unit:
                needs.append(owner)
        elif page := _page(path, contract.aliases, index):
            pages.append(page)
    state = model.DECLARED if needs else model.NOTHING if nothing else model.UNKNOWN
    return model.Declaration(
        unit,
        state,
        tuple(model.Edge(unit, need, model.TEXT) for need in dict.fromkeys(needs)),
        tuple(model.Note(unit, page) for page in dict.fromkeys(pages)),
    )


def _says_none(text: str, word: str) -> bool:
    """Whether the part begins with the word for none, ending at a word boundary."""
    if not word:
        return False
    begins = unicodedata.normalize("NFC", _COMMENT.sub("", text)).casefold().lstrip(_LEAD)
    return bool(re.match(re.escape(unicodedata.normalize("NFC", word).casefold()) + r"(?!\w)", begins))


def _owner(path: str, aliases: Mapping[str, str], index: Index) -> str:
    """Return the unit whose folder is or holds the path, the deepest one; empty when no unit does."""
    parts = path.split("/")
    for end in range(len(parts), 0, -1):
        candidate = units.resolve("/".join(parts[:end]), aliases)
        if candidate in index.units:
            return candidate
    return ""


def _page(path: str, aliases: Mapping[str, str], index: Index) -> str:
    """Return the section or theme whose folder or article the path is; empty when it is neither."""
    current = units.resolve(path, aliases)
    return current if current in index.pages else index.page_files.get(current, "")


def _article(unit: units.Unit, root: Path) -> str:
    try:
        return unit.article.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise ValueError(f"{unit.article.relative_to(root).as_posix()}: cannot be read: {error}") from error


def _plan(unit: units.Unit, root: Path) -> tuple[skeleton.Skeleton | None, tuple[str, ...]]:
    try:
        return skeleton.load_unfinished(unit.data)
    except (OSError, schema.RecordError) as error:
        raise schema.RecordError(f"{unit.data.relative_to(root).as_posix()}: {error}") from error
