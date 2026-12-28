"""`azvedi work`: who does a kind of work, and running it with the first executor of the list that can."""

from __future__ import annotations

import dataclasses
import datetime
import fnmatch
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import Any

from azvedi import adapter, work, work_engine
from azvedi.contract import schema, study
from azvedi.sources import library

# One line per command that called an engine and per review that ended without a run record; git-ignored like the
# runs folder.
RECORD = ".azvedi/work.jsonl"
_PAGES: Mapping[str, str] = {"write": "author.md", "edit": "revise.md"}  # the other kinds have a page in briefs/
_NO_EXECUTOR = 2
_PACK_NAME = re.compile(r"sources/(?:INDEX\.md|\d+\.txt)")  # the files `--source` writes into the engine's folder


@dataclasses.dataclass(frozen=True)
class Options:
    """What the command line names besides the kind; `files`, `second` and `out` as they were typed."""

    brief: Path
    files: tuple[str, ...] = ()
    second: tuple[str, ...] = ()
    keys: tuple[str, ...] = ()
    out: Path | None = None
    harness: str = ""


@dataclasses.dataclass(frozen=True)
class Job:
    """One command: the kind, the project it runs in, what was typed and the machine's environment."""

    kind: str
    root: Path
    contract: study.Contract
    options: Options
    environ: Mapping[str, str]


@dataclasses.dataclass
class Trail:
    """What a command gathers for its record line while it goes down the list."""

    replaced: list[dict[str, str]] = dataclasses.field(default_factory=list)
    calls: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    reasons: list[str] = dataclasses.field(default_factory=list)
    engine: study.Engine | None = None  # the last engine that was called
    started: float = dataclasses.field(default_factory=time.monotonic)


def listing(root: Path, contract: study.Contract, environ: Mapping[str, str] | None = None) -> list[str]:
    """One line per kind: its level and its executors, each engine with whether it may be used and until when down."""
    environ = os.environ if environ is None else environ
    now = datetime.datetime.now().astimezone()
    down = {(row.engine, row.model): row for row in work.load(root / work.MEMORY)}
    minutes = work.retry_minutes(contract, environ)
    lines = []
    for kind, level in work.LEVEL_OF.items():
        entries, source = work.route(contract, kind, environ)
        shown = []
        for text in entries:
            if text == work.OWN:
                shown.append(work.OWN)
                continue
            engine = work.engine_of(contract, text, source)
            reason = _ineligible(engine, kind, contract)
            note = f"may not be used: {reason}" if reason else "may be used"
            row = down.get((engine.name, engine.model))
            if row and (when := work.next_try(row, now, minutes)):
                note += f"; down until {when.isoformat(timespec='minutes')}"
            shown.append(f"{text} ({note})")
        lines.append(f"{kind} [{level}]: {', '.join(shown)}")
    return lines


def perform(job: Job) -> int:
    """Do one kind of work: print the own agent, or run the first engine that can and write its answer.

    Returns 0, 1 when a quote is not in its copy, 2 when no executor is left. Everything is checked before any
    engine is called.
    """
    entries, source = work.route(job.contract, job.kind, job.environ)
    engines = [None if text == work.OWN else work.engine_of(job.contract, text, source) for text in entries]
    if job.kind in work.WRITING:
        if not job.options.brief.is_file():
            raise ValueError(f"no brief at {job.options.brief}")
        _print_own(job)
        return 0
    task = _task(job)
    trail = Trail()
    memory = job.root / work.MEMORY
    for engine in engines:
        if engine is None:
            _print_own(job)
            _record(job, trail, "own")
            return 0
        if reason := _ineligible(engine, job.kind, job.contract) or _down(engine, memory, job, trail):
            trail.reasons.append(f"{engine.name}: {reason}")
            _tell(f"{engine.name}: skipped, {reason}")
            continue
        code = _attempt(engine, task, job, trail)
        if code is not None:
            return code
    _record(job, trail, "no executor left")
    lines = [f"no executor left for {job.kind}, which needs the {work.LEVEL_OF[job.kind]} level:"]
    print("azvedi: " + "\n".join([*lines, *(f"  {reason}" for reason in trail.reasons)]), file=sys.stderr)
    return _NO_EXECUTOR


