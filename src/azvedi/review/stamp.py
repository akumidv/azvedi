"""Stamping a unit: the only code that writes `verified`."""

from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import re
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi.contract import schema, skeleton, study, units
from azvedi.review import driver, gate, records
from azvedi.status import canonical, declared, derived, digest

SNAPSHOT = "snapshot.json"


class RefusedError(Exception):
    """The stamp gate or a restamp said no; `reasons` name every condition that failed."""

    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("\n".join(reasons))
        self.reasons = tuple(reasons)


def stamp(run_id: str, root: Path, contract: study.Contract, today: str) -> units.Unit:
    """Accept a review run: write its `[review]` table, the snapshot and the article's status line; return the unit."""
    folder = derived.run_folder(root, contract, run_id)
    if not (folder / records.RUN).is_file():
        raise RefusedError([f"(1) {folder.relative_to(root)} has no {records.RUN}: the run was not made by the driver"])
    run, result = records.load_run(folder), records.load_result(folder)
    found = units.discover(root, contract)
    unit = _unit(run.unit, found, contract)
    rests_on = digest.basis(unit.kind, contract)
    files = digest.covered(unit, found, rests_on)
    current = digest.digest(unit, found, rests_on)
    plan = skeleton.load(unit.brief) if unit.brief.is_file() else None
    answers = [path for path, _ in files if _matches(path, contract.answers(unit.kind))]
    reasons = gate.refusals(run, result, plan, answers, current)
    if run.basis != rests_on.id:
        reasons.append("(2) the digest settings in the contract changed since the review")
    if unit.kind == "unit" and plan is None:
        reasons.append(f"(5) the unit has no {units.BRIEF}, so its claims are not listed")
    if reasons:
        raise RefusedError(reasons)
    text = _article_with_line(unit, contract, f"{today} · {run.reviewer} · `{current[:12]}`")
    others, previous = _other_tables(unit), _previous(unit)
    is_repeated = previous is not None and previous.run == run.id
    accepted = records.ReviewFile(
        run=run.id,
        date=today,
        digest=current,
        basis=rests_on,
        covered=tuple(path for path, _ in files),
        rounds=previous.rounds if is_repeated else max(1, driver.earlier_rounds(unit, root, contract)),
        method=run.method,
        checklist=run.checklist,
        independence=run.independence,
        author_family=run.author_family,
        reviewer=records.Reviewer(
            run.reviewer, run.reviewer_family, run.reviewer_level, run.reviewer_model, run.reviewer_effort
        ),
        evidence=_evidence(result, plan, run),
        rejected=_rejected(result),
        deferred=_deferred(result),
    )
    _write(folder / SNAPSHOT, _snapshot(unit, files, rests_on))
    _write(unit.data, records.article_text(_carried(previous, accepted), others))
    _write(unit.article, text)
    return unit


def restamp_basis(unit_path: str, root: Path, contract: study.Contract) -> units.Unit:
    """Move a stamp to the contract's current digest settings when the text is still the accepted one."""
    found = units.discover(root, contract)
    unit = _unit(unit_path, found, contract)
    old = derived.stamp_of(unit, contract)
    if old is None:
        raise RefusedError([f"{unit.id} has no stamp"])
    rests_on = digest.basis(unit.kind, contract)
    current = digest.digest(unit, found, old.basis)
    if current != old.digest:
        raise RefusedError([f"the text changed since the review: accepted {old.digest[:12]}, now {current[:12]}"])
    if rests_on.id == old.basis.id:
        raise RefusedError(["the digest settings did not change"])
    moved = digest.digest(unit, found, rests_on)
    files = digest.covered(unit, found, rests_on)
    line = f"{old.date} · {old.reviewer.engine} · `{moved[:12]}`"
    text = _article_with_line(unit, contract, line)
    renewed = dataclasses.replace(
        old, digest=moved, basis=rests_on, covered=tuple(path for path, _ in files), rebased_from=old.digest
    )
    _write(unit.data, records.article_text(renewed, _other_tables(unit)))
    _write(unit.article, text)
    return unit


def _unit(path: str, found: Sequence[units.Unit], contract: study.Contract) -> units.Unit:
    unit_id = units.resolve(path, contract.aliases)
    unit = next((unit for unit in found if unit.id == unit_id), None)
    if unit is None:
        raise schema.RecordError(f"no unit {unit_id!r}; if it moved, add its old id to aliases in {study.FILE_NAME}")
    return unit


