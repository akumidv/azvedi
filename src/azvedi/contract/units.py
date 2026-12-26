"""The single discovery of study units, driven by the contract."""

from __future__ import annotations

import dataclasses
import fnmatch
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path, PurePosixPath

from azvedi.contract import study

BRIEF = "brief.md"


@dataclasses.dataclass(frozen=True)
class Unit:
    """A unit, section or theme; `id` is its NFC path from the project root."""

    id: str
    kind: str
    article: Path

    @property
    def brief(self) -> Path:
        """The path of the unit's skeleton, whether or not it exists."""
        return self.article.parent / BRIEF

    @property
    def data(self) -> Path:
        """The path of the unit's data file beside the article; `stamp` writes its `[review]` table there."""
        return self.article.parent / f"{self.article.stem}.toml"


def discover(root: Path, contract: study.Contract) -> list[Unit]:
    """List every unit the contract declares, ordered by id."""
    found = {}
    for group in contract.units:
        for article in _articles(root, group):
            unit = Unit(unit_id(article.parent.relative_to(root).as_posix()), group.kind, article)
            found.setdefault((unit.id, unit.kind), unit)
    return sorted(found.values(), key=lambda unit: (unit.id, unit.kind))


def _articles(root: Path, group: study.UnitGroup) -> Iterator[Path]:
    for pattern in group.articles:
        for article in root.glob(pattern):
            folders = article.parent.relative_to(root).parts
            if not any(fnmatch.fnmatchcase(name, skipped) for name in folders for skipped in group.skip):
                yield article


def unit_id(path: str) -> str:
    """Normalise a declared unit path; letter case stays significant."""
    return unicodedata.normalize("NFC", path).strip("/")


def unit_of(root: Path, contract: study.Contract, path: Path) -> str | None:
    """Return the kind of the unit that owns a path, by the contract's own patterns; None when no unit owns it.

    Walk up from the path: a folder is a unit folder when one of its declared articles exists, or the path itself
    is a declared article (a new one); at the first unit folder the path belongs to that unit, unless the group's
    digest leaves the path out — the digest's own matcher decides that.
    """
    try:
        relative = unicodedata.normalize("NFC", path.relative_to(root).as_posix())
    except ValueError:
        return None
    if PurePosixPath(relative).name == BRIEF:
        return None
    # A path that is a folder itself (a copy target, say) stands for its own folder; a file stands for its parent.
    own = PurePosixPath(relative)
    folder = own if _is_dir(path) else own.parent
    skipped = any(
        fnmatch.fnmatchcase(name, pattern)
        for name in folder.parts
        for group in contract.units
        for pattern in group.skip
    )
    if skipped:
        return None  # under a skipped folder: discover never lists it, so no unit owns the path
    while folder.parts:
        for group in contract.units:
            for pattern in group.articles:
                declared = PurePosixPath(pattern)
                candidate = unicodedata.normalize("NFC", (folder / declared.name).as_posix())
                if not _holds(declared.parts, PurePosixPath(candidate).parts):
                    continue
                if _is_file(root / candidate) or _new_article(declared, own, folder, path):
                    return _belongs(group, folder, own, path)
        folder = folder.parent
    return None


def _is_dir(path: Path) -> bool:
    """Tell whether a path is a folder; a path the system refuses is no folder."""
    try:
        return path.is_dir()
    except OSError:
        return False


def _is_file(path: Path) -> bool:
    """Tell whether a path is an existing file; a path the system refuses is no file."""
    try:
        return path.is_file()
    except OSError:
        return False


def _new_article(declared: PurePosixPath, own: PurePosixPath, folder: PurePosixPath, path: Path) -> bool:
    """Tell whether the path is a declared article of its own parent folder: a new one, not on disk yet."""
    return not _is_dir(path) and folder == own.parent and _holds(declared.parts, own.parts)


def _belongs(group: study.UnitGroup, folder: PurePosixPath, own: PurePosixPath, path: Path) -> str | None:
    """Return the group's kind for a path of a unit folder, None when the group's digest leaves the path out."""
    from azvedi.status import digest  # noqa: PLC0415 — digest imports units; only its matcher is reused here

    if path.is_dir():
        return group.kind  # a folder stands for its own unit; nothing of it is excluded
    rest = unicodedata.normalize("NFC", own.relative_to(folder).as_posix())
    return None if digest.is_excluded(rest, group.digest_exclude) else group.kind


def _holds(pattern: Sequence[str], parts: Sequence[str]) -> bool:
    """Match a declared article pattern against path parts, `**` standing for any number of folders."""
    if not pattern:
        return not parts
    if pattern[0] == "**":
        return any(_holds(tuple(pattern[1:]), parts[number:]) for number in range(len(parts) + 1))
    if not parts:
        return False
    return fnmatch.fnmatchcase(parts[0], pattern[0]) and _holds(tuple(pattern[1:]), parts[1:])


def matches(path: str, patterns: Sequence[str]) -> bool:
    """Whether a path (posix, from the unit folder) matches any of the contract's declared patterns."""
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def resolve(declared: str, aliases: Mapping[str, str]) -> str:
    """Return the current id of a declared unit, following the contract's moves."""
    current = unit_id(declared)
    moves = {unit_id(old): unit_id(new) for old, new in aliases.items()}
    seen = set()
    while current in moves and current not in seen:
        seen.add(current)
        current = moves[current]
    return current
