"""The unit skeleton: the first TOML block of `brief.md`."""

from __future__ import annotations

import dataclasses
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path

from azvedi.contract import schema

_BLOCK = re.compile(r"^```toml[ \t]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)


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
    block = _BLOCK.search(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
    if block is None:
        raise schema.RecordError(f"{path.name} has no ```toml block")
    try:
        raw = tomllib.loads(block[1])
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"the block in {path.name} is not valid TOML: {error}") from error
    record = schema.validated(raw, "skeleton", path.name)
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
