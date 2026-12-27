"""The status of the chosen units as one JSON document (R39); the whole document is built before it is returned."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.review import records
from azvedi.status import declared, derived, digest


def document(
    root: Path,
    contract: study.Contract,
    chosen: Sequence[units.Unit],
    found: Sequence[units.Unit],
    states: Sequence[derived.State],
) -> str:
    """Return the status of the chosen units as one JSON document, in the order of the text output."""
    summary: dict[str, int] = {}
    for state in states:
        summary[state.status] = summary.get(state.status, 0) + 1
    entries = [_unit(root, contract, unit, state, found) for unit, state in zip(chosen, states, strict=True)]
    document = {"schema": 2, "units": entries, "summary": dict(sorted(summary.items()))}
    return json.dumps(document, ensure_ascii=False, indent=2)


def _unit(
    root: Path, contract: study.Contract, unit: units.Unit, state: derived.State, found: Sequence[units.Unit]
) -> dict[str, object]:
    """Return the JSON object of one unit; every key is present, null or empty when it has no value."""
    text = unit.article.read_text(encoding="utf-8")
    lines = declared.status_lines(text, contract)
    article = unit.article.relative_to(root).as_posix()
    try:
        has_plan = skeleton.load(unit.data) is not None
    except schema.RecordError:  # a broken data file has no readable plan; `check` reports it
        has_plan = False
    plan_path = unit.data.relative_to(root).as_posix() if has_plan else None
    covered = (
        (unit.article.parent / name).relative_to(root).as_posix()
        for name, _ in digest.covered(unit, found, digest.basis(unit.kind, contract))
    )
    children = None
    if state.children:
        verified, total = state.children
        children = {"verified": verified, "total": total}
    return {
        "id": unit.id,
        "kind": unit.kind,
        "title": _title(text),
        "article": article,
        "plan": plan_path,
        "files": sorted(path for path in covered if path != article),
        "state": state.status,
        "declared": declared.declared(text, contract),
        "reason": state.reason or None,
        "note": state.note,
        "line": text.split("\n")[lines[0].line - 1] if len(lines) == 1 else None,
        "children": children,
        "stamp": _stamp(root, contract, unit, state.stamp),
    }


def _title(text: str) -> str | None:
    """Return the first H1 outside code fences; None when the article has none."""
    for _, line in markers.prose_lines(text):
        if (match := markers.HEADING.match(line)) and len(match[1]) == 1:  # an H1 only
            return match[2].strip()
    return None


def _stamp(
    root: Path, contract: study.Contract, unit: units.Unit, stamp: records.ReviewFile | None
) -> dict[str, object] | None:
    """Return the stamp fields a reader shows, from the `[review]` table; None without a stamp.

    The report path is null when the run folder is gone: the table stands without it.
    """
    if stamp is None:
        return None
    folder = derived.run_folder(root, contract, stamp.run)
    report = folder / "report.md"
    reviewer = stamp.reviewer
    return {
        "run": stamp.run,
        "date": stamp.date,
        "reviewer": reviewer.engine,
        "reviewer_family": reviewer.family,
        "independence": stamp.independence,
        "level": reviewer.level,
        "model": reviewer.model,
        "effort": reviewer.effort or None,
        "review": unit.data.relative_to(root).as_posix(),
        "report": report.relative_to(root).as_posix() if report.is_file() else None,
    }
