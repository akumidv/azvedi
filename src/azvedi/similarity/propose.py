"""The proposals of each point for one subject of a project. Reads only."""

from __future__ import annotations

import dataclasses
from collections.abc import Collection, Sequence
from pathlib import Path

from azvedi.contract import skeleton, study, units
from azvedi.similarity import bm25, corpus, port

SPEAKERS = 3  # units shown for a proposed section


@dataclasses.dataclass(frozen=True)
class Answer:
    """The proposals on a subject; `unit` is its id, None for a draft that is no unit."""

    point: port.Point
    unit: str | None
    proposals: tuple[port.Proposal, ...]


def propose(
    subject: str, root: Path, contract: study.Contract, point: port.Point = port.Point.DUPLICATE, limit: int = 10
) -> Answer:
    """Answer one point for a unit id or the path of a draft."""
    if limit < 1:
        raise ValueError(f"--limit {limit}: name 1 or more")
    found = units.discover(root, contract)
    unit, article = _subject(subject, contract, found)
    if point is port.Point.PLACEMENT and unit:
        raise ValueError(f"{unit.id} is a unit and has its place: placement is asked for a draft")
    if point is port.Point.PREREQUISITE and not unit:
        raise ValueError(f"{subject} is no unit: prerequisite is asked for a unit")
    text = corpus.read(article, contract)
    if not bm25.words(text):
        raise ValueError(f"{article} holds no words to compare")
    question = port.Question(point, text, unit.id if unit else None)
    ranked = bm25.rank(question, corpus.units_of(found, contract))
    if point is port.Point.PLACEMENT:
        ranked = _sections(ranked)
    elif point is port.Point.PREREQUISITE:
        ranked = _without(ranked, _declared(unit, contract))
    return Answer(point, question.unit, tuple(ranked[:limit]))


def _subject(subject: str, contract: study.Contract, found: Sequence[units.Unit]) -> tuple[units.Unit | None, Path]:
    """Return the unit the subject names, when it names one, and the file to read."""
    name = units.resolve(subject, contract.aliases)
    known = [unit for unit in found if unit.kind == "unit"]
    if unit := next((unit for unit in known if unit.id == name), None):
        return unit, unit.article
    try:
        path = Path(subject).resolve(strict=True)
    except OSError:  # no such file, or a name the system refuses
        path = None
    if path is None or not path.is_file():
        raise ValueError(f"no unit {name!r} and no file {subject!r}")
    return next((unit for unit in known if unit.article.resolve() == path), None), path


def _sections(ranked: Sequence[port.Proposal]) -> list[port.Proposal]:
    """Turn ranked units into ranked sections, their parent folders; the closest unit gives the section its score."""
    speakers: dict[str, list[port.Speaker]] = {}
    for proposal in ranked:
        section = proposal.unit.rpartition("/")[0] or "."
        speakers.setdefault(section, []).append(port.Speaker(proposal.unit, proposal.score))
    order = sorted(speakers, key=lambda section: (-speakers[section][0].score, section))
    return [
        port.Proposal(
            port.Point.PLACEMENT,
            section,
            speakers[section][0].score,
            number,
            bm25.NAME,
            speakers=tuple(speakers[section][:SPEAKERS]),
        )
        for number, section in enumerate(order, 1)
    ]


def _without(ranked: Sequence[port.Proposal], declared: Collection[str]) -> list[port.Proposal]:
    kept = [proposal for proposal in ranked if proposal.unit not in declared]
    return [dataclasses.replace(proposal, rank=number) for number, proposal in enumerate(kept, 1)]


def _declared(unit: units.Unit, contract: study.Contract) -> set[str]:
    """Return the current ids of the prerequisites the unit's `[plan]` declares."""
    try:
        plan = skeleton.load(unit.data)
    except OSError as error:
        raise ValueError(f"{unit.data}: {error.strerror}") from error
    return {units.resolve(name, contract.aliases) for name in plan.prerequisites} if plan else set()
