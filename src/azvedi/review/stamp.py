"""Stamping a unit: the only code that writes `verified`."""

from __future__ import annotations

import dataclasses
import re
import tomllib
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import schema, skeleton, study, units
from azvedi.review import chain, driver, gate, records, toml
from azvedi.status import declared, derived, digest


class RefusedError(Exception):
    """The stamp gate or a restamp said no; `reasons` name every condition that failed."""

    def __init__(self, reasons: Sequence[str]) -> None:
        super().__init__("\n".join(reasons))
        self.reasons = tuple(reasons)


def stamp(run_id: str, root: Path, contract: study.Contract, today: str) -> units.Unit:
    """Accept a review chain: write its `[review]` table and the article's status line; return the unit.

    The snapshot was written by the driver with the run; the stamp writes nothing into the run folder.
    """
    folder = derived.run_folder(root, contract, run_id)
    if not (folder / records.RUN).is_file():
        raise RefusedError([f"(1) {folder.relative_to(root)} has no {records.RUN}: the run was not made by the driver"])
    run = records.load_run(folder)
    found = units.discover(root, contract)
    unit = _unit(run.unit, found, contract)
    rests_on = digest.basis(unit.kind, contract)
    files = digest.covered(unit, found, rests_on)
    current = digest.digest(unit, found, rests_on)
    plan = skeleton.load(unit.data)
    answers = [path for path, _ in files if units.matches(path, contract.answers(unit.kind))]
    built = chain.build(root, contract, unit, folder)
    reasons = gate.refusals(built, plan, answers, current, gate.World(unit, root, contract))
    if built.runs and built.runs[0].run.basis != rests_on.id:
        reasons.append("(2) the digest settings in the contract changed since the review")
    if built.stamp is not None and built.stamp.basis.id != rests_on.id:
        reasons.append("(2) the digest settings in the contract changed since the stamp")
    if unit.kind == "unit" and plan is None:
        reasons.append("(5) the unit has no plan ([plan] in its data file), so its claims are not listed")
    if reasons:
        raise RefusedError(reasons)
    text = _article_with_line(unit, contract, f"{today} · {run.reviewer} · `{current[:12]}`")
    previous = _previous(unit)
    is_repeated = previous is not None and previous.run == run.id
    rejected, deferred = _numbered(*chain.kept(built, previous))
    accepted = records.ReviewFile(
        run=run.id,
        date=today,
        digest=current,
        basis=rests_on,
        covered=tuple(path for path, _ in files),
        rounds=previous.rounds if is_repeated else max(1, driver.earlier_rounds(unit, root, contract).number),
        method=run.method,
        checklist=run.checklist,
        independence=gate.independence(built),
        author_family=run.author_family,
        reviewer=records.Reviewer(
            run.reviewer, run.reviewer_family, run.reviewer_level, run.reviewer_model, run.reviewer_effort
        ),
        runs=_runs(built),
        evidence=_evidence(built, plan),
        rejected=rejected,
        deferred=deferred,
    )
    _write_review(unit.data, accepted)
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
    _write_review(unit.data, renewed)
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


def _runs(built: chain.Chain) -> tuple[records.RunNote, ...]:
    """The runs the stamp stands on, oldest first; a chain that starts with a stamp takes over that stamp's runs."""
    before: tuple[records.RunNote, ...] = ()
    if built.stamp is not None:
        old = built.stamp
        by = old.reviewer
        before = old.runs or (records.RunNote(old.run, "", by.engine, by.model, by.effort),)
    runs = [entry.run for entry in reversed(built.runs)]
    listed = {run.id for run in runs}
    return tuple(note for note in before if note.id not in listed) + tuple(
        records.RunNote(run.id, run.mode, run.reviewer, run.reviewer_model, run.reviewer_effort) for run in runs
    )


