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

RUN, RESULT, SNAPSHOT = "run.toml", "result.toml", "snapshot.json"
WHOLE = "*"  # locator of a source served in full
HEADING = "Technical data of the article. The author writes [plan]; azvedi writes [review] and keeps the rest."


@dataclasses.dataclass(frozen=True)
class Rerun:
    """One repeated execution; `values` maps an output label to the number it printed."""

    execution: str
    exit_status: int
    values: Mapping[str, float]


@dataclasses.dataclass(frozen=True)
class Hunk:
    """One changed place of the unit, as the tool computed it; `old`/`new` are shown texts, binary ones the sha256."""

    id: str
    file: str
    section: str = ""
    old: str = ""
    new: str = ""


@dataclasses.dataclass(frozen=True)
class FindingNote:
    """An earlier finding or kept remark as the reviewer is given it, verbatim, with its last decision."""

    severity: str
    blocking: bool
    place: str
    text: str
    decision: str = ""
    reason: str = ""
    quote: str = ""
    rule: str = ""


@dataclasses.dataclass(frozen=True)
class PreviousRow:
    """One earlier finding given to the reviewer under an id of its own (`P1`, `P2`, ...)."""

    id: str
    run: str = ""
    finding: FindingNote | None = None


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
    solved_again: bool = True  # the reviewer solved the self-check again; R24.16 lets a change run say false
    method: str = ""
    checklist: str = ""
    span_sha: Mapping[tuple[str, str], str] = dataclasses.field(default_factory=dict)
    snapshot: str = ""
    base_run: str = ""
    base_digest: str = ""
    hunks: tuple[Hunk, ...] = ()
    impact_sections: tuple[str, ...] = ()
    impact_claims: frozenset[str] = frozenset()
    previous: tuple[PreviousRow, ...] = ()
    reviewer_session: str = ""
    calls: tuple[Mapping[str, Any], ...] = ()  # spend, one row per model call, as the record holds it
    replaced: tuple[Mapping[str, str], ...] = ()
    at: str = ""  # the moment the review started, UTC; runs of older versions hold none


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
    quote: str = ""
    rule: str = ""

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
class HunkAnswer:
    """The reviewer's answer on one tool-computed hunk; `finding` names a finding of this answer or a P-id."""

    id: str
    outcome: str
    finding: str = ""


@dataclasses.dataclass(frozen=True)
class PreviousAnswer:
    """The reviewer's answer on one earlier finding."""

    id: str
    outcome: str


@dataclasses.dataclass(frozen=True)
class Result:
    """What the reviewer answered; `dispositions` is keyed by finding id."""

    inventory_complete: bool
    coverage_confirmed: bool
    sources: tuple[SourceRow, ...]
    findings: tuple[ReviewFinding, ...]
    dispositions: Mapping[str, Disposition]
    impact_bounded: bool | None = None
    hunk_rows: tuple[HunkAnswer, ...] = ()
    previous_rows: tuple[PreviousAnswer, ...] = ()


@dataclasses.dataclass(frozen=True)
class Reviewer:
    """The engine that reviewed, as the `[review]` table keeps it."""

    engine: str
    family: str
    level: str
    model: str
    effort: str = ""


