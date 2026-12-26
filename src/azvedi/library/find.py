"""Finding works by words: in their descriptions, their tables of contents and the text of their pages."""

from __future__ import annotations

import dataclasses
import unicodedata
from collections.abc import Sequence
from pathlib import Path

from azvedi.library import catalogue, text

PAGES_SHOWN = 3


@dataclasses.dataclass(frozen=True)
class FileHits:
    """A file of a found work with the headings that hold every word, as `(page, heading)`."""

    file: catalogue.File
    headings: tuple[tuple[int, str], ...]


@dataclasses.dataclass(frozen=True)
class Hit:
    """A found work with all its files."""

    work: catalogue.Work
    files: tuple[FileHits, ...]


@dataclasses.dataclass(frozen=True)
class TextHit:
    """A work with its best pages, each file with its hits."""

    work: catalogue.Work
    files: tuple[tuple[catalogue.File, tuple[text.PageHit, ...]], ...]


def search(listed: catalogue.Catalogue, words: Sequence[str], folder: Path) -> list[Hit]:
    """Return the works that hold every word in their description, or in one heading of a file, the marked ones last."""
    wanted = [_folded(word.rstrip("*")) for word in words]
    found = []
    for work in listed.works:
        labels = [listed.topics.get(topic, "") for topic in work.topics]
        described = _holds(" ".join([work.title, *work.authors, *work.topics, *labels, work.key]), wanted)
        files = tuple(FileHits(file, _headings(file, wanted, folder)) for file in listed.files if file.work == work.key)
        if described or any(hits.headings for hits in files):
            found.append(Hit(work, files))
    found.sort(key=lambda hit: hit.work.general)
    return found


def in_text(
    listed: catalogue.Catalogue,
    words: Sequence[str],
    database: Path,
    files: Sequence[catalogue.File],
    limit: int,
) -> list[TextHit]:
    """Return up to `limit` works with a page of `files` that holds every word; the best page first, the marked last."""
    works = {work.key: work for work in listed.works}
    scope = {file.sha256: file for file in files if file.work in works}
    groups = {sha256: file.work for sha256, file in scope.items()}
    # Every group is fetched, so `limit` cuts after the ordering: a marked work never pushes out an unmarked one.
    found = text.search(database, words, groups, len(groups), PAGES_SHOWN)
    kept = dict(sorted(found.items(), key=lambda item: works[item[0]].general)[:limit])
    return [
        TextHit(
            works[key],
            tuple(
                (scope[sha256], tuple(hit for hit in hits if hit.sha256 == sha256))
                for sha256 in dict.fromkeys(hit.sha256 for hit in hits)
            ),
        )
        for key, hits in kept.items()
    ]


def _headings(file: catalogue.File, words: Sequence[str], folder: Path) -> tuple[tuple[int, str], ...]:
    contents = catalogue.load_toc(file.sha256, folder)
    return tuple((page, heading) for page, _, heading in contents if _holds(heading, words))


def _holds(text: str, words: Sequence[str]) -> bool:
    folded = _folded(text)
    return all(word in folded for word in words)


def _folded(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()
