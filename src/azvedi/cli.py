"""The `azvedi` command line."""

from __future__ import annotations

import argparse
import collections
import datetime
import os
import shutil
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import azvedi
from azvedi.attach import paths
from azvedi.checks import run
from azvedi.contract import schema, study, units
from azvedi.review import records, stamp

if TYPE_CHECKING:
    from azvedi.attach import attachment


def main(argv: Sequence[str] | None = None) -> int:
    """Run a command; exit 0 when clean, 1 on findings, 2 when it could not run."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:2] == ["hook", "delegation"]:
        # Dispatched before the heavy imports and before any parsing: the hook runs on every tool call.
        from azvedi.attach import hooks

        return hooks.delegation_hook()
    try:
        return _command(argv)
    except stamp.RefusedError as refusal:
        for reason in refusal.reasons:
            print(f"refused {reason}", file=sys.stderr)
        return 1
    except (schema.RecordError, ValueError) as error:
        print(f"azvedi: {error}", file=sys.stderr)
        return 2


def _command(argv: list[str]) -> int:
    args = _parser().parse_args(argv)
    if args.command in ("library", "sources"):
        return _attached(args)
    if args.command == "path":
        print(paths.method_folder() if args.what == "method" else paths.source_folder())
        return 0
    root = args.root.resolve()
    if args.command == "update":
        from azvedi.attach import update

        return update.update(root, args.ref, args.repo or update.DEFAULT_URL)
    if args.command == "init":
        return _init(root, args)
    contract = study.load(root / study.FILE_NAME)
    return args.run(root, contract, args)


def _attached(args: argparse.Namespace) -> int:
    """Run a `library` or `sources` command; they read the machine's environment."""
    if args.command == "library":
        from azvedi.library import commands as library

        return library.run(args)
    from azvedi.sources import commands as sources

    return sources.run(args)


def _parser() -> argparse.ArgumentParser:
    from azvedi.library import commands as library
    from azvedi.sources import commands as sources

    parser = argparse.ArgumentParser(prog="azvedi", description="Tools for study material described by study.toml.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {azvedi.__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, function, text in (
        ("status", _status, "show the status of each unit: what its stamp says about its text now"),
        ("check", _check, "check status lines, rubric parts, planned claims and links"),
    ):
        command = commands.add_parser(name, help=text, description=text)
        command.add_argument("paths", nargs="*", help="unit ids or folders above them; default: everything")
        command.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
        command.set_defaults(run=function)
        if name == "status":
            command.add_argument("--json", action="store_true", help="print one JSON document (R39) instead of lines")
        if name == "check":
            command.add_argument(
                "--run",
                dest="do_run",  # `run` is the command function's own default name
                action="store_true",
                help="run each declared execution and compare the numbers it prints",
            )
    _add_work(commands)
    _add_metrics(commands)
    reviewing = commands.add_parser("review", help="have a unit reviewed by an engine of another family")
    reviewing.add_argument("unit", help="unit id")
    reviewing.add_argument("--engine", default="", help="engine of study.toml; default: the first of another family")
    reviewing.add_argument(
        "--mode",
        choices=("full", "change"),
        default="full",
        help="full: the whole unit; change: only what changed since the base run or the stamp",
    )
    reviewing.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    reviewing.set_defaults(run=_review)
    stamping = commands.add_parser("stamp", help="mark a unit verified on the strength of a review run")
    stamping.add_argument("run_id", metavar="run", help="name of the run's folder")
    stamping.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    stamping.set_defaults(run=_stamp)
    restamping = commands.add_parser("restamp", help="move a stamp without a new review")
    restamping.add_argument("unit", help="unit id")
    restamping.add_argument("--basis", action="store_true", required=True, help="to the contract's new digest settings")
    restamping.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    restamping.set_defaults(run=_restamp)
    new = commands.add_parser("new", help="create a unit from the template")
    new.add_argument("unit", help="path of the unit folder from the project root")
    new.add_argument("--title", help="heading of the article; needed unless --plan")
    new.add_argument("--plan", action="store_true", help="add only the data file with an empty plan beside an article")
    new.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    new.set_defaults(run=_new)
    _add_attach(commands)
    _add_similar(commands)
    _add_plans(commands)
    _add_reader(commands)
    library.add_parser(commands)
    sources.add_parser(commands)
    return parser


