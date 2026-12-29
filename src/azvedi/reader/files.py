"""The path guard: which files of the project the reader may give out, and what kind each is (R56.4)."""

from __future__ import annotations

import dataclasses
from collections.abc import Collection
from pathlib import Path

_SUFFIXES = {
    "markdown": (".md", ".markdown"),
    "picture": (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"),
    "chart": (".html", ".htm"),
    "pdf": (".pdf",),
    "code": (".py", ".sql", ".rs", ".sh", ".r", ".jl", ".js", ".ts", ".c", ".h", ".cpp", ".java", ".go"),
    "data": (".json", ".toml", ".txt", ".csv", ".yaml", ".yml"),
}
_KINDS = {suffix: kind for kind, suffixes in _SUFFIXES.items() for suffix in suffixes}


class RefusedError(Exception):
    """A path the reader does not give out. It carries no reason: every refusal reads the same."""


@dataclasses.dataclass(frozen=True)
class Served:
    """A file the reader may give out: its resolved path and its kind."""

    path: Path
    kind: str


def kind_of(name: str) -> str | None:
    """Return the kind of a file by its name; None for a kind the reader does not show."""
    return _KINDS.get(Path(name).suffix.lower())


def resolve(asked: str, root: Path) -> Path:
    """Return the existing path `asked` names below `root`, which is resolved; refuse every other.

    `asked` is a `/`-separated path from the root. No component of it, and no component of what it resolves to,
    may begin with a dot, which also shuts out `.` and `..`; a link must not leave the root.
    """
    parts = asked.split("/")
    if "\\" in asked or "\x00" in asked or any(not part or part.startswith(".") for part in parts):
        raise RefusedError
    try:
        path = root.joinpath(*parts).resolve(strict=True)
        inside = path.relative_to(root)
    except (OSError, RuntimeError, ValueError) as error:  # missing, a loop of links, or outside the root
        raise RefusedError from error
    if any(part.startswith(".") for part in inside.parts):
        raise RefusedError
    return path


def served(asked: str, root: Path, unit_folders: Collection[Path]) -> Served:
    """Return the file `asked` names when it is one the reader shows; refuse every other.

    The kind is that of the resolved file, so a link cannot pass one kind off as another. Data files are shown
    only below a unit's folder; `unit_folders` are resolved.
    """
    path = resolve(asked, root)
    kind = kind_of(path.name)
    if kind is None or not path.is_file():
        raise RefusedError
    if kind == "data" and not any(path.is_relative_to(folder) for folder in unit_folders):
        raise RefusedError
    return Served(path, kind)
