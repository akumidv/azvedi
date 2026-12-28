"""`azvedi graph` and `azvedi plan study|revision|author|by-date`; none of them writes a file."""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.contract import study, units
from azvedi.graph import declarations, dump
from azvedi.plan import author, by_date, learner, render, revision
from azvedi.plan import study as study_plan
from azvedi.status import derived, digest


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Register `graph` and `plan`."""
    text = "print the graph of units and prerequisites, one line per node and edge"
    drawing = commands.add_parser("graph", help=text, description=text)
    drawing.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    drawing.set_defaults(run=graph)
    text = "compute a study, revision, author or by-date plan"
    planning = commands.add_parser("plan", help=text, description=text)
    kinds = planning.add_subparsers(dest="kind", required=True)
    for name, function, text in (
        ("study", study_command, "what to study for a track, in order"),
        ("revision", revision_command, "what is due for revision on a date"),
        ("author", author_command, "what to write or finish next for a track"),
        ("by-date", by_date_command, "what to study and revise in each week until a date"),
    ):
        command = kinds.add_parser(name, help=text, description=text)
        chosen = command if name == "author" else command.add_mutually_exclusive_group()
        chosen.add_argument("--track", default="", help="track of [plan.tracks]; default: plan.default_track")
        if name != "author":
            chosen.add_argument(
                "--outcome", action="append", default=[], help="unit id or folder to reach; may be repeated"
            )
            command.add_argument("--state", type=Path, help="learner state file; default: plan.learner_state")
        if name == "study":
            command.add_argument("--verified-only", action="store_true", help="plan verified units only")
        if name == "by-date":
            command.add_argument("--by", type=datetime.date.fromisoformat, required=True, help="deadline, YYYY-MM-DD")
            command.add_argument("--hours", type=float, help="hours a week; default: plan.hours_per_week")
        if name in ("revision", "by-date"):
            command.add_argument(
                "--date", type=datetime.date.fromisoformat, help="planning date, YYYY-MM-DD; default: today"
            )
        command.add_argument("--json", action="store_true", help="print one JSON document instead of lines")
        command.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
        command.set_defaults(run=function)


def graph(root: Path, contract: study.Contract, _: argparse.Namespace) -> int:
    """Print the dump; the notes go to stderr, so the dump stays one line per node and edge."""
    material = declarations.read(root, contract, units.discover(root, contract))
    _name_unfinished(material)
    for line in dump.lines(material.graph):
        print(line)
    for note in material.graph.notes:
        print(f"note  {note.unit}: a link to the section or theme {note.page} draws no edge", file=sys.stderr)
    return 0


def study_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the study plan; exit 1 when a circle of required edges stops a target."""
    track = study_plan.select_track(contract, args.track, args.outcome)
    path = _state_path(root, contract, args.state)
    entries = learner.load(path, contract.ladder) if path else {}
    material, states, _ = _read(root, contract)
    plan = study_plan.plan(material.graph, track, states, contract.aliases, verified_only=args.verified_only)
    progress = learner.placed(entries, contract.aliases, material.graph.units)
    ready = {unit for unit, entry in progress.entries.items() if entry.status == learner.READY}
    plan = study_plan.with_studied(plan, ready)
    if args.json:
        print(render.study_json(plan, states, material.titles, progress.unknown))
    else:
        said = render.words(contract.language)
        print(render.study_text(plan, states, material.titles, said, progress.unknown))
    return 1 if plan.is_blocked_by_circle else 0


