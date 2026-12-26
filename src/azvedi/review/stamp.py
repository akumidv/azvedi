"""Stamping a unit: the only code that writes `verified`."""

from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import re
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import schema, skeleton, study, units
from azvedi.review import gate, records
from azvedi.status import canonical, declared, derived, digest

SNAPSHOT = "snapshot.json"


class RefusedError(Exception):
    """The stamp gate or a restamp said no; `reasons` name every condition that failed."""

    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("\n".join(reasons))
        self.reasons = tuple(reasons)


def stamp(run_id: str, root: Path, contract: study.Contract, today: str) -> units.Unit:
    """Accept a review run: write its stamp, the snapshot and the article's status line; return the unit."""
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
    text = _article_with_line(unit, contract, f"{today} · {run.reviewer} · `{current[:12]}` · `{run.id}`")
    accepted = records.Stamp(
        run=run.id,
        date=today,
        digest=current,
        basis=rests_on,
        covered=tuple(path for path, _ in files),
        evidence=gate.accepted_evidence(result, plan),
    )
    _write(folder / SNAPSHOT, _snapshot(unit, files, rests_on))
    _write(folder / records.STAMP, records.stamp_text(accepted))
    _write(unit.article, text)
    return unit


def restamp_basis(unit_path: str, root: Path, contract: study.Contract) -> units.Unit:
    """Move a stamp to the contract's current digest settings when the text is still the accepted one."""
    found = units.discover(root, contract)
    unit = _unit(unit_path, found, contract)
    old = derived.stamp_of(unit, root, contract)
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
    folder = derived.run_folder(root, contract, old.run)
    line = f"{old.date} · {records.load_run(folder).reviewer} · `{moved[:12]}` · `{old.run}`"
    text = _article_with_line(unit, contract, line)
    renewed = dataclasses.replace(
        old, digest=moved, basis=rests_on, covered=tuple(path for path, _ in files), rebased_from=old.digest
    )
    _write(folder / records.STAMP, records.stamp_text(renewed))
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


def _matches(path: str, patterns: Sequence[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _write(path: Path, text: str) -> None:
    """Replace the file in one step, so that an interrupted run leaves no half-written one."""
    draft = path.with_name(f".{path.name}.tmp")
    draft.write_text(text, encoding="utf-8", newline="")
    draft.replace(path)
