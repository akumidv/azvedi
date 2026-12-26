"""The machine's own file: where the catalogue and the places are, and which command reads books."""

from __future__ import annotations

import dataclasses
import re
import tomllib
import unicodedata
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from azvedi.contract import schema
from azvedi.library import catalogue
from azvedi.review import toml

SCHEMA = "library-machine"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
BOOK_INFO = (
    "uv",
    "run",
    "--no-project",
    "--isolated",
    "--with",
    "pypdf",
    "--with",
    "cryptography",
    "python",
    "-I",
    "{adapters}/book_info.py",
)
PAGE_TEXT = (*BOOK_INFO[:-1], "{adapters}/page_text.py")


@dataclasses.dataclass(frozen=True)
class Machine:
    """What this machine knows; the commands are kept as written, with their placeholders."""

    catalogue: Path
    places: Mapping[str, Path]
    book_info: tuple[str, ...] = BOOK_INFO
    page_text: tuple[str, ...] = PAGE_TEXT


def config_file(environ: Mapping[str, str]) -> Path:
    """Return the path of the machine's file."""
    return _base(environ, "XDG_CONFIG_HOME", ".config") / "azvedi" / catalogue.FILE_NAME


def cache_folder(environ: Mapping[str, str]) -> Path:
    """Return the folder of the library's caches."""
    return _base(environ, "XDG_CACHE_HOME", ".cache") / "azvedi"


def _base(environ: Mapping[str, str], variable: str, fallback: str) -> Path:
    value = Path(environ.get(variable, ""))
    return value if value.is_absolute() else Path.home() / fallback


def load(path: Path) -> Machine:
    """Read and validate the machine's file."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"no {path}; run `azvedi library init <catalogue folder>` first") from error
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    record = schema.validated(raw, SCHEMA, str(path))
    places = {name: Path(folder) for name, folder in record["places"].items()}
    page_text = tuple(record.get("page_text", PAGE_TEXT))
    return Machine(Path(record["catalogue"]), places, tuple(record["book_info"]), page_text)


def save(machine: Machine, path: Path) -> None:
    """Write the machine's file."""
    record = {
        "schema": 1,
        "catalogue": str(machine.catalogue),
        "book_info": list(machine.book_info),
        **({"page_text": list(machine.page_text)} if machine.page_text != PAGE_TEXT else {}),
        "places": {name: str(folder) for name, folder in sorted(machine.places.items())},
    }
    catalogue.write_atomic(toml.dumps(record, "The azvedi library on this machine."), path)


def locate(at: str, machine: Machine) -> str:
    """Return the absolute path of a copy that is on this machine, else its catalogue name `<place>:<path>`."""
    place, _, inside = at.partition(":")
    name = PurePosixPath(inside)
    # A catalogue may come from somebody else: a name must not lead out of its place.
    if place not in machine.places or ".." in name.parts or name.is_absolute():
        return at
    path = machine.places[place]
    for part in name.parts:
        path = _child(path, part)
    return str(path) if path.is_file() else at


def _child(folder: Path, name: str) -> Path:
    """Return the entry of a folder by its NFC name; the disk may spell it in another Unicode form."""
    path = folder / name
    if path.exists() or not folder.is_dir():
        return path
    return next((entry for entry in folder.iterdir() if unicodedata.normalize("NFC", entry.name) == name), path)


def registered(machine: Machine, name: str, folder: Path) -> Machine:
    """Return the machine with the place added or moved."""
    if not NAME.fullmatch(name):
        raise ValueError(f"place name {name!r}: use latin letters, digits, `_`, `.` and `-`")
    if not folder.is_dir():
        raise ValueError(f"place {name}: {folder} is not a folder")
    places = {**machine.places, name: folder.resolve()}
    refuse_nested(places)
    return dataclasses.replace(machine, places=places)


def refuse_nested(places: Mapping[str, Path]) -> None:
    """Raise when one place lies inside another or two names share a folder: a file would be listed twice."""
    resolved = sorted((folder.resolve(), name) for name, folder in places.items())
    for number, (folder, name) in enumerate(resolved):
        for other, other_name in resolved[number + 1 :]:
            if other.is_relative_to(folder):
                raise ValueError(f"nested places: {other_name} ({other}) lies inside {name} ({folder})")