def revision_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the units due on the planning date; a plan with nothing due is no failure."""
    path = _state_path(root, contract, args.state)
    if path is None:
        raise ValueError(
            "no learner state: set `learner_state` under [plan] of study.toml to the path of the reader's state "
            "file, or pass --state"
        )
    date = args.date or datetime.datetime.now().astimezone().date()
    track = study_plan.select_track(contract, args.track, args.outcome)
    entries = learner.load(path, contract.ladder)
    material, states, found = _read(root, contract)
    progress = learner.placed(entries, contract.aliases, material.graph.units)
    plan = revision.plan(material.graph, track, contract.aliases, progress, date)
    due = {row.unit: row.entry for row in plan.due}
    plan = revision.with_demonstrated(plan, _demonstrated(found, contract, due))
    if args.json:
        print(render.revision_json(plan, states, material.titles))
    else:
        print(render.revision_text(plan, states, material.titles, render.words(contract.language)))
    return 0


def author_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the author plan; exit 1 when a circle of required edges stands among what the targets need."""
    track = study_plan.select_track(contract, args.track, ())
    material, states, _ = _read(root, contract)
    plan = author.plan(material.graph, track, states, contract.aliases)
    if args.json:
        print(render.author_json(plan, material.titles))
    else:
        print(render.author_text(plan, material.titles, render.words(contract.language)))
    return 1 if plan.circles else 0


def by_date_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the by-date plan; a partial plan is one too, exit 1 only for a circle of required edges."""
    hours = contract.hours_per_week if args.hours is None else args.hours
    if hours is None:
        raise ValueError("no weekly hours: set `hours_per_week` under [plan] of study.toml, or pass --hours")
    if not (hours > 0 and math.isfinite(hours)):
        raise ValueError(f"--hours {hours}: must be a number larger than 0")
    date = args.date or datetime.datetime.now().astimezone().date()
    if args.by <= date:
        raise ValueError(f"--by {args.by}: must be after the planning date {date}")
    track = study_plan.select_track(contract, args.track, args.outcome)
    path = _state_path(root, contract, args.state)
    entries = learner.load(path, contract.ladder) if path else {}
    material, states, _ = _read(root, contract)
    progress = learner.placed(entries, contract.aliases, material.graph.units)
    selected = study_plan.scope(material.graph, track, contract.aliases)
    budget = by_date.Budget(
        date, args.by, round(hours * 60), contract.ladder, contract.effort.study, contract.effort.revision
    )
    computed = study_plan.plan(material.graph, track, states, contract.aliases)
    plan = by_date.plan(computed, selected, budget, progress.entries, material.efforts)
    reached = set().union(*selected.needed.values()) if selected.needed else set()
    plan = dataclasses.replace(
        plan,
        practice=tuple(sorted(reached & material.practice)),
        with_state=path is not None,
        unknown_ids=progress.unknown,
    )
    if args.json:
        print(render.by_date_json(plan, material.titles))
    else:
        print(render.by_date_text(plan, material.titles, render.words(contract.language)))
    return 1 if computed.is_blocked_by_circle else 0


def _name_unfinished(material: declarations.Material) -> None:
    """Name the plans still being filled in on stderr, so that the plan or the dump itself stays as it is."""
    for data in material.unfinished:
        print(f"note  {data}: [plan] is not filled in; its unit is placed by what is known so far", file=sys.stderr)


def _state_path(root: Path, contract: study.Contract, named: Path | None) -> Path | None:
    """The state file of the call: the one `--state` names, else the contract's; None when neither names one."""
    if named:
        return named
    return root / contract.learner_state if contract.learner_state else None


def _demonstrated(
    found: Sequence[units.Unit], contract: study.Contract, entries: Mapping[str, learner.Entry]
) -> set[str]:
    """The units among `entries` whose outcome is demonstrated at the text they have now.

    No editorial restamp is recorded in a data file yet, so only an attempt at the current digest counts.
    """
    return {
        unit.id
        for unit in found
        if unit.kind == "unit"
        and unit.id in entries
        and any(attempt.digest for attempt in entries[unit.id].attempts)
        and learner.demonstrated(entries[unit.id], digest.digest(unit, found, digest.basis(unit.kind, contract)))
    }


def _read(root: Path, contract: study.Contract) -> tuple[declarations.Material, dict[str, str], list[units.Unit]]:
    """The material, the derived status of each unit and the whole discovery."""
    found = units.discover(root, contract)
    material = declarations.read(root, contract, found)
    _name_unfinished(material)
    chosen = [unit for unit in found if unit.kind == "unit"]
    states = derived.states(chosen, found, root, contract)
    return material, {unit.id: state.status for unit, state in zip(chosen, states, strict=True)}, found
