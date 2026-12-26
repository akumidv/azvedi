"""Bringing the catalogue up to what the places hold, by the table of the design (library.md)."""

from __future__ import annotations

import collections
import dataclasses
import datetime
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePosixPath

from azvedi.contract import schema, study
from azvedi.library import books, catalogue, naming, places, scan
from azvedi.sources import grammar

SKETCH_CACHE = "library-sketch.json"
_OTHER_FORMATS = frozenset({"doc", "docx", "rtf"})
_METADATA_ORDER = ("epub", "fb2", "pdf")
_PREFIX_LENGTH = 16
_EARLIEST_YEAR = 1900


@dataclasses.dataclass(frozen=True)
class Plan:
    """What an update found and what writing it would leave behind."""

    before: catalogue.Catalogue
    after: catalogue.Catalogue
    lines: tuple[str, ...]
    counts: Mapping[str, int]
    tocs: Mapping[str, tuple[tuple[int, int, str], ...]]


@dataclasses.dataclass(frozen=True)
class _Disk:
    """The places as they are now."""

    found: Mapping[str, scan.Found]
    shas: Mapping[str, str]
    available: frozenset[str]
    unread: tuple[str, ...]

    def keeps(self, at: str) -> bool:
        """Tell whether a listed name must stay because it cannot be checked."""
        if at.split(":", 1)[0] not in self.available:
            return True
        return any(at == name or (name.endswith(("/", ":")) and at.startswith(name)) for name in self.unread)


class _Report:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.counts: collections.Counter[str] = collections.Counter()

    def add(self, kind: str, text: str) -> None:
        self.counts[kind] += 1
        self.lines.append(f"{kind:<10} {text}")


def plan(
    before: catalogue.Catalogue,
    machine: places.Machine,
    cache_folder: Path,
    old_keys: Mapping[str, Sequence[str]],
    tell: Callable[[str], None],
) -> Plan:
    """Scan the places and return the new catalogue; only the caches are written."""
    places.refuse_nested(machine.places)
    report = _Report()
    disk = _look(before, machine.places, cache_folder, report)
    files, reopened, replaced = _listed(before, disk, report)
    new = _unknown(before, disk)
    if new:
        tell(f"reading {len(new)} new file(s)")
    infos = _describe({sha: disk.found[names[0]].path for sha, names in new.items()}, machine.book_info, cache_folder)
    for sha, info in infos.items():
        if info.error:
            report.add("unreadable", f"{new[sha][0]}: no metadata: {info.error}")
    works = [dataclasses.replace(w, state="proposed") if w.key in reopened else w for w in before.works]

    registry = {sha: _old_keys_of(sha, old_keys) for sha in [f.sha256 for f in files] + list(new)}
    files = [
        dataclasses.replace(f, old_keys=tuple(sorted({*f.old_keys, *registry[f.sha256]})))
        if set(registry[f.sha256]) - set(f.old_keys)
        else f
        for f in files
    ]
    taken = {work.key for work in works} | {key for keys in registry.values() for key in keys}
    taken |= {key for file in files for key in file.old_keys}

    owner = {sha: replaced[sha] for sha in new if sha in replaced}
    for group in _groups([sha for sha in new if sha not in replaced], new):
        work = _propose(group, new, infos, taken)
        taken.add(work.key)
        works.append(work)
        owner.update(dict.fromkeys(group, work.key))
        report.add("new", f"{work.key}  {', '.join(at for sha in group for at in new[sha])}")
    for sha, names in new.items():
        info = infos[sha]
        first = disk.found[names[0]]
        files.append(
            catalogue.File(
                work=owner[sha],
                sha256=sha,
                bytes=first.size,
                format=_format(names[0]),
                pages=info.pages,
                text=info.text,
                at=tuple(names),
                old_keys=tuple(sorted(registry[sha])),
            )
        )
    _note_old_keys(before, files, old_keys, report)
    after = catalogue.build(works, files, before.topics, before.folders)
    tocs = {sha: infos[sha].toc for sha in new if infos[sha].toc}
    return Plan(before, after, tuple(report.lines), report.counts, tocs)


