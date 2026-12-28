"""`azvedi graph`, `azvedi plan study` and `azvedi plan author`; none of them writes a file."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from azvedi.contract import study, units
from azvedi.graph import declarations, dump
from azvedi.plan import author, render
from azvedi.plan import study as study_plan
from azvedi.status import derived


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Register `graph` and `plan`."""
    text = "print the graph of units and prerequisites, one line per node and edge"
    drawing = commands.add_parser("graph", help=text, description=text)
    drawing.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    drawing.set_defaults(run=graph)
    text = "compute a study plan or an author plan from the prerequisites"
    planning = commands.add_parser("plan", help=text, description=text)
    kinds = planning.add_subparsers(dest="kind", required=True)
    for name, function, text in (
        ("study", study_command, "what to study for a track, in order"),
        ("author", author_command, "what to write or finish next for a track"),
    ):
        command = kinds.add_parser(name, help=text, description=text)
        chosen = command.add_mutually_exclusive_group() if name == "study" else command
        chosen.add_argument("--track", default="", help="track of [plan.tracks]; default: plan.default_track")
        if name == "study":
            chosen.add_argument(
                "--outcome", action="append", default=[], help="unit id or folder to reach; may be repeated"
            )
            command.add_argument("--verified-only", action="store_true", help="plan verified units only")
        command.add_argument("--json", action="store_true", help="print one JSON document instead of lines")
        command.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
        command.set_defaults(run=function)


def graph(root: Path, contract: study.Contract, _: argparse.Namespace) -> int:
    """Print the dump; the notes go to stderr, so the dump stays one line per node and edge."""
    material = declarations.read(root, contract, units.discover(root, contract))
    for line in dump.lines(material.graph):
        print(line)
    for note in material.graph.notes:
        print(f"note  {note.unit}: a link to the section or theme {note.page} draws no edge", file=sys.stderr)
    return 0


def study_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the study plan; exit 1 when a circle of required edges stops a target."""
    track = study_plan.select_track(contract, args.track, args.outcome)
    material, states = _read(root, contract)
    plan = study_plan.plan(material.graph, track, states, contract.aliases, verified_only=args.verified_only)
    if args.json:
        print(render.study_json(plan, states, material.titles))
    else:
        print(render.study_text(plan, states, material.titles, render.words(contract.language)))
    return 1 if plan.is_blocked_by_circle else 0


def author_command(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Print the author plan; exit 1 when a circle of required edges stands among what the targets need."""
    track = study_plan.select_track(contract, args.track, ())
    material, states = _read(root, contract)
    plan = author.plan(material.graph, track, states, contract.aliases)
    if args.json:
        print(render.author_json(plan, material.titles))
    else:
        print(render.author_text(plan, material.titles, render.words(contract.language)))
    return 1 if plan.circles else 0


def _read(root: Path, contract: study.Contract) -> tuple[declarations.Material, dict[str, str]]:
    """The material and the derived status of each unit."""
    found = units.discover(root, contract)
    material = declarations.read(root, contract, found)
    chosen = [unit for unit in found if unit.kind == "unit"]
    states = derived.states(chosen, found, root, contract)
    return material, {unit.id: state.status for unit, state in zip(chosen, states, strict=True)}