def _evidence(built: chain.Chain, plan: skeleton.Skeleton | None) -> tuple[records.EvidenceRow, ...]:
    """The accepted rows of the whole chain, each with the sha256 of the source the run that gave it served."""
    rows = []
    for row, giver in gate.chain_evidence(built, plan):
        place = (row.key, row.locator)
        if giver is not None:
            sha = (giver.span_sha.get(place) or giver.span_sha.get((row.key, records.WHOLE), "")) if row.key else ""
        else:
            kept = built.stamp.evidence if built.stamp else ()
            sha = next((old.sha256 for old in kept if (old.claim, old.key, old.locator) == (row.claim, *place)), "")
        rows.append(records.EvidenceRow(row.claim, row.evidence, row.key, row.locator, sha))
    return tuple(rows)


def _numbered(
    rejected: tuple[records.Remark, ...], deferred: tuple[records.Remark, ...]
) -> tuple[tuple[records.Remark, ...], tuple[records.Remark, ...]]:
    """One id in the file at most: a remark whose id is taken keeps the earlier one and gets the suffix -2, -3."""
    taken: set[str] = set()

    def fix(remark: records.Remark) -> records.Remark:
        base, number = remark.id, 2
        while remark.id in taken:
            remark = dataclasses.replace(remark, id=f"{base}-{number}")
            number += 1
        taken.add(remark.id)
        return remark

    return tuple(map(fix, rejected)), tuple(map(fix, deferred))


def _previous(unit: units.Unit) -> records.ReviewFile | None:
    """The `[review]` table to replace; a broken one stops the stamp, or its remarks would be lost in silence."""
    if not unit.data.is_file():
        return None
    try:
        return records.load_review(unit.data)
    except schema.RecordError as error:
        raise RefusedError([f"{error}; restore the file, or delete its [review] table to start anew"]) from error


def _write_review(path: Path, review: records.ReviewFile) -> None:
    """Replace the text of `[review]` and keep every other byte; refuse when the result differs elsewhere.

    The table is found by a string-aware scan, not by a line search: a line `[review]` may stand in a multi-line
    string. After building the new text, parse it and refuse when any other table differs from the old one.
    """
    text = ""
    if path.is_file():
        with path.open(encoding="utf-8", newline="") as file:
            text = file.read()
    try:
        old = tomllib.loads(text) if text.strip() else {}
    except ValueError as error:
        raise RefusedError([f"{path.name} is not valid TOML, a stamp would lose its tables: {error}"]) from error
    crlf = "\r\n" in text
    tail = "\r" if crlf else ""  # a line written by the tool takes the file's own line end
    lines = text.split("\n") if text else []
    fragment = [line + tail for line in toml.table_text("review", records.review_table(review))]
    span = toml.table_span(text, "review") if text else None
    if span is not None:
        lines[span[0] : span[1]] = fragment
    elif text:
        if lines[-1] == "":
            lines.pop()  # the file ends with a line end; the empty tail is no line
        else:
            lines[-1] += tail  # finish the last line
        lines += [tail, *fragment, ""]
    else:
        lines = ["# " + records.HEADING + tail, tail, *fragment, ""]
    if "schema" not in old:  # the field the article schema requires; a plain field, it stands before every table
        lines = _before_tables(lines, ["schema = 1" + tail])
    new_text = "\n".join(lines)
    try:
        new = tomllib.loads(new_text)
    except ValueError as error:
        raise RefusedError([f"the stamp broke {path.name}: {error}; the file is not written"]) from error
    kept_old = {key: value for key, value in old.items() if key != "review"}
    kept_new = {key: value for key, value in new.items() if key != "review"}
    if "schema" not in old and kept_new.pop("schema", None) == 1:
        pass  # the field the stamp guarantees
    if kept_new != kept_old:
        raise RefusedError([f"the stamp changed a table besides [review] of {path.name}; the file is not written"])
    _write(path, new_text)


def _before_tables(lines: list[str], added: list[str]) -> list[str]:
    """Insert `added` before the first table header of `lines`, or at the end when the file holds none."""
    for number, line in enumerate(lines):
        if toml.header_name(line) is not None:
            return [*lines[:number], *added, *lines[number:]]
    return [*lines, *added]


def _write(path: Path, text: str) -> None:
    """Replace the file in one step, so that an interrupted run leaves no half-written one."""
    draft = path.with_name(f".{path.name}.tmp")
    draft.write_text(text, encoding="utf-8", newline="")
    draft.replace(path)