def apply(planned: Plan, folder: Path) -> bool:
    """Write the tables of contents and, when it differs, the catalogue; say whether anything was written."""
    for sha, entries in planned.tocs.items():
        catalogue.save_toc(entries, sha, folder)
    if planned.after == planned.before:
        return False
    catalogue.save(planned.after, folder)
    return True


def read_old_registry(path: Path) -> dict[str, list[str]]:
    """Read the JSONL of an earlier registry: the first 16 digits of a sha256 = the keys it had, without `lib:`."""
    found: dict[str, list[str]] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            key, prefix = grammar.bare(str(record["key"])), str(record["sha256_16"]).lower()
        except (ValueError, KeyError, TypeError) as error:
            raise schema.RecordError(f"{path}:{number}: not a row with `key` and `sha256_16`") from error
        if len(prefix) != _PREFIX_LENGTH or not key:
            raise schema.RecordError(f"{path}:{number}: `sha256_16` must have 16 digits and `key` a value")
        found.setdefault(prefix, []).append(key)
    return found


def _look(before: catalogue.Catalogue, folders: Mapping[str, Path], cache_folder: Path, report: _Report) -> _Disk:
    found: dict[str, scan.Found] = {}
    unread: list[str] = []
    available: set[str] = set()
    listed = {at.split(":", 1)[0] for file in before.files for at in file.at}
    for name, folder in sorted(folders.items()):
        if not folder.is_dir():
            report.add("note", f"place {name}: {folder} is not there; its rows are left as they are")
            continue
        walked = scan.walk(folder, name)
        for problem in walked.problems:
            report.add("unreadable", problem)
        if not walked.files and not walked.unread:
            report.add("note", f"place {name}: {folder} holds no book; its rows are left as they are")
            continue
        available.add(name)
        unread += walked.unread
        found.update({file.at: file for file in walked.files})
    for name in sorted(listed - set(folders)):
        report.add("note", f"place {name} is not registered on this machine; its rows are left as they are")
    shas, failed = scan.hashes(tuple(found.values()), cache_folder)
    for at, error in failed:
        unread.append(at)
        report.add("unreadable", f"{at}: {error}")
    return _Disk(found, shas, frozenset(available), tuple(unread))


def _listed(
    before: catalogue.Catalogue, disk: _Disk, report: _Report
) -> tuple[list[catalogue.File], set[str], dict[str, str]]:
    """Return the known rows with their copies, the works to reopen, and the work of each replacing file."""
    where: dict[str, set[str]] = collections.defaultdict(set)
    for at, sha in disk.shas.items():
        where[sha].add(at)
    known = {file.sha256 for file in before.files}
    files: list[catalogue.File] = []
    reopened: set[str] = set()
    replaced: dict[str, str] = {}
    for file in before.files:
        now = where.get(file.sha256, set()) | {at for at in file.at if disk.keeps(at)}
        gone = [at for at in file.at if at not in now]
        added = sorted(now - set(file.at))
        swapped = [at for at in gone if at in disk.shas and disk.shas[at] not in known]
        for at in swapped:
            replaced.setdefault(disk.shas[at], file.work)
            reopened.add(file.work)
            report.add("replaced", f"{at}  ({file.work} is proposed again)")
        gone = [at for at in gone if at not in swapped]
        _describe_moves(file.work, gone, added, bool(now), report)
        files.append(dataclasses.replace(file, at=tuple(sorted(now))) if gone or added or swapped else file)
    return files, reopened, replaced


def _describe_moves(work: str, gone: list[str], added: list[str], is_left: bool, report: _Report) -> None:  # noqa: FBT001
    for old, new in zip(gone, added, strict=False):
        report.add("moved", f"{old} -> {new}  ({work})")
    for at in added[len(gone) :]:
        report.add("copy", f"{at}  ({work})")
    for at in gone[len(added) :]:
        if is_left:
            report.add("gone", f"{at}  ({work}; other copies remain)")
        else:
            report.add("removed", f"{at}  ({work}; no copy left)")