def _tell(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


def _ineligible(engine: study.Engine, kind: str, contract: study.Contract) -> str:
    """Why an engine may not do a kind: material kept in the project, its level, no model; empty: it may."""
    if kind not in contract.work.external:
        return f"{kind} is not in work.external of {study.FILE_NAME}"
    if not engine.level:
        return "without a level"
    if engine.level == "worker" and work.LEVEL_OF[kind] != "worker":
        return f"worker-level, {kind} needs the {work.LEVEL_OF[kind]} level"
    if not engine.model:
        return f"without a model: name it in [engines.{engine.name}] of {study.FILE_NAME} or in the entry"
    return ""


def _down(engine: study.Engine, memory: Path, job: Job, trail: Trail) -> str:
    """Why an engine is not called for now; empty: it is not remembered as down. A skip joins the record."""
    row = next((row for row in work.load(memory) if (row.engine, row.model) == (engine.name, engine.model)), None)
    now = datetime.datetime.now().astimezone()
    when = work.next_try(row, now, work.retry_minutes(job.contract, job.environ)) if row else None
    if not when:
        return ""
    trail.replaced.append({"engine": engine.name, "model": engine.model, "reason": row.reason})
    return f"{row.reason}; next try at {when.isoformat(timespec='minutes')}"


def _attempt(engine: study.Engine, task: work_engine.Task, job: Job, trail: Trail) -> int | None:
    """Run one engine; None when it is out of reach, so the next one is tried."""
    memory = job.root / work.MEMORY
    folder = Path(tempfile.mkdtemp(prefix="azvedi-work-"))
    _tell(f"scratch folder {folder} (kept if the work fails)")
    work_engine.build(task, folder / "copy")
    _tell(work_engine.size_line(folder / "copy", engine))
    session = adapter.Session(engine, folder)
    trail.engine = engine
    try:
        done = work_engine.answer(task, session, job.contract.language, _tell)
        _write(done.text, job.options.out)
    except adapter.OutOfReachError as failure:
        shutil.rmtree(folder, ignore_errors=True)
        trail.calls.extend(session.calls)
        trail.replaced.append({"engine": engine.name, "model": engine.model, "reason": failure.reason})
        trail.reasons.append(f"{engine.name}: out of reach, {failure.reason}")
        now = datetime.datetime.now().astimezone()
        reached = work.Down(engine.name, engine.model, failure.reason, now, failure.retry_at)
        work.remember(memory, reached)
        when = work.next_try(reached, now, work.retry_minutes(job.contract, job.environ))
        at = f"; next try at {when.isoformat(timespec='minutes')}" if when else ""
        _tell(f"{engine.name}: out of reach, {failure.reason}{at}")
        return None
    except (schema.RecordError, ValueError, OSError) as error:
        trail.calls.extend(session.calls)
        _record(job, trail, f"failed: {error}")
        raise schema.RecordError(f"{error}\nthe scratch folder is kept: {folder}") from error
    work.forget(memory, engine.name, engine.model)
    trail.calls.extend(session.calls)
    _record(job, trail, "done" if done.is_quoted else "a quote is not in its copy")
    _tell(adapter.spend_line(trail.calls))
    shutil.rmtree(folder)
    return 0 if done.is_quoted else 1


def _write(text: str, out: Path | None) -> None:
    if out is None:
        print(text, end="", flush=True)
        return
    with out.open("x", encoding="utf-8") as file:
        file.write(text)
    _tell(f"written {out}")


def _record(job: Job, trail: Trail, outcome: str) -> None:
    """Append the line of a command that called an engine; a record that cannot be written never fails the work."""
    engine = trail.engine
    if engine is None:
        return
    line = {
        "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "kind": job.kind,
        "brief": job.options.brief.name,
        "engine": engine.name,
        "model": engine.model,
        "effort": engine.effort,
        "seconds": round(time.monotonic() - trail.started, 1),
        "calls": trail.calls,
        "replaced": trail.replaced,
        "outcome": outcome,
    }
    try:
        append_record(line, job.root)
    except OSError as error:
        _tell(f"the record was not written: {error}")


def append_record(line: Mapping[str, Any], root: Path) -> None:
    """Append one line to the record of the project."""
    path = root / RECORD
    work.ignored_folder(path.parent)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(line, ensure_ascii=False) + "\n")


