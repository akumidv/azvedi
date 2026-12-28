"""`azvedi similar`: print the proposals."""

from __future__ import annotations

import argparse
import dataclasses
import json
from pathlib import Path

from azvedi.contract import study
from azvedi.similarity import bm25, port, propose

CHOICE = "whether this is a new unit or a part of one in these sections is the author's choice"


def run(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Run the command; it writes no file."""
    answer = propose.propose(args.subject, root, contract, port.Point(args.point), args.limit)
    if args.json:
        print(document(answer))
        return 0
    for proposal in answer.proposals:
        print(f"{proposal.rank:>3}  {proposal.score:8.{bm25.DIGITS}f}  {proposal.unit}")
        for speaker in proposal.speakers:
            print(f"{'':15}{speaker.score:8.{bm25.DIGITS}f}  {speaker.unit}")
    if not answer.proposals:
        print("no proposals")
    if answer.point is port.Point.PLACEMENT:
        print(CHOICE)
    return 0


def document(answer: propose.Answer) -> str:
    """Return the answer as one JSON document."""
    return json.dumps({"schema": 1, **dataclasses.asdict(answer)}, ensure_ascii=False, indent=2)