def _unknown(before: catalogue.Catalogue, disk: _Disk) -> dict[str, list[str]]:
    """Return the names of each sha256 that the catalogue does not list, ordered by first name."""
    known = {file.sha256 for file in before.files}
    new: dict[str, list[str]] = {}
    for at, sha in sorted(disk.shas.items()):
        if sha not in known:
            new.setdefault(sha, []).append(at)
    return new


def _describe(paths: Mapping[str, Path], command: Sequence[str], cache_folder: Path) -> dict[str, books.BookInfo]:
    """Run the adapter over one copy of each new file and keep the sketches in the cache."""
    if not paths:
        return {}
    described = books.describe(tuple(paths.values()), study.adapter_command(command))
    infos = {sha: described[path] for sha, path in paths.items()}
    sketches = {sha: list(info.sketch) for sha, info in infos.items() if info.sketch}
    if sketches:
        cache = cache_folder / SKETCH_CACHE
        catalogue.write_atomic(json.dumps(scan.read_cache(cache) | sketches), cache)
    return infos


def _old_keys_of(sha: str, old_keys: Mapping[str, Sequence[str]]) -> Sequence[str]:
    return old_keys.get(sha[:16], ())


def _note_old_keys(
    before: catalogue.Catalogue,
    files: Sequence[catalogue.File],
    old_keys: Mapping[str, Sequence[str]],
    report: _Report,
) -> None:
    had = {key for file in before.files for key in file.old_keys}
    has = {key for file in files for key in file.old_keys}
    for key in sorted(has - had):
        report.add("old-key", key)
    for key in sorted({key for keys in old_keys.values() for key in keys} - has):
        report.add("note", f"old key {key}: no listed file has its sha256")


def _format(at: str) -> str:
    suffix = PurePosixPath(at.split(":", 1)[1]).suffix.lower().removeprefix(".")
    return "djvu" if suffix == "djv" else suffix


def _groups(shas: Sequence[str], names: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """Join files that share a folder and a stem and differ in format: one proposed work."""
    groups: list[tuple[set[tuple[str, str]], set[str], list[str]]] = []
    for sha in shas:
        stems = set()
        for at in names[sha]:
            place, inside = at.split(":", 1)
            path = PurePosixPath(inside)
            stems.add((f"{place}:{path.parent}", path.stem.casefold()))
        kind = _format(names[sha][0])
        for shared, kinds, members in groups:
            if shared & stems and kind not in kinds:
                shared.update(stems)
                kinds.add(kind)
                members.append(sha)
                break
        else:
            groups.append((stems, {kind}, [sha]))
    return [members for _, _, members in groups]


def _propose(
    group: Sequence[str],
    names: Mapping[str, Sequence[str]],
    infos: Mapping[str, books.BookInfo],
    taken: set[str],
) -> catalogue.Work:
    def preference(sha: str) -> int:
        kind = _format(names[sha][0])
        return _METADATA_ORDER.index(kind) if kind in _METADATA_ORDER else len(_METADATA_ORDER)

    ranked = sorted(group, key=preference)
    stem = PurePosixPath(names[ranked[0]][0].split(":", 1)[1]).stem
    titles = [infos[sha].title for sha in ranked]
    good = [value for value in titles if naming.title(value, stem) == " ".join(value.split())]
    title = naming.title(good[0] if good else "", stem)
    authors = next((infos[sha].authors for sha in ranked if infos[sha].authors), ())
    latest = datetime.datetime.now().astimezone().year + 1
    years = [infos[sha].year for sha in ranked] + [naming.year_in_name(stem, latest)]
    year = next((value for value in years if value and _EARLIEST_YEAR <= value <= latest), None)
    isbn = {naming.isbn13(value) for sha in group for value in infos[sha].isbn} - {""}
    other = all(_format(names[sha][0]) in _OTHER_FORMATS for sha in group)
    return catalogue.Work(
        key=naming.key(title, authors, year, taken),
        state="proposed",
        kind="other" if other else "book",
        title=title,
        authors=authors,
        year=year,
        isbn=tuple(sorted(isbn)),
    )