def _add_attach(commands: argparse._SubParsersAction) -> None:
    text = "create study.toml if it is absent, add the block to AGENTS.md, then do what `sync` does"
    starting = commands.add_parser("init", help=text, description=text)
    starting.add_argument("--language", default="en", help="language of the material in a new study.toml (default: en)")
    starting.add_argument("--goal", default="learn", help="learn, exam, interview or field-entry (default: learn)")
    starting.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    text = "print the folder that holds the package's skills/, or with `method` its method texts"
    locating = commands.add_parser("path", help=text, description=text)
    locating.add_argument("what", nargs="?", choices=("method",))
    text = "write the skill stubs, the block of AGENTS.md and the record .azvedi.toml"
    syncing = commands.add_parser("sync", help=text, description=text)
    syncing.add_argument("--check", action="store_true", help="write nothing; exit 1 when a file differs")
    syncing.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    syncing.set_defaults(run=_sync)
    text = "write nothing; report what of the attachment differs or is not there, exit 1 when something does"
    verifying = commands.add_parser("verify", help=text, description=text)
    verifying.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    verifying.set_defaults(run=_verify)
    text = "move the pin to another release, then run `init`, `sync --check` and `verify`; never commits"
    updating = commands.add_parser("update", help=text, description=text)
    updating.add_argument("--ref", help="tag, branch or commit to move to; default: the newest release tag")
    updating.add_argument("--repo", help="repository of azvedi (default: its public one)")
    updating.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")


def _add_similar(commands: argparse._SubParsersAction) -> None:
    text = "propose units that are like a unit or a draft; a person decides, nothing changes"
    likening = commands.add_parser("similar", help=text, description=text)
    likening.add_argument("subject", metavar="unit", help="unit id, or the path of a draft")
    likening.add_argument("--point", choices=("duplicate", "placement", "prerequisite"), default="duplicate")
    likening.add_argument("--limit", type=int, default=10, help="most proposals to print (default: 10)")
    likening.add_argument("--json", action="store_true", help="print one JSON document instead of lines")
    likening.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    likening.set_defaults(run=_similar)


