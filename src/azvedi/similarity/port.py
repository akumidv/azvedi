"""The similarity port: what is asked and what comes back, whoever ranks."""

from __future__ import annotations

import dataclasses
import enum


class Point(enum.StrEnum):
    """The closed choice that is proposed."""

    DUPLICATE = "duplicate"
    PLACEMENT = "placement"
    PREREQUISITE = "prerequisite"


@dataclasses.dataclass(frozen=True)
class Question:
    """A text to compare; `unit` is its id when it is a unit's own article."""

    point: Point
    text: str
    unit: str | None = None


@dataclasses.dataclass(frozen=True)
class Document:
    """A unit as a ranker reads it."""

    unit: str
    text: str


@dataclasses.dataclass(frozen=True)
class Speaker:
    """A unit that speaks for a proposed section."""

    unit: str
    score: float


@dataclasses.dataclass(frozen=True)
class Proposal:
    """One ranked candidate; it orders no plan, stamps nothing and is no evidence.

    `unit` is the proposed unit, for `placement` the proposed section (a folder), and then `speakers` are the units
    of that section that speak for it, the closest first.
    """

    point: Point
    unit: str
    score: float
    rank: int
    ranker: str
    asserted_by: str = "model-proposed"
    speakers: tuple[Speaker, ...] = ()
