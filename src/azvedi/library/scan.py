"""Finding the files of a place and hashing them, without ever writing into the place."""

from __future__ import annotations

import concurrent.futures
import dataclasses
import hashlib
import json
import os
import stat
import unicodedata
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.library import catalogue

EXTENSIONS = frozenset(
    {".pdf", ".epub", ".djvu", ".djv", ".fb2", ".fb3", ".mobi", ".azw3", ".doc", ".docx", ".rtf"},
)
SKIPPED_FOLDERS = frozenset({".venv", "node_modules", "__pycache__"})
STAT_CACHE = "library-stat.json"
THREADS = 4


@dataclasses.dataclass(frozen=True)
class Found:
    """A file of a place: its catalogue name (NFC) and the path that opens it."""

    at: str
    path: Path
    size: int
    mtime_ns: int


@dataclasses.dataclass(frozen=True)
class Walk:
    """What a place holds; `unread` lists names, or folder prefixes ending in `/` or `:`, that could not be read."""

    files: tuple[Found, ...]
    unread: tuple[str, ...]
    problems: tuple[str, ...]


def walk(root: Path, place: str) -> Walk:
    """List the library files under a place; hidden entries and symlinks are left out."""
    files: dict[str, Found] = {}
    unread: list[str] = []
    problems: list[str] = []

    def failed(error: OSError) -> None:
        inside = _name(Path(error.filename), root)
        unread.append(f"{place}:{inside}/" if inside else f"{place}:")
        problems.append(f"{place}:{inside}: {error.strerror}")

    for folder, folders, names in os.walk(root, onerror=failed, followlinks=False):
        folders[:] = sorted(n for n in folders if not n.startswith(".") and n not in SKIPPED_FOLDERS)
        for name in sorted(names):
            if name.startswith((".", "~$")) or Path(name).suffix.lower() not in EXTENSIONS:
                continue
            path = Path(folder) / name
            at = f"{place}:{_name(path, root)}"
            try:
                status = path.lstat()
                at.encode("utf-8")
            except OSError as error:
                unread.append(at)
                problems.append(f"{at}: {error.strerror}")
                continue
            except UnicodeEncodeError:
                problems.append(f"{at!r}: the file name is not valid UTF-8; rename it")
                continue
            if not stat.S_ISREG(status.st_mode):
                continue
            if at in files:
                unread.append(at)
                problems.append(f"{at}: two names differ only by their Unicode form; rename one")
                continue
            files[at] = Found(at, path, status.st_size, status.st_mtime_ns)
    listed = tuple(found for at, found in files.items() if at not in unread)
    return Walk(listed, tuple(unread), tuple(problems))


def _name(path: Path, root: Path) -> str:
    inside = path.relative_to(root).as_posix()
    return "" if inside == "." else unicodedata.normalize("NFC", inside)


def sha256_of(path: Path) -> str:
    """Return the sha256 of a file's bytes."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def hashes(files: Sequence[Found], cache_folder: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """Return the sha256 by name and the unreadable names; a file of unchanged size and time is not read again."""
    cache = read_cache(cache_folder / STAT_CACHE)
    known: dict[str, str] = {}
    unknown: list[Found] = []
    for found in files:
        entry = cache.get(str(found.path))
        if isinstance(entry, list) and entry[:2] == [found.size, found.mtime_ns]:
            known[found.at] = entry[2]
        else:
            unknown.append(found)
    failed: list[tuple[str, str]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=THREADS) as pool:
        for found, (sha, error) in zip(unknown, pool.map(_attempt, unknown), strict=True):
            if error:
                failed.append((found.at, error))
                continue
            known[found.at] = sha
            cache[str(found.path)] = [found.size, found.mtime_ns, sha]
    if unknown:
        catalogue.write_atomic(json.dumps(cache), cache_folder / STAT_CACHE)
    return known, failed


def _attempt(found: Found) -> tuple[str, str]:
    try:
        return sha256_of(found.path), ""
    except OSError as error:
        return "", error.strerror or str(error)


def read_cache(path: Path) -> dict[str, object]:
    """Read a JSON cache; a missing or damaged one is empty, because it can be rebuilt."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return dict(record) if isinstance(record, Mapping) else {}