def _similar(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi.similarity import command

    return command.run(root, contract, args)


def _add_plans(commands: argparse._SubParsersAction) -> None:
    from azvedi.plan import command as plans

    plans.add_parser(commands)


def _add_reader(commands: argparse._SubParsersAction) -> None:
    from azvedi.reader import command as reader

    reader.add_parser(commands)


def _add_metrics(commands: argparse._SubParsersAction) -> None:
    from azvedi.metrics import commands as metrics

    metrics.add_parser(commands)


def _add_work(commands: argparse._SubParsersAction) -> None:
    from azvedi import work

    text = "say who does each kind of work, or do one kind with the first executor of [work] that can"
    working = commands.add_parser("work", help=text, description=text)
    working.add_argument("kind", nargs="?", choices=tuple(work.LEVEL_OF))
    working.add_argument("brief", nargs="?", type=Path, help="text file that says what to do")
    for flag, metavar, help_text in (
        ("--file", "PATH", "project files the executor may read"),
        ("--second", "PATH", "gap-check: files given only in the second step"),
        ("--source", "KEY", "source-search: keys whose local copies are given"),
    ):
        working.add_argument(flag, action="extend", nargs="+", default=[], metavar=metavar, help=help_text)
    working.add_argument("--out", type=Path, help="new file for the answer (default: print it)")
    working.add_argument("--harness", default="", help="whose [own] table to name when the work stays own")
    working.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    working.set_defaults(run=_work)


def _work(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi import work_command

    if args.kind is None:
        for line in work_command.listing(root, contract):
            print(line)
        return 0
    if args.brief is None:
        raise ValueError(f"work {args.kind} needs a BRIEF: a text file that says what to do")
    options = work_command.Options(
        args.brief, tuple(args.file), tuple(args.second), tuple(args.source), args.out, args.harness
    )
    return work_command.perform(work_command.Job(args.kind, root, contract, options, os.environ))


def _status(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi.status import derived, export

    found = units.discover(root, contract)
    chosen = run.select(found, args.paths)
    states = derived.states(chosen, found, root, contract)
    if args.json:
        print(export.document(root, contract, chosen, found, states))
        return 0
    counts: collections.Counter[str] = collections.Counter()
    for unit, state in zip(chosen, states, strict=True):
        counts[state.status] += 1
        print(f"{state.status:<10} {unit.kind:<8} {unit.id}" + (f"  ({state.note})" if state.note else ""))
    print("summary: " + ", ".join(f"{status} {count}" for status, count in sorted(counts.items())))
    return 0


def _review(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi.review import chain, driver

    material = driver.prepare(args.unit, root, contract)
    plan = None
    if args.mode == "change":
        plan = chain.start(material)
    elif chain.has_base(root, contract, material.unit):
        print("a base exists: --mode change would review only the changes", flush=True)
    author_family = material.plan.author_family if material.plan else ""
    order = driver.order(contract, author_family, args.engine)
    if args.engine and order.engines[0].level == "worker":
        print(f"engine {order.engines[0].name} is worker-level: its report is kept and gives no stamp", flush=True)
    if args.mode == "change":  # a full review is round 0 (R49.1)
        counted = driver.earlier_rounds(material.unit, root, contract)
        if counted.number:
            print(driver.round_note(counted, contract.max_rounds), flush=True)
    folder, engine, work = driver.review_chain(
        material,
        order,
        lambda text: print(text, flush=True),
        plan,
        started=datetime.datetime.now(datetime.UTC),
        named=bool(args.engine),
    )
    shutil.rmtree(work)
    print(f"review {(folder / 'report.md').relative_to(root)}")
    hint = f"next: decide on the findings in {records.RESULT}"
    if engine.level != "worker":
        hint += f", then `azvedi stamp {folder.name}`"
    print(hint)
    return 0


def _stamp(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    today = datetime.datetime.now().astimezone().date().isoformat()
    print(f"verified {stamp.stamp(args.run_id, root, contract, today).id}")
    return 0


def _restamp(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    print(f"restamped {stamp.restamp_basis(args.unit, root, contract).id}")
    return 0


def _check(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    if args.do_run and not args.paths:
        raise ValueError("--run needs at least one unit path")
    report = run.run(root, contract, args.paths, say=_announce if args.do_run else None)
    for finding in report.findings:
        print(finding)
    print(f"checked {report.checked}, errors {report.errors}, units without a plan {report.without_plan}")
    looked = report.looked
    hint = "" if args.do_run or not looked.declared else " (--run starts them)"
    print(
        f"looked at: claims {looked.claims}, links {looked.links}, lib: keys {looked.keys}, "
        f"executions run {looked.run} of {looked.declared}{hint}"
    )
    return 1 if report.errors else 0


def _announce(text: str) -> None:
    """Say that one execution starts, before it does."""
    print(text, flush=True)


def _sync(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi.attach import agents, attachment, skills

    try:
        found = attachment.plan(root, contract)  # a foreign or broken settings file stops everything before it
        if not args.check:
            skills.refuse_foreign(found.stubs)  # everything that can refuse, before the first write
            agents.refuse(found.block, attaching=False)
            _attach(found, root, attaching=False)
            return 0
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error
    lines, checked, differing = attachment.drift(found)
    for line in lines:
        print(line)
    print(f"summary: checked {checked}, differing {differing}")
    return 1 if lines else 0


def _verify(root: Path, contract: study.Contract, _: argparse.Namespace) -> int:
    from azvedi.attach import attachment

    try:
        lines = attachment.problems(root, contract)
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error
    for line in lines or ["summary: attached, no problems"]:
        print(line)
    return 1 if lines else 0


def _attach(found: attachment.Attachment, root: Path, *, attaching: bool) -> None:
    """Write what differs, the record last; `attaching`: `init`, which also appends the block."""
    from azvedi.attach import agents, hooks, record, skills

    hooks.write(found.settings, root)
    changed = skills.write(found.stubs, root)
    for target in changed:
        print(f"{'removed' if target.state == skills.STALE else 'written'} {target.name}")
    removed = sum(target.state == skills.STALE for target in changed)
    written, unchanged = len(changed) - removed, len(found.stubs) - len(changed)
    if found.block.state == agents.CHANGED or (attaching and found.block.state == agents.MISSING):
        agents.write(found.block, root)
        print(f"written {agents.NAME}")
        written += 1
    elif found.block.state == agents.CLEAN:
        unchanged += 1
    else:
        print(f"note  {agents.NAME} has no azvedi block: run azvedi init")
    if found.entry:
        agents.write_entry(root)
        print(f"written {agents.ENTRY}")
        written += 1
    if found.record.state == record.CLEAN:
        unchanged += 1
    else:
        record.write(found.record, root)
        print(f"written {record.FILE_NAME}")
        written += 1
    print(f"summary: written {written}, removed {removed}, unchanged {unchanged}")


def _init(root: Path, args: argparse.Namespace) -> int:
    from azvedi.attach import agents, attachment, project, skills

    if not root.is_dir():
        raise ValueError(f"{root} is not a folder")
    path = root / study.FILE_NAME
    text = "" if path.exists() else project.new_contract(args.goal, args.language)
    contract = study.parse(tomllib.loads(text)) if text else study.load(path)
    try:
        found = attachment.plan(root, contract, attaching=True)
        skills.refuse_foreign(found.stubs)  # before the contract is written, too
        agents.refuse(found.block, attaching=True)
        if text:
            with path.open("x", encoding="utf-8") as file:
                file.write(text)
        print(f"{'created' if text else 'kept'} {study.FILE_NAME}")
        _attach(found, root, attaching=True)
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error
    if not contract.markers:
        print(f"first: declare [markers] in {study.FILE_NAME}: azvedi ships none for language `{contract.language}`")
    print(f'next: `azvedi new <unit path> --title "..."` starts a unit where [[units]] of {study.FILE_NAME} looks')
    names = dict.fromkeys(Path(target.name).parent.name for target in found.stubs if target.state != skills.STALE)
    print(f"skills for your agent: {', '.join(names) or 'none, [attach].providers is empty'}")
    return 0


def _new(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    from azvedi import scaffold

    if args.plan:
        if args.title is not None:
            raise ValueError("--title is refused with --plan: the article already stands and keeps its heading")
        created = scaffold.plan_beside(root, contract, args.unit)
        print(f"created {created.relative_to(root).as_posix()}")
        author = paths.method_folder() / "author.md"
        print(f"the plan is filled by an agent that has not read the article, see {author}")
        return 0
    if args.title is None:
        raise ValueError("--title is required: it is the heading of the new article (or use --plan beside an old one)")
    for created in scaffold.create(root, contract, args.unit, args.title):
        print(f"created {created.relative_to(root).as_posix()}")
    if units.unit_id(args.unit) not in {unit.id for unit in units.discover(root, contract) if unit.kind == "unit"}:
        print(f"note  {args.unit} matches no `unit` pattern in {study.FILE_NAME}, so no command will see it")
        return 1
    return 0
