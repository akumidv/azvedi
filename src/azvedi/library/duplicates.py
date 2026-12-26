"""Candidates for duplicates; nothing is ever deleted."""

from __future__ import annotations

import collections
import itertools
import re
from collections.abc import Collection, Mapping, Sequence

from azvedi.library import catalogue, naming

TITLE_OVERLAP = 0.6
TEXT_OVERLAP = 0.8
SKETCH_SIZE = 200
SKETCH_MINIMUM = 50
_STOPWORDS = frozenset(
    {"a", "an", "and", "the", "of", "for", "in", "on", "to", "with"} | {"и", "в", "на", "по", "с", "для", "о"}  # noqa: RUF001 - Russian words on purpose
)


def find(listed: catalogue.Catalogue, sketches: Mapping[str, Sequence[int]]) -> list[str]:
    """Return one line per candidate: redundant copies, one edition twice, one text twice."""
    return _copies(listed) + _editions(listed) + _texts(listed, sketches)


def _copies(listed: catalogue.Catalogue) -> list[str]:
    lines = []
    for file in listed.files:
        by_place: dict[str, list[str]] = collections.defaultdict(list)
        for at in file.at:
            by_place[at.split(":", 1)[0]].append(at)
        lines += [
            f"same-file     {file.work}: {', '.join(names)} (same sha256, redundant in {place})"
            for place, names in by_place.items()
            if len(names) > 1
        ]
    return lines


def _editions(listed: catalogue.Catalogue) -> list[str]:
    lines = []
    for one, two in itertools.combinations(listed.works, 2):
        common = _isbns(one) & _isbns(two)
        if common and similar_titles(one.title, two.title):
            lines.append(f"same-edition  {one.key} <-> {two.key} (isbn {min(common)}, similar titles)")
    return lines


def _isbns(work: catalogue.Work) -> set[str]:
    return {naming.isbn13(value) for value in work.isbn} - {""}


def similar_titles(one: str, two: str) -> bool:
    """Compare the words of two titles; titles in different scripts are never similar."""
    if _is_cyrillic(one) != _is_cyrillic(two):
        return False
    first, second = _words(one), _words(two)
    if not first or not second:
        return False
    if min(len(first), len(second)) > 1 and (first <= second or second <= first):
        return True  # a title with and without its subtitle
    return len(first & second) / len(first | second) >= TITLE_OVERLAP


def _words(title: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", title.casefold())) - _STOPWORDS


def _is_cyrillic(title: str) -> bool:
    letters = [char for char in title if char.isalpha()]
    return 2 * sum("Ѐ" <= char <= "ӿ" for char in letters) > len(letters)


def _texts(listed: catalogue.Catalogue, sketches: Mapping[str, Sequence[int]]) -> list[str]:
    known = [(f, set(sketches[f.sha256])) for f in listed.files if len(sketches.get(f.sha256, ())) >= SKETCH_MINIMUM]
    lines = []
    for (one, first), (two, second) in itertools.combinations(known, 2):
        if one.work == two.work or first.isdisjoint(second):
            continue
        share = overlap(first, second)
        if share >= TEXT_OVERLAP:
            lines.append(f"same-text     {one.work} <-> {two.work} ({share:.0%} of the middle pages in common)")
    return lines


def overlap(one: Collection[int], two: Collection[int]) -> float:
    """Estimate the share of common shingles from two bottom-k sketches."""
    first, second = set(one), set(two)
    smallest = sorted(first | second)[:SKETCH_SIZE]
    return sum(value in first and value in second for value in smallest) / len(smallest) if smallest else 0.0


def without_sketch(listed: catalogue.Catalogue, sketches: Mapping[str, Sequence[int]]) -> int:
    """Count the files with text whose sketch this machine does not hold, so their text was not compared."""
    return sum(file.text == "ok" and file.sha256 not in sketches for file in listed.files)
