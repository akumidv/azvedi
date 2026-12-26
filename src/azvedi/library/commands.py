"""The `azvedi library` commands; they need no `study.toml`."""

from __future__ import annotations

import argparse
import dataclasses
import os
import re
import shutil
from collections.abc import Mapping
from pathlib import Path

from azvedi.library import catalogue, duplicates, find, hints, keys, places, scan, text, update

HEADINGS_SHOWN = 10
WORKS_WITH_PAGES = 10
PAGES_PER_READ = 40


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Add `library` and its commands to the command line."""
    text = "keep one catalogue of books and papers over several folders"
    library = commands.add_parser("library", help=text, description=text)
    actions = library.add_subparsers(dest="action", required=True)

    def add(name: str, function: object, text: str) -> argparse.ArgumentParser:
        parser = actions.add_parser(name, help=text, description=text)
        parser.set_defaults(library_run=function)
        return parser

    init = add("init", _init, "create a catalogue, or point this machine to an existing one")
    init.add_argument("folder", type=Path, metavar="CATALOGUE_FOLDER")
    place = add("place", _place, "register a folder that holds books")
    place.add_argument("name", metavar="NAME")
    place.add_argument("folder", type=Path, metavar="FOLDER")
    updating = add("update", _update, "show what changed in the places; write it with --write")
    updating.add_argument("--write", action="store_true", help="write the catalogue; without it, preview only")
    updating.add_argument("--old-registry", type=Path, metavar="PATH", help="JSONL with `key` and `sha256_16`")
    add("check", _check, "check that the catalogue is consistent")
    add("duplicates", _duplicates, "list candidates for duplicates")
    add("hints", _hints, "list files that suit another folder better")
    listing = add("list", _list, "list the works")
    listing.add_argument("--state", choices=("proposed", "accepted"))
    listing.add_argument("--topic", metavar="ID", help="only the works of this topic")
    listing.add_argument("--general", action="store_true", help="only the works marked general")
    finding = add("find", _find, "find works, headings and pages that hold every word")
    finding.add_argument("words", nargs="+", metavar="WORD", help="a word ending in `*` matches by its beginning")
    finding.add_argument(
        "--limit", type=int, default=WORKS_WITH_PAGES, metavar="N", help="works listed with pages of their text"
    )
    indexing = add("index", _index, "extract the text of the listed files for `find` and `read`")
    indexing.add_argument(
        "--again", action="store_true", help="extract the indexed files again; needs --work or --topic"
    )
    for parser in (finding, indexing):
        parser.add_argument("--work", metavar="KEY", help="only this work")
        parser.add_argument("--topic", metavar="ID", help="only the works of this topic")
    reading = add("read", _read, "print pages of a work, with the sha256 of the file they come from")
    reading.add_argument("key", metavar="KEY", help="key, old key or key@format; `lib:` may lead")
    reading.add_argument("--pages", required=True, metavar="A-B", help=f"one page or a range, at most {PAGES_PER_READ}")


def run(args: argparse.Namespace) -> int:
    """Run the chosen command with the machine's folders taken from the environment."""
    try:
        return args.library_run(args, os.environ)
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error


def _machine(environ: Mapping[str, str]) -> places.Machine:
    return places.load(places.config_file(environ))


