"""The unit skeleton: the `[plan]` table of the article's data file."""

from __future__ import annotations

import dataclasses
import tomllib
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema

SOURCED = ("E1", "E2", "E3")  # the evidence levels that rest on a source key
# The evidence each kind of claim may rest on (design §8); the stamp gate accepts no more of it (ADR 0001 D04).
ALLOWED: Mapping[str, tuple[str, ...]] = {
    "definition": (*SOURCED, "E6"),
    "formula": (*SOURCED, "E4"),
    "computed": ("E4", "E5"),
    "third-party-number": (*SOURCED, "E5"),
    "product-behaviour": SOURCED,
    "practice": (*SOURCED, "E6"),
    "comparison": SOURCED,
    "historical": SOURCED,
    "inference": (*SOURCED, "E4"),
}

_TEXTS = ("outcome", "example", "self_check")  # the texts the schema wants filled


@dataclasses.dataclass(frozen=True)
class Claim:
    """A key claim planned for the article."""

    id: str
    statement: str
    kind: str
    planned_evidence: str
    execution: str
    outcome_required: bool
    depends_on: tuple[str, ...]
    sources: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Topic:
    """A topic of the coverage map; an empty string stands for an absent field."""

    topic: str
    treat: str
    claims: tuple[str, ...]
    lead: str
    unit: str
    why: str


@dataclasses.dataclass(frozen=True)
class Expectation:
    """A number the article states and the text its run prints right before it; None until the code printed it."""

    label: str
    value: float | None
    tolerance: float


@dataclasses.dataclass(frozen=True, order=True)
class Condition:
    """For which tracks an entry holds; an empty string names no condition."""

    goal: str = ""
    role: str = ""
    branch: str = ""


@dataclasses.dataclass(frozen=True)
class Prerequisite:
    """One `[[plan.prerequisite]]` entry: a prerequisite that is helpful, conditional or only proposed."""

    unit: str
    need: str
    when: Condition = Condition()
    asserted_by: str = "human"


@dataclasses.dataclass(frozen=True)
class Skeleton:
    """The parsed skeleton, as far as the checks read it."""

    author_family: str
    prerequisites: tuple[str, ...]
    claims: tuple[Claim, ...]
    executions: tuple[str, ...]
    expected: Mapping[str, tuple[Expectation, ...]]
    commands: Mapping[str, str]
    theses: tuple[str, ...] = ()
    topics: tuple[Topic, ...] = ()
    entries: tuple[Prerequisite, ...] = ()
    effort_minutes: int | None = None


def load(path: Path) -> Skeleton | None:
    """Read the `[plan]` table of a unit's data file; None when the file holds no plan."""
    record = _record(path)
    return None if record is None else _build(record, path.name)


def load_unfinished(path: Path) -> tuple[Skeleton | None, tuple[str, ...]]:
    """Read a plan its author may still be filling in, and name the texts that are empty.

    `azvedi new` writes these texts empty. Everything else has to be valid, as in `load`.
    """
    record = _record(path)
    if record is None:
        return None, ()
    empty = tuple(name for name in _TEXTS if record.get(name) == "")
    return _build({**record, **dict.fromkeys(empty, "-")}, path.name), empty


def _record(path: Path) -> Mapping[str, object] | None:
    """The `[plan]` table as written; None when there is no file or no table."""
    if not path.is_file():
        return None
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:  # broken TOML or not UTF-8
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    return raw.get("plan")


def parse(text: str, name: str) -> Skeleton:
    """Validate the `[plan]` table of the text of a data file; `name` stands in the messages."""
    try:
        raw = tomllib.loads(text)
    except ValueError as error:
        raise schema.RecordError(f"{name} is not valid TOML: {error}") from error
    if "plan" not in raw:
        raise schema.RecordError(f"{name} has no [plan]")
    return _build(raw["plan"], name)


def _build(record: Mapping[str, object], name: str) -> Skeleton:
    """Validate a `[plan]` table and build the skeleton; `name` stands in the messages."""
    record = schema.validated(record, "skeleton", name)
    return Skeleton(
        author_family=record.get("author_family", ""),
        prerequisites=tuple(record["prerequisites"]),
        claims=tuple(
            Claim(
                id=claim["id"],
                statement=claim.get("statement", ""),
                kind=claim["kind"],
                planned_evidence=claim["planned_evidence"],
                execution=claim.get("execution", ""),
                outcome_required=claim["outcome_required"],
                depends_on=tuple(claim["depends_on"]),
                sources=tuple(claim["sources"]),
            )
            for claim in record["claim"]
        ),
        executions=tuple(execution["id"] for execution in record["execution"]),
        expected={
            execution["id"]: tuple(
                Expectation(row["label"], row.get("value"), row["tolerance"]) for row in execution["expect"]
            )
            for execution in record["execution"]
        },
        commands={execution["id"]: execution["command"] for execution in record["execution"]},
        theses=tuple(record["theses"]),
        topics=tuple(
            Topic(
                topic=topic["topic"],
                treat=topic["treat"],
                claims=tuple(topic["claims"]),
                lead=topic.get("lead", ""),
                unit=topic.get("unit", ""),
                why=topic.get("why", ""),
            )
            for topic in record["topic"]
        ),
        entries=tuple(
            Prerequisite(
                entry["unit"],
                entry["need"],
                Condition(**entry.get("when", {})),
                entry.get("asserted_by", "human"),
            )
            for entry in record["prerequisite"]
        ),
        effort_minutes=record.get("effort_minutes"),
    )