@dataclasses.dataclass(frozen=True)
class RunNote:
    """One run a stamp stands on; `mode` is empty for the run of a stamp made before the list existed."""

    id: str
    mode: str
    engine: str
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
    runs: tuple[RunNote, ...] = ()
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
    if record["mode"] == "change" and "base" not in record:
        raise schema.RecordError(f"{path} is a change run without [base]: a broken record")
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
        reviewer_session=record["reviewer"].get("session", ""),
        at=record.get("at", ""),
        calls=tuple(record["call"]),
        replaced=tuple(record["replaced"]),
        spans=frozenset((span["key"], span["locator"]) for span in record["span"]),
        has_attempt_before_reveal=record.get("self_check", {}).get("revealed_after_attempt", False),
        solved_again=record.get("self_check", {}).get("solved_again", True),
        reruns=tuple(
            Rerun(row["execution"], row["exit_status"], {value["label"]: value["got"] for value in row["values"]})
            for row in record["rerun"]
        ),
        method=record["method"],
        checklist=record["checklist"],
        span_sha={(span["key"], span["locator"]): span["sha256"] for span in record["span"] if "sha256" in span},
        snapshot=record.get("snapshot", ""),
        base_run=record.get("base", {}).get("run", ""),
        base_digest=record.get("base", {}).get("digest", ""),
        hunks=tuple(
            Hunk(row["id"], row["file"], row.get("section", ""), row.get("old", ""), row.get("new", ""))
            for row in record.get("hunk", [])
        ),
        impact_sections=tuple(record.get("impact", {}).get("sections", [])),
        impact_claims=frozenset(record.get("impact", {}).get("claims", [])),
        previous=tuple(
            PreviousRow(
                row["id"],
                row.get("run", ""),
                FindingNote(
                    row["finding"]["severity"],
                    row["finding"]["blocking"],
                    row["finding"]["place"],
                    row["finding"]["text"],
                    row["finding"].get("decision", ""),
                    row["finding"].get("reason", ""),
                    row["finding"].get("quote", ""),
                    row["finding"].get("rule", ""),
                ),
            )
            for row in record.get("previous", [])
        ),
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
            ReviewFinding(
                row["id"],
                row["severity"],
                row["place"],
                row["text"],
                row["blocking"],
                row.get("quote", ""),
                row.get("rule", ""),
            )
            for row in record["finding"]
        ),
        dispositions={
            row["finding"]: Disposition(row["decision"], row["by"], row["reason"]) for row in record["disposition"]
        },
        impact_bounded=record.get("impact_bounded"),
        hunk_rows=tuple(
            HunkAnswer(row["id"], row["outcome"], row.get("finding", "")) for row in record.get("hunk", [])
        ),
        previous_rows=tuple(PreviousAnswer(row["id"], row["outcome"]) for row in record.get("previous", [])),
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
        runs=tuple(
            RunNote(row["id"], row.get("mode", ""), row["engine"], row["model"], row.get("effort", ""))
            for row in review.get("runs", [])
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


def review_table(review: ReviewFile) -> dict[str, Any]:
    """The `[review]` table as a record: every field it holds, with the seal over the rest of it."""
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
        **({"runs": [_run_row(row) for row in review.runs]} if review.runs else {}),
        **({"evidence": [_evidence_row(row) for row in review.evidence]} if review.evidence else {}),
        **({"rejected": [_remark_row(row) for row in review.rejected]} if review.rejected else {}),
        **({"deferred": [_remark_row(row) for row in review.deferred]} if review.deferred else {}),
    }
    return {**body, **tables, "seal": _seal({**body, **tables})}


def plan_text(unit: units.Unit) -> str | None:
    """The unit's data file as the author wrote it, `[review]` blanked so line numbers stay; None without a plan.

    The reviewer sees the plan and nothing of the earlier verdict; a blanked line keeps its place, so a `file:line`
    of the plan fits the author's file. Trailing blank lines go: the text renders the same before `[review]` stands
    and after, so a stamp opens no hunk of its own. A file without `[plan]` gives nothing: a review file appearing
    changes no copy (R41.3).
    """
    if not unit.data.is_file():
        return None
    try:
        with unit.data.open(encoding="utf-8", newline="") as file:
            text = file.read().replace("\r\n", "\n")  # line ends alone are no change of the text
    except (OSError, UnicodeDecodeError):
        return None
    try:
        if "plan" not in tomllib.loads(text):
            return None
    except ValueError:
        return None
    lines = text.split("\n")
    span = toml.table_span(text, "review")
    if span is not None:
        lines[span[0] : span[1]] = [""] * (span[1] - span[0])
    if "review" in tomllib.loads("\n".join(lines)):  # an inline or a scattered table the scan does not cover
        raise schema.RecordError(f"{unit.data.name}: [review] is not one table as `stamp` writes it; restore it")
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def _run_row(row: RunNote) -> dict[str, Any]:
    return {
        "id": row.id,
        **({"mode": row.mode} if row.mode else {}),
        "engine": row.engine,
        "model": row.model,
        **({"effort": row.effort} if row.effort else {}),
    }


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