def _print_own(job: Job) -> None:
    """Say what the session does itself: the agent for the level, the instructions and the material."""
    kind, options = job.kind, job.options
    own = work.own_levels(job.contract, job.environ)
    level = work.LEVEL_OF[kind]
    page = resources.files("azvedi") / "method"
    page = page / _PAGES[kind] if kind in _PAGES else page / "briefs" / f"{kind}.md"
    lines = [f"own: do {kind} with your own agent or model, {level} level"]
    harnesses = [options.harness] if options.harness else list(own)
    named = [(name, getattr(own.get(name, study.Levels()), level)) for name in harnesses]
    lines += [f"agent or model ({name}): {value}" for name, value in named if value] or ["no agent is registered"]
    lines += [f"instructions: {page}", f"brief: {options.brief.resolve()}"]
    if options.files:
        lines.append(f"files: {', '.join(options.files)}")
    if options.keys:
        lines.append(f"sources: {', '.join(options.keys)}")
    if options.second:
        lines.append(f"second files: {', '.join(options.second)}")
    if kind == "gap-check":
        lines.append("the plan is given only after the own list is written")
    print("\n".join(lines))


def _check_options(kind: str, options: Options) -> None:
    """Refuse options that do not belong to the kind or name what cannot be used."""
    if options.second and kind != "gap-check":
        raise ValueError("--second is for gap-check only")
    if options.keys and kind != "source-search":
        raise ValueError("--source is for source-search only")
    if kind == "gap-check" and not options.second:
        raise ValueError("gap-check needs --second: the plan given after the own list")
    if kind == "source-search" and not options.keys:
        raise ValueError("source-search needs at least one --source")
    if options.out is not None and (options.out.exists() or options.out.is_symlink()):
        raise ValueError(f"{options.out} already exists; name another --out")
    if options.out is not None and not options.out.parent.is_dir():
        raise ValueError(f"the folder of --out {options.out} does not exist")
    if not options.brief.is_file():
        raise ValueError(f"no brief at {options.brief}")


def _task(job: Job) -> work_engine.Task:
    """Read and check everything the kind is given; refuse before any call."""
    kind, root, contract, options = job.kind, job.root, job.contract, job.options
    _check_options(kind, options)
    brief = options.brief.resolve()
    if brief.is_relative_to(root):
        _refuse_never(brief.relative_to(root).as_posix(), contract)
    files = _files(options.files, root, contract)
    second = _files(options.second, root, contract)
    if both := sorted({name for name, _ in files} & {name for name, _ in second}):
        raise ValueError(f"{', '.join(both)} is in --file and --second: the first step would see it")
    if options.keys and (taken := [name for name, _ in files if _PACK_NAME.fullmatch(name)]):
        raise ValueError(f"{', '.join(taken)}: the name is taken by the sources given with --source")
    return work_engine.Task(
        kind,
        options.brief.read_text(encoding="utf-8"),
        files,
        second,
        _texts(job),
    )


def _files(given: Sequence[str], root: Path, contract: study.Contract) -> tuple[tuple[str, Path], ...]:
    """The project path and the file of each given path, relative ones from the root; links are resolved."""
    found = {}
    for text in given:
        typed = Path(os.path.normpath(root / text))
        path = (root / text).resolve()
        if not path.is_file():
            raise ValueError(f"no file {text}")
        if not path.is_relative_to(root):
            raise ValueError(f"{text} is outside the project {root}")
        name = path.relative_to(root).as_posix()
        _refuse_never(name, contract)
        if typed.is_relative_to(root):
            _refuse_never(typed.relative_to(root).as_posix(), contract)
        found[name] = path
    return tuple(found.items())


def _refuse_never(name: str, contract: study.Contract) -> None:
    """Refuse a project path that `work.never` covers, by its own name or by the name of a folder above it."""
    parts = name.split("/")
    for end in range(1, len(parts) + 1):
        head = "/".join(parts[:end])
        if pattern := next((one for one in contract.work.never if fnmatch.fnmatchcase(head, one)), None):
            raise ValueError(f"{name} is never given to an engine: work.never holds {pattern!r}")


def _texts(job: Job) -> dict[str, str]:
    """The text of the local copy of each key."""
    root, contract = job.root, job.contract
    keys = list(dict.fromkeys(job.options.keys))
    copies = library.found(keys, root, contract, job.environ)
    if missing := [key for key in keys if key not in copies]:
        raise ValueError(f"no local copy in {contract.sources.manifest} for: {', '.join(missing)}")
    for copy in copies.values():
        path = copy.path.resolve()
        if path.is_relative_to(root):
            _refuse_never(path.relative_to(root).as_posix(), contract)
    return {key: library.text_of(copy, contract.sources.pdf_text) for key, copy in copies.items()}
