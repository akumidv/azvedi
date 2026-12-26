"""The records of a review: `run.toml`, `result.toml` and the `[review]` table of the article's data file."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from azvedi.contract import schema, units
from azvedi.review import toml
from azvedi.status import digest

RUN, RESULT = "run.toml", "result.toml"
WHOLE = "*"  # locator of a source served in full
HEADING = "Technical data of the article. The [review] table is written by azvedi; do not edit it."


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
    method: str = ""
    checklist: str = ""
    span_sha: Mapping[tuple[str, str], str] = dataclasses.field(default_factory=dict)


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
    severity: str
    place: str
    text: str
    blocking: bool

    @property
    def is_major(self) -> bool:
        """The finding is a major one; only majors need a triage decision before a stamp."""
        return self.severity == "major"


@dataclasses.dataclass(frozen=True)
class Disposition:
    """The triage decision on a finding."""

    decision: str
    by: str
    reason: str = ""


@dataclasses.dataclass(frozen=True)
class Result:
    """What the reviewer answered; `dispositions` is keyed by finding id."""

    inventory_complete: bool
    coverage_confirmed: bool
    sources: tuple[SourceRow, ...]
    findings: tuple[ReviewFinding, ...]
    dispositions: Mapping[str, Disposition]


@dataclasses.dataclass(frozen=True)
class Reviewer:
    """The engine that reviewed, as the `[review]` table keeps it."""

    engine: str
    family: str
    level: str
    model: str
    effort: str = ""


@dataclasses.dataclass(frozen=True)
class EvidenceRow:
    """One accepted claim and the evidence it rests on."""

    claim: str
    evidence: str
    key: str = ""
    locator: str = ""
    sha256: str = ""


@dataclasses.dataclass(frozen=True)
class Remark:
    """A finding the stamp kept: rejected, with the reason it was rejected for, or deferred."""

    id: str
    severity: str
    place: str
    text: str
    reason: str = ""


@dataclasses.dataclass(frozen=True)
class ReviewFile:
    """The `[review]` table beside the article (ADR 0001 D09); no unit id: the file moves with the unit."""

    run: str
    date: str
    digest: str
    basis: digest.Basis
    covered: tuple[str, ...]
    rounds: int
    method: str
    checklist: str
    independence: str
    author_family: str
    reviewer: Reviewer
    evidence: tuple[EvidenceRow, ...] = ()
    rejected: tuple[Remark, ...] = ()
    deferred: tuple[Remark, ...] = ()
    rebased_from: str = ""
    seal: str = ""


def load_run(folder: Path) -> Run:
    """Read the driver's record of the run in the folder."""
    path = folder / RUN
    record = schema.validated(_read(path), "run", str(path))
    if record["id"] != folder.name:
        raise schema.RecordError(f"{path} says id = {record['id']!r}, but its folder is {folder.name!r}")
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
        method=record["method"],
        checklist=record["checklist"],
        span_sha={(span["key"], span["locator"]): span["sha256"] for span in record["span"] if "sha256" in span},
    )


def load_result(folder: Path) -> Result:
    """Read the reviewer's answer."""
    path = folder / RESULT
    record = schema.validated(_read(path), "result", str(path))
    return Result(
        inventory_complete=record["inventory_complete"],
        coverage_confirmed=record["coverage_confirmed"],
        sources=tuple(
            SourceRow(row["claim"], row["evidence"], row.get("key", ""), row.get("locator", ""), row["outcome"])
            for row in record["source"]
        ),
        findings=tuple(
            ReviewFinding(row["id"], row["severity"], row["place"], row["text"], row["blocking"])
            for row in record["finding"]
        ),
        dispositions={
            row["finding"]: Disposition(row["decision"], row["by"], row["reason"]) for row in record["disposition"]
        },
    )


