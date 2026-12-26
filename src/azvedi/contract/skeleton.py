"""The unit skeleton: the first TOML block of `brief.md`."""

from __future__ import annotations

import dataclasses
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema

_BLOCK = re.compile(r"^```toml[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)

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


@dataclasses.dataclass(frozen=True)
class Claim:
    """A key claim planned for the article."""

    id: str
    kind: str
    planned_evidence: str
    execution: str
    outcome_required: bool
    depends_on: tuple[str, ...]
    sources: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Expectation:
    """A number the article states and the text its run prints right before it."""

    label: str
    value: float
    tolerance: float


@dataclasses.dataclass(frozen=True)
class Skeleton:
    """The parsed skeleton, as far as the checks read it."""

    author_family: str
    prerequisites: tuple[str, ...]
    claims: tuple[Claim, ...]
    executions: tuple[str, ...]
    expected: Mapping[str, tuple[Expectation, ...]]
    commands: Mapping[str, str]


def load(path: Path) -> Skeleton:
    """Read and validate a skeleton file."""
    return parse(path.read_text(encoding="utf-8"), path.name)


def parse(text: str, name: str) -> Skeleton:
    """Validate the skeleton in the text of a `brief.md`; `name` stands in the messages."""
    block = _BLOCK.search(text.replace("\r\n", "\n"))
    if block is None:
        raise schema.RecordError(f"{name} has no ```toml block")
    try:
        raw = tomllib.loads(block[1])
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"the block in {name} is not valid TOML: {error}") from error
    record = schema.validated(raw, "skeleton", name)
    return Skeleton(
        author_family=record.get("author_family", ""),
        prerequisites=tuple(record["prerequisites"]),
        claims=tuple(
            Claim(
                id=claim["id"],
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
                Expectation(row["label"], row["value"], row["tolerance"]) for row in execution["expect"]
            )
            for execution in record["execution"]
        },
        commands={execution["id"]: execution["command"] for execution in record["execution"]},
    )
