"""The records of a review run as typed values: `run.toml`, `result.toml` and `stamp.toml`."""

from __future__ import annotations

import dataclasses
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from azvedi.contract import schema
from azvedi.review import toml
from azvedi.status import digest

RUN, RESULT, STAMP = "run.toml", "result.toml", "stamp.toml"
WHOLE = "*"  # locator of a source served in full


@dataclasses.dataclass(frozen=True)
class Rerun:
    """One repeated execution; `values` maps an output label to the number it printed."""

    execution: str
    exit_status: int
    values: Mapping[str, float]


@dataclasses.dataclass(frozen=True)
class Run:
    """What the driver recorded, as far as the stamp reads it."""

    id: str
    mode: str
    unit: str
    digest: str
    basis: str
    check_errors: int
    check_findings: tuple[str, ...]
    copied: tuple[str, ...]
    independence: str
    contaminated: str
    author_family: str
    reviewer: str
    reviewer_family: str
    spans: frozenset[tuple[str, str]]
    has_attempt_before_reveal: bool
    reruns: tuple[Rerun, ...]
    reviewer_level: str = ""
    reviewer_model: str = ""
    reviewer_effort: str = ""


@dataclasses.dataclass(frozen=True)
class SourceRow:
    """The reviewer's verdict on one piece of evidence of a claim."""

    claim: str
    evidence: str
    key: str
    locator: str
    outcome: str

    @property
    def id(self) -> str:
        """The evidence as the stamp binds it."""
        return f"{self.key}#{self.locator}" if self.key else self.evidence


@dataclasses.dataclass(frozen=True)
class ReviewFinding:
    """One remark of the reviewer."""

    id: str
    is_major: bool
    is_blocking: bool


@dataclasses.dataclass(frozen=True)
class Disposition:
    """The triage decision on a finding."""

    decision: str
    by: str


@dataclasses.dataclass(frozen=True)
class Result:
    """What the reviewer answered; `dispositions` is keyed by finding id."""

    inventory_complete: bool
    coverage_confirmed: bool
    sources: tuple[SourceRow, ...]
    findings: tuple[ReviewFinding, ...]
    dispositions: Mapping[str, Disposition]


@dataclasses.dataclass(frozen=True)
class Stamp:
    """The accepted text of a run."""

    run: str
    date: str
    digest: str
    basis: digest.Basis
    covered: tuple[str, ...]
    evidence: Mapping[str, tuple[str, ...]]
    rebased_from: str = ""


def load_run(folder: Path) -> Run:
    """Read the driver's record of the run in the folder."""
    record = _read(folder / RUN, "run")
    if record["id"] != folder.name:
        raise schema.RecordError(f"{folder / RUN} says id = {record['id']!r}, but its folder is {folder.name!r}")
    return Run(
        id=record["id"],
        mode=record["mode"],
        unit=record["unit"],
        digest=record["digest"],
        basis=record["basis"],
        check_errors=record["check_errors"],
        check_findings=tuple(record["check_findings"]),
        copied=tuple(record["copy"]),
        independence=record["independence"],
        contaminated=record["contaminated"],
        author_family=record["author"]["family"],
        reviewer=record["reviewer"]["engine"],
        reviewer_family=record["reviewer"]["family"],
        reviewer_level=record["reviewer"].get("level", ""),
        reviewer_model=record["reviewer"].get("model", ""),
        reviewer_effort=record["reviewer"].get("effort", ""),
        spans=frozenset((span["key"], span["locator"]) for span in record["span"]),
        has_attempt_before_reveal=record.get("self_check", {}).get("revealed_after_attempt", False),
        reruns=tuple(
            Rerun(row["execution"], row["exit_status"], {value["label"]: value["got"] for value in row["values"]})
            for row in record["rerun"]
        ),
    )


def load_result(folder: Path) -> Result:
    """Read the reviewer's answer."""
    record = _read(folder / RESULT, "result")
    return Result(
        inventory_complete=record["inventory_complete"],
        coverage_confirmed=record["coverage_confirmed"],
        sources=tuple(
            SourceRow(row["claim"], row["evidence"], row.get("key", ""), row.get("locator", ""), row["outcome"])
            for row in record["source"]
        ),
        findings=tuple(
            ReviewFinding(row["id"], row["severity"] == "major", row["blocking"]) for row in record["finding"]
        ),
        dispositions={row["finding"]: Disposition(row["decision"], row["by"]) for row in record["disposition"]},
    )


def load_stamp(folder: Path) -> Stamp:
    """Read the stamp of the run in the folder."""
    record = _read(folder / STAMP, "stamp")
    basis = record["basis"]
    return Stamp(
        run=record["run"],
        date=record["date"],
        digest=record["digest"],
        basis=digest.Basis(tuple(basis["status"]), tuple(basis["digest_exclude"])),
        covered=tuple(record["covered"]),
        evidence={claim: tuple(ids) for claim, ids in record["evidence"].items()},
        rebased_from=record.get("rebased_from", ""),
    )


def stamp_text(stamp: Stamp) -> str:
    """Render a stamp as the text of `stamp.toml`."""
    basis = {
        "generation": digest.GENERATION,
        "status": list(stamp.basis.status),
        "digest_exclude": list(stamp.basis.exclude),
    }
    record = {
        "schema": 1,
        "run": stamp.run,
        "date": stamp.date,
        "digest": stamp.digest,
        **({"rebased_from": stamp.rebased_from} if stamp.rebased_from else {}),
        "covered": list(stamp.covered),
        "basis": basis,
        "evidence": {claim: list(ids) for claim, ids in sorted(stamp.evidence.items())},
    }
    return toml.dumps(record, "Written by azvedi; do not edit.")


def _read(path: Path, name: str) -> dict[str, Any]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"{path} does not exist") from error
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    return schema.validated(raw, name, str(path))