def _article_with_line(unit: units.Unit, contract: study.Contract, details: str) -> str:
    """Return the article with its status line saying `verified`; everything else stays byte for byte."""
    with unit.article.open(encoding="utf-8", newline="") as file:
        text = file.read()
    found = declared.status_lines(text, contract)
    if len(found) != 1:
        raise RefusedError([f"{unit.article.name} has {len(found)} status lines, expected exactly one"])
    lines = text.split("\n")
    old = lines[found[0].line - 1]
    words = "|".join(re.escape(word) for word in contract.status_words.values())
    body = old.rstrip("\r")
    match = re.search(rf"(?<!\w)(?:{words})(?!\w)", body, re.IGNORECASE)
    if match is None:
        raise RefusedError([f"the status line of {unit.article.name} holds no declared status word: {body}"])
    lines[found[0].line - 1] = (
        f"{body[: match.start()]}{contract.status_words['verified']} — {details}{old[len(body) :]}"
    )
    return "\n".join(lines)


def _snapshot(unit: units.Unit, files: Sequence[tuple[str, Path]], rests_on: digest.Basis) -> str:
    """Render the accepted text: one JSON file, so that no tool takes the copy for study material."""
    copies = {}
    for path, file in files:
        raw = digest.content(file, unit, rests_on)
        is_text = canonical.text_of(raw) is not None
        copies[path] = {"text": raw.decode("utf-8")} if is_text else {"sha256": hashlib.sha256(raw).hexdigest()}
    return json.dumps(copies, ensure_ascii=False, indent=1) + "\n"


def _evidence(
    result: records.Result, plan: skeleton.Skeleton | None, run: records.Run
) -> tuple[records.EvidenceRow, ...]:
    rows = []
    for row in gate.accepted_evidence(result, plan):
        sha = ""
        if row.key:
            sha = run.span_sha.get((row.key, row.locator)) or run.span_sha.get((row.key, records.WHOLE), "")
        rows.append(records.EvidenceRow(row.claim, row.evidence, row.key, row.locator, sha))
    return tuple(rows)


def _rejected(result: records.Result) -> tuple[records.Remark, ...]:
    return tuple(
        records.Remark(
            finding.id, finding.severity, finding.place, finding.text, result.dispositions[finding.id].reason
        )
        for finding in result.findings
        if (disposition := result.dispositions.get(finding.id)) is not None and disposition.decision == "rejected"
    )


def _deferred(result: records.Result) -> tuple[records.Remark, ...]:
    return tuple(
        records.Remark(
            finding.id,
            finding.severity,
            finding.place,
            finding.text,
            result.dispositions[finding.id].reason if finding.id in result.dispositions else "",
        )
        for finding in result.findings
        if not ((disposition := result.dispositions.get(finding.id)) is not None and disposition.decision == "rejected")
    )


def _carried(previous: records.ReviewFile | None, accepted: records.ReviewFile) -> records.ReviewFile:
    """Keep the previous remarks; one made again counts once, as decided now; a repeated id gets the suffix -2, -3."""
    if previous is None:
        return accepted
    again = {(remark.place, remark.text) for remark in (*accepted.rejected, *accepted.deferred)}
    rejected, deferred = (
        [remark for remark in kept if (remark.place, remark.text) not in again]
        for kept in (previous.rejected, previous.deferred)
    )
    taken = {remark.id for remark in (*rejected, *deferred)}

    def numbered(remark: records.Remark) -> records.Remark:
        base = remark.id
        number = 2
        while remark.id in taken:
            remark = dataclasses.replace(remark, id=f"{base}-{number}")
            number += 1
        taken.add(remark.id)
        return remark

    return dataclasses.replace(
        accepted,
        rejected=(*rejected, *(numbered(remark) for remark in accepted.rejected)),
        deferred=(*deferred, *(numbered(remark) for remark in accepted.deferred)),
    )


def _previous(unit: units.Unit) -> records.ReviewFile | None:
    """The `[review]` table to replace; a broken one stops the stamp, or its remarks would be lost in silence."""
    if not unit.data.is_file():
        return None
    try:
        return records.load_review(unit.data)
    except schema.RecordError as error:
        raise RefusedError([f"{error}; restore the file, or delete its [review] table to start anew"]) from error


def _other_tables(unit: units.Unit) -> Mapping[str, Any]:
    """The tables of the data file besides `[review]` and `schema`; an unreadable file stops the stamp."""
    if not unit.data.is_file():
        return {}
    try:
        raw = tomllib.loads(unit.data.read_text(encoding="utf-8"))
    except ValueError as error:
        raise RefusedError([f"{unit.data.name} is not valid TOML, a stamp would lose its tables: {error}"]) from error
    return {key: value for key, value in raw.items() if key not in ("schema", "review")}


def _matches(path: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _write(path: Path, text: str) -> None:
    """Replace the file in one step, so that an interrupted run leaves no half-written one."""
    draft = path.with_name(f".{path.name}.tmp")
    draft.write_text(text, encoding="utf-8", newline="")
    draft.replace(path)
