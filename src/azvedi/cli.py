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

from azvedi.attach import paths
from azvedi.checks import run
from azvedi.contract import schema, study, units
from azvedi.review import records, stamp

if TYPE_CHECKING:
    from azvedi.attach import skills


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
    text = "create study.toml if it is absent, then do what `sync` does"
    starting = commands.add_parser("init", help=text, description=text)
    starting.add_argument("--language", default="en", help="language of the material in a new study.toml (default: en)")
    starting.add_argument("--goal", default="learn", help="learn, exam, interview or field-entry (default: learn)")
    starting.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    text = "print the folder that holds the package's skills/, or with `method` its method texts"
    locating = commands.add_parser("path", help=text, description=text)
    locating.add_argument("what", nargs="?", choices=("method",))
    text = "write the skill stubs of the providers of [attach].providers"
    syncing = commands.add_parser("sync", help=text, description=text)
    syncing.add_argument("--check", action="store_true", help="write nothing; exit 1 when a file differs")
    syncing.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    syncing.set_defaults(run=_sync)
    library.add_parser(commands)
    sources.add_parser(commands)
    return parser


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
        material, order, lambda text: print(text, flush=True), plan, named=bool(args.engine)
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
    from azvedi.attach import hooks, skills

    try:
        settings = hooks.plan(root, contract)  # a foreign or broken settings file stops everything before it
        targets = skills.plan(root, contract.providers)
        if not args.check:
            hooks.write(settings, root)
            _write_stubs(targets, root)
            return 0
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error
    drifted = [target for target in targets if target.state != skills.CLEAN]
    lines = hooks.check(settings)
    for line in [*lines, *(f"{target.state:<7} {target.name}" for target in drifted)]:
        print(line)
    print(f"summary: checked {len(targets)}, differing {len(drifted)}")
    return 1 if drifted or lines else 0


def _write_stubs(targets: Sequence[skills.Target], root: Path) -> None:
    from azvedi.attach import skills

    changed = skills.write(targets, root)
    for target in changed:
        print(f"{'removed' if target.state == skills.STALE else 'written'} {target.name}")
    removed = sum(target.state == skills.STALE for target in changed)
    print(f"summary: written {len(changed) - removed}, removed {removed}, unchanged {len(targets) - len(changed)}")


def _init(root: Path, args: argparse.Namespace) -> int:
    from azvedi.attach import hooks, project, skills

    if not root.is_dir():
        raise ValueError(f"{root} is not a folder")
    path = root / study.FILE_NAME
    text = "" if path.exists() else project.new_contract(args.goal, args.language)
    contract = study.parse(tomllib.loads(text)) if text else study.load(path)
    try:
        settings = hooks.plan(root, contract)  # a foreign or broken settings file stops everything before it
        targets = skills.plan(root, contract.providers)
        skills.refuse_foreign(targets)  # before the contract is written, too
        if text:
            with path.open("x", encoding="utf-8") as file:
                file.write(text)
        print(f"{'created' if text else 'kept'} {study.FILE_NAME}")
        hooks.write(settings, root)
        _write_stubs(targets, root)
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error
    if not contract.markers:
        print(f"first: declare [markers] in {study.FILE_NAME}: azvedi ships none for language `{contract.language}`")
    print(f'next: `azvedi new <unit path> --title "..."` starts a unit where [[units]] of {study.FILE_NAME} looks')
    names = dict.fromkeys(Path(target.name).parent.name for target in targets if target.state != skills.STALE)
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