def load_review(path: Path) -> ReviewFile | None:
    """Read the `[review]` table of a data file; None when the file has no such table.

    A record that is unreadable, does not fit the schema or has a wrong seal is a broken record: RecordError.
    """
    raw = _read(path)
    if "review" not in raw:
        return None
    record = schema.validated(raw, "article", str(path))
    review = record["review"]
    if review["seal"] != _seal(review):
        raise schema.RecordError(f"{path} is a broken record: its seal does not match the table")
    basis = review["basis"]
    return ReviewFile(
        run=review["run"],
        date=review["date"],
        digest=review["digest"],
        basis=digest.Basis(tuple(basis["status"]), tuple(basis["digest_exclude"])),
        covered=tuple(review["covered"]),
        rounds=review["rounds"],
        method=review["method"],
        checklist=review["checklist"],
        independence=review["independence"],
        author_family=review["author_family"],
        reviewer=Reviewer(
            review["reviewer"]["engine"],
            review["reviewer"]["family"],
            review["reviewer"]["level"],
            review["reviewer"]["model"],
            review["reviewer"].get("effort", ""),
        ),
        evidence=tuple(
            EvidenceRow(
                row["claim"], row["evidence"], row.get("key", ""), row.get("locator", ""), row.get("sha256", "")
            )
            for row in review.get("evidence", [])
        ),
        rejected=tuple(
            Remark(row["id"], row["severity"], row["place"], row["text"], row["reason"])
            for row in review.get("rejected", [])
        ),
        deferred=tuple(
            Remark(row["id"], row["severity"], row["place"], row["text"], row.get("reason", ""))
            for row in review.get("deferred", [])
        ),
        rebased_from=review.get("rebased_from", ""),
        seal=review["seal"],
    )


def review_of(unit: units.Unit) -> ReviewFile | None:
    """The `[review]` table of the unit's data file; None when the file is absent, broken or holds no table."""
    try:
        return load_review(unit.data)
    except (schema.RecordError, OSError):
        return None


def article_text(review: ReviewFile, others: Mapping[str, Any]) -> str:
    """Render a data file: the new `[review]` table, then every other table as it was."""
    body = {
        "run": review.run,
        "date": review.date,
        "digest": review.digest,
        **({"rebased_from": review.rebased_from} if review.rebased_from else {}),
        "covered": list(review.covered),
        "rounds": review.rounds,
        "method": review.method,
        "checklist": review.checklist,
        "independence": review.independence,
        "author_family": review.author_family,
    }
    tables = {
        "basis": {
            "generation": digest.GENERATION,
            "status": list(review.basis.status),
            "digest_exclude": list(review.basis.exclude),
        },
        "reviewer": {
            "engine": review.reviewer.engine,
            "family": review.reviewer.family,
            "level": review.reviewer.level,
            "model": review.reviewer.model,
            **({"effort": review.reviewer.effort} if review.reviewer.effort else {}),
        },
        **({"evidence": [_evidence_row(row) for row in review.evidence]} if review.evidence else {}),
        **({"rejected": [_remark_row(row) for row in review.rejected]} if review.rejected else {}),
        **({"deferred": [_remark_row(row) for row in review.deferred]} if review.deferred else {}),
    }
    record = {"schema": 1, "review": {**body, "seal": _seal({**body, **tables}), **tables}, **others}
    return toml.dumps(record, HEADING)


def _evidence_row(row: EvidenceRow) -> dict[str, Any]:
    return {
        "claim": row.claim,
        "evidence": row.evidence,
        **({"key": row.key} if row.key else {}),
        **({"locator": row.locator} if row.locator else {}),
        **({"sha256": row.sha256} if row.sha256 else {}),
    }


def _remark_row(row: Remark) -> dict[str, Any]:
    return {
        "id": row.id,
        "severity": row.severity,
        "place": row.place,
        "text": row.text,
        **({"reason": row.reason} if row.reason else {}),
    }


def _seal(record: Mapping[str, Any]) -> str:
    """The seal: sha256 over the record without its seal, in one canonical serialisation."""
    body = {key: value for key, value in record.items() if key != "seal"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _read(path: Path) -> dict[str, Any]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"{path} does not exist") from error
    except ValueError as error:  # broken TOML or not UTF-8
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    return raw
