"""`azvedi metrics cost|review|sources`: print a report, or one JSON document, and write records when asked."""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import os
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from azvedi import work
from azvedi.contract import study
from azvedi.metrics import cost, coverage, review


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Add the `metrics` command and its three reports."""
    text = "say what the work spent, what the reviews found and what the articles rest on, from the records"
    reports = commands.add_parser("metrics", help=text, description=text).add_subparsers(dest="report", required=True)
    for name, function, about in (
        ("cost", _cost, "tokens of review runs, of `azvedi work` and of the harness logs given"),
        ("review", _review, "findings of the reviews of each unit and what became of them"),
        ("sources", _sources, "source keys, evidence levels and web addresses without a key"),
    ):
        command = reports.add_parser(name, help=about, description=about)
        command.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
        command.add_argument("--json", action="store_true", help="print one JSON document instead of lines")
        command.add_argument("--out", type=Path, help="new file for the records, one JSON object on each line")
        command.set_defaults(run=function)
        if name == "cost":
            command.add_argument(
                "--log",
                action="append",
                default=[],
                metavar="HARNESS=PATH",
                help=f"a session log or a folder of them; harness: {', '.join(cost.READERS)}",
            )
            command.add_argument("--since", default="", metavar="DATE", help="count from this day on (YYYY-MM-DD)")


def _cost(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    given = [_log(value) for value in args.log]
    since = datetime.date.fromisoformat(args.since).isoformat() if args.since else ""
    _check_out(args.out)
    spend = cost.collect(root, contract, given, since, work.own_levels(contract, os.environ))
    return _report(args, cost.document(spend, since), cost.text, (record.row() for record in spend.records))


def _review(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    _check_out(args.out)
    report = review.document(review.collect(root, contract))
    return _report(args, report, review.text, report["units"])


def _sources(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    _check_out(args.out)
    found = coverage.collect(root, contract)
    rows = (dataclasses.asdict(row) for row in (*found.keys, *found.bare))
    return _report(args, coverage.document(found), coverage.text, rows)


def _log(value: str) -> tuple[str, Path]:
    harness, _, path = value.partition("=")
    if harness not in cost.READERS or not path:
        raise ValueError(f"--log {value}: write HARNESS=PATH with a harness of {', '.join(cost.READERS)}")
    return harness, Path(path).expanduser()


def _check_out(out: Path | None) -> None:
    """Refuse before the reading what could not be written after it."""
    if out is None:
        return
    if out.exists() or out.is_symlink():
        raise ValueError(f"{out} already exists; name another --out")
    if not out.parent.is_dir():
        raise ValueError(f"the folder of --out {out} does not exist")


def _report(
    args: argparse.Namespace,
    report: Mapping[str, object],
    text: Callable[[Mapping[str, object]], list[str]],
    rows: Iterable[Mapping[str, object]],
) -> int:
    if args.out is not None:
        try:
            with args.out.open("x", encoding="utf-8") as file:
                file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        except OSError as error:
            raise ValueError(f"{args.out}: {error.strerror}") from error
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("\n".join(text(report)))
    return 0
