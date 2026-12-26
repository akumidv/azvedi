"""What a `lib:` key names: a work or a file of the catalogue, and the copy of it on this machine."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema
from azvedi.library import catalogue, places, text
from azvedi.sources import grammar

FORMAT_ORDER = ("pdf", "epub", "fb2")


@dataclasses.dataclass(frozen=True)
class Shelf:
    """The library as this machine sees it."""

    listed: catalogue.Catalogue
    machine: places.Machine
    database: Path


@dataclasses.dataclass(frozen=True)
class Match:
    """The work a key names and the files that may serve it, the preferred first."""

    work: catalogue.Work
    files: tuple[catalogue.File, ...]


def shelf(environ: Mapping[str, str]) -> Shelf | None:
    """Read the machine's file and its catalogue; None when this machine has no library."""
    config = places.config_file(environ)
    if not config.exists():
        return None
    machine = places.load(config)
    database = places.cache_folder(environ) / text.DATABASE
    return Shelf(catalogue.load(machine.catalogue), machine, database)


def lookup(listed: catalogue.Catalogue, key: str) -> Match | None:
    """Return what a key names: a work's key, else an old key of one file, else `key@format`; `lib:` may lead."""
    key = grammar.bare(key)
    works = {work.key: work for work in listed.works}
    if key in works:
        return Match(works[key], _preferred([file for file in listed.files if file.work == key]))
    for file in listed.files:
        if key in file.old_keys and file.work in works:
            return Match(works[file.work], (file,))
    name, _, form = key.rpartition("@")
    if name in works:
        files = [file for file in listed.files if file.work == name and file.format == form]
        if files:
            return Match(works[name], _preferred(files))
    return None


def _preferred(files: list[catalogue.File]) -> tuple[catalogue.File, ...]:
    def rank(file: catalogue.File) -> tuple[bool, int, str, str]:
        number = FORMAT_ORDER.index(file.format) if file.format in FORMAT_ORDER else len(FORMAT_ORDER)
        return file.text == "scan", number, file.format, file.sha256  # a scan has no text to serve: last

    return tuple(sorted(files, key=rank))


def located(file: catalogue.File, machine: places.Machine) -> list[Path]:
    """Return the paths of the copies that are on this machine, their bytes not yet verified."""
    return [Path(found) for at in file.at if (found := places.locate(at, machine)) != at]


def copy_of(file: catalogue.File, machine: places.Machine) -> Path | None:
    """Return a copy of the file on this machine whose bytes are the catalogue's; None when no copy is here.

    Raise when copies are here and none of them fits: such a file is no evidence.
    """
    here = located(file, machine)
    if not here:
        return None
    try:
        return text.pick(here, file.sha256)
    except ValueError as error:
        raise schema.RecordError(str(error)) from error


def first_copy(found: Match, machine: places.Machine) -> tuple[catalogue.File, Path] | None:
    """Return the preferred file that is on this machine, verified, with its path; None when none is here."""
    for file in found.files:
        if path := copy_of(file, machine):
            return file, path
    return None