def _init(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    folder = args.folder.expanduser().resolve()
    config = places.config_file(environ)
    old = places.load(config) if config.exists() else None
    if (folder / catalogue.FILE_NAME).exists():
        print(f"kept     {folder / catalogue.FILE_NAME}")
    else:
        catalogue.save(catalogue.Catalogue(), folder)
        print(f"created  {folder / catalogue.FILE_NAME}")
    machine = dataclasses.replace(old, catalogue=folder) if old else places.Machine(folder, {})
    places.save(machine, config)
    print(f"summary: {config} points to {folder}")
    return 0


def _place(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    machine = places.registered(_machine(environ), args.name, args.folder.expanduser().resolve())
    places.save(machine, places.config_file(environ))
    print(f"summary: place {args.name} is {machine.places[args.name]}; {len(machine.places)} place(s)")
    return 0


def _update(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    machine = _machine(environ)
    before = catalogue.load(machine.catalogue)
    old_keys = update.read_old_registry(args.old_registry) if args.old_registry else {}
    planned = update.plan(before, machine, places.cache_folder(environ), old_keys, lambda t: print(t, flush=True))
    for line in planned.lines:
        print(line)
    if args.write:
        outcome = "written" if update.apply(planned, machine.catalogue) else "nothing to write"
    else:
        outcome = "preview, nothing written (add --write)"
    counts = ", ".join(f"{kind} {count}" for kind, count in sorted(planned.counts.items())) or "no change"
    print(f"summary: {counts}; {outcome}")
    return 0


def _check(_args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    listed = catalogue.load(_machine(environ).catalogue)
    found = catalogue.problems(listed)
    for problem in found:
        print(f"ERROR {problem}")
    print(f"summary: works {len(listed.works)}, files {len(listed.files)}, errors {len(found)}")
    return 1 if found else 0


def _duplicates(_args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    listed = catalogue.load(_machine(environ).catalogue)
    cache = scan.read_cache(places.cache_folder(environ) / update.SKETCH_CACHE)
    sketches = {sha: value for sha, value in cache.items() if isinstance(value, list)}
    found = duplicates.find(listed, sketches)
    for line in found:
        print(line)
    missing = duplicates.without_sketch(listed, sketches)
    if missing:
        print(f"note          text of {missing} file(s) was not compared: this machine's cache does not hold it")
    print(f"summary: {len(found)} candidate(s)")
    return 0


def _hints(_args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    found = hints.find(catalogue.load(_machine(environ).catalogue))
    for line in found:
        print(line)
    print(f"summary: {len(found)} hint(s)")
    return 0


def _list(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    machine = _machine(environ)
    listed = catalogue.load(machine.catalogue)
    _declared(listed, args.topic)
    chosen = [
        work
        for work in listed.works
        if args.state in (None, work.state)
        and (args.topic is None or args.topic in work.topics)
        and (not args.general or work.general)
    ]
    for work in chosen:
        year = f" ({work.year})" if work.year else ""
        authors = f"  {', '.join(work.authors)}" if work.authors else ""
        mark = "  general" if work.general else ""
        print(f"{work.state:<9} {work.kind:<6} {work.key}  {work.title}{year}{authors}{mark}")
        for file in listed.files:
            if file.work == work.key:
                _print_copies(file, machine)
    print(f"summary: {len(chosen)} work(s)")
    return 0


def _declared(listed: catalogue.Catalogue, topic: str | None) -> None:
    if topic is not None and topic not in listed.topics:
        known = ", ".join(listed.topics) or "none"
        raise ValueError(f"unknown topic {topic!r}; the catalogue declares: {known}")


def _scope(listed: catalogue.Catalogue, key: str | None, topic: str | None) -> tuple[catalogue.File, ...]:
    """Return the files that `--work` and `--topic` leave."""
    _declared(listed, topic)
    files = listed.files
    if key is not None:
        files = _named(listed, key).files
    if topic is not None:
        works = {work.key for work in listed.works if topic in work.topics}
        files = tuple(file for file in files if file.work in works)
    return files


def _named(listed: catalogue.Catalogue, key: str) -> keys.Match:
    found = keys.lookup(listed, key)
    if found is None:
        raise ValueError(f"no work or file has the key {key!r}; see `azvedi library find`")
    return found


def _find(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    if args.limit < 1:
        raise ValueError(f"--limit {args.limit}: give 1 or more")
    machine = _machine(environ)
    listed = catalogue.load(machine.catalogue)
    files = _scope(listed, args.work, args.topic)
    works = {file.work for file in files}
    found = find.search(listed, args.words, machine.catalogue)
    if args.work is not None or args.topic is not None:
        found = [hit for hit in found if hit.work.key in works]
    _print_described(found, machine)
    database = places.cache_folder(environ) / text.DATABASE
    in_text = find.in_text(listed, args.words, database, files, args.limit)
    if in_text:
        print("text:")
    for hit in in_text:
        _print_work(hit.work)
        for file, pages in hit.files:
            _print_copies(file, machine)
            mark = "part" if text.unit_of(file.format) == "part" else "p."
            for page in pages:
                print(f"    {mark} {page.page}  {page.fragment}")
    summary = f"summary: {len(found)} work(s)"
    if in_text:
        summary += f", {len(in_text)} with pages in the text"
    summary += "; p. is the page number in the PDF file, not the printed one"
    indexed = text.indexed(database)
    if missing := sum(file.text == "ok" and file.sha256 not in indexed for file in files):
        summary += f"; {missing} listed file(s) with text not indexed yet (`azvedi library index`)"
    print(summary)
    return 0 if found or in_text else 1


def _print_described(found: list[find.Hit], machine: places.Machine) -> None:
    for hit in found:
        _print_work(hit.work)
        for hits in hit.files:
            _print_copies(hits.file, machine)
            for page, heading in hits.headings[:HEADINGS_SHOWN]:
                print(f"    p. {page}  {heading}")
            if more := len(hits.headings[HEADINGS_SHOWN:]):
                print(f"    ... {more} more")


def _print_work(work: catalogue.Work) -> None:
    by = ", ".join([*work.authors, *([str(work.year)] if work.year else [])])
    state = f"{work.state}, general" if work.general else work.state
    print(f"{work.key}  {work.title}{f'  ({by})' if by else ''}  [{state}]")


def _index(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    if args.again and args.work is None and args.topic is None:
        raise ValueError("--again needs --work or --topic: add --work KEY or --topic ID to say which files")
    machine = _machine(environ)
    files = _scope(catalogue.load(machine.catalogue), args.work, args.topic)
    database = places.cache_folder(environ) / text.DATABASE
    indexed = text.indexed(database)
    djvu = shutil.which("djvutxt") is not None
    jobs: list[text.Job] = []
    queued: set[str] = set()
    there = without = away = failed = done = 0
    for file in files:
        name = f"{file.work}  {file.format}"
        if file.sha256 in indexed and not args.again:
            there += 1
        elif file.text != "ok" and not (file.format == "djvu" and djvu):
            without += 1
        elif paths := keys.located(file, machine):
            if file.sha256 not in queued:
                queued.add(file.sha256)
                jobs.append(text.Job(name, file.sha256, tuple(paths)))
        else:
            away += 1
            print(f"not here  {name}", flush=True)
    for number, outcome in enumerate(text.index(database, jobs, machine.page_text, again=args.again), 1):
        if outcome.error:
            failed += 1
            line = f"failed    {outcome.job.name}: {outcome.error}"
        elif not outcome.pages:
            without += 1
            line = f"no text   {outcome.job.name}"
        else:
            done += 1
            line = f"indexed   {outcome.job.name}, {outcome.pages} page(s)"
        print(f"{number}/{len(jobs)}  {line}", flush=True)
    absent = f", not on this machine {away}" if away else ""
    print(f"summary: indexed {done}, already there {there}, without text {without}, failed {failed}{absent}")
    return 1 if failed else 0


def _read(args: argparse.Namespace, environ: Mapping[str, str]) -> int:
    first, last = _page_range(args.pages)
    machine = _machine(environ)
    found = _named(catalogue.load(machine.catalogue), args.key)
    copy = keys.first_copy(found, machine)
    if copy is None:
        raise ValueError(f"no file of {args.key!r} is on this machine")
    file, path = copy
    database = places.cache_folder(environ) / text.DATABASE
    text.ensure(database, text.Job(f"{found.work.key}  {file.format}", file.sha256, (path,)), machine.page_text)
    unit = text.unit_of(file.format)
    chosen = text.pages(database, file.sha256, first, last)
    if not chosen:
        raise ValueError(f"no {unit} {args.pages}: the file ends at {unit} {text.last_page(database, file.sha256)}")
    print(f"lib:{found.work.key}  {file.format}  sha256 {file.sha256}")
    print(path)
    print(text.marked(chosen, unit), end="")
    end = chosen[-1][0]
    print(f"summary: {len(chosen)} {unit}(s)" + (f"; the file ends at {unit} {end}" if end < last else ""))
    return 0


def _page_range(value: str) -> tuple[int, int]:
    match = re.fullmatch(r"(\d+)(?:-(\d+))?", value)
    first, last = (int(match[1]), int(match[2] or match[1])) if match else (0, 0)
    if not 0 < first <= last:
        raise ValueError(f"--pages {value!r}: give a page or a range such as 130-135, counted from 1")
    if last - first >= PAGES_PER_READ:
        raise ValueError(f"--pages {value}: at most {PAGES_PER_READ} pages in one call")
    return first, last


def _print_copies(file: catalogue.File, machine: places.Machine) -> None:
    for at in file.at:
        print(f"  {places.locate(at, machine)}")
