"""Which other folder of the same place would suit a file better."""

from __future__ import annotations

import collections
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath

from azvedi.library import catalogue


def find(listed: catalogue.Catalogue) -> list[str]:
    """Return one line per copy that has a better folder, and one per topic that has no folder."""
    declared: dict[str, dict[str, frozenset[str]]] = collections.defaultdict(dict)
    for name, topics in listed.folders.items():
        place, folder = name.split(":", 1)
        declared[place][unicodedata.normalize("NFC", folder).strip("/")] = frozenset(topics)
    works = {work.key: work for work in listed.works}
    lines = []
    homeless: collections.Counter[str] = collections.Counter()
    covered = {topic for topics in listed.folders.values() for topic in topics}
    for file in listed.files:
        if file.work not in works or not file.at:
            continue
        wanted = works[file.work].topics
        homeless.update(set(wanted) - covered)
        for at in file.at:
            line = _better(at, wanted, declared)
            if line:
                lines.append(line)
    lines += [f"no-folder  topic {topic}: {count} file(s)" for topic, count in sorted(homeless.items())]
    return lines


def _better(at: str, wanted: Sequence[str], declared: Mapping[str, Mapping[str, frozenset[str]]]) -> str:
    place, inside = at.split(":", 1)
    folders = declared.get(place, {})
    ancestors = ["" if str(p) == "." else str(p) for p in PurePosixPath(inside).parents]
    current = next((folder for folder in ancestors if folder in folders), None)
    ranked = sorted(folders, key=lambda folder: (_rank(folders[folder], wanted), folder))
    held = folders[current] if current is not None else frozenset()
    if not ranked or _rank(folders[ranked[0]], wanted) >= _rank(held, wanted):
        return ""
    common = ", ".join(sorted(folders[ranked[0]].intersection(wanted)))
    return f"move       {at} -> {place}:{ranked[0]} (shares: {common})"


def _rank(held: frozenset[str], wanted: Sequence[str]) -> tuple[int, int]:
    """Order folders, the smallest first: by the earliest topic of the work they hold, then by how many."""
    positions = [number for number, topic in enumerate(wanted) if topic in held]
    return (min(positions, default=len(wanted)), -len(held.intersection(wanted)))
