"""The status a unit really has: its stamp compared with its text now."""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import schema, study, units
from azvedi.review import records
from azvedi.status import declared, digest

DRAFT, VERIFIED = "draft", "verified"
CHANGED, BASIS_CHANGED = "changed-after-review", "digest-basis-changed"
_POINTER = re.compile(r"`([0-9a-f]{12})`\s*·\s*`([A-Za-z0-9][A-Za-z0-9_-]*)`")
_KINDS = {"cross-family": "reviewed by an independent model", "same-family-clean": "reviewed in a new context"}


@dataclasses.dataclass(frozen=True)
class State:
    """A derived status; `note` explains it when the word alone does not.

    `reason`, `stamp` and `children` carry the same facts as typed fields for the JSON export; the text output
    prints only `note`.
    """

    status: str
    note: str = ""
    reason: str = ""
    stamp: records.Stamp | None = None
    children: tuple[int, int] | None = None


def states(
    chosen: Sequence[units.Unit], found: Sequence[units.Unit], root: Path, contract: study.Contract
) -> list[State]:
    """Derive the status of the chosen units; a section or theme also needs every unit under it verified."""
    own = {}
    children = collections.defaultdict(list)
    parents = {unit.article.parent: unit for unit in found if unit.kind != "unit"}
    for unit in found:
        for folder in unit.article.parent.parents:
            if folder in parents:
                children[parents[folder]].append(unit)
    for unit in {*chosen, *(child for parent in chosen for child in children[parent])}:
        own[unit] = _own(unit, found, root, contract)
    result = []
    for unit in chosen:
        state, below = own[unit], children[unit]
        verified = sum(own[child].status == VERIFIED for child in below)
        tally = (verified, len(below)) if below else None
        if state.status == VERIFIED and verified < len(below):
            state = State(DRAFT, f"own text accepted, children {verified}/{len(below)}", "children", state.stamp, tally)
        else:
            state = dataclasses.replace(state, children=tally)
        result.append(state)
    return result


def run_folder(root: Path, contract: study.Contract, run_id: str) -> Path:
    """Return the folder of a review run; the id is a plain name, never a path."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", run_id):
        raise ValueError(f"{run_id!r} is not a run id")
    return root / contract.runs / run_id


def stamp_of(unit: units.Unit, root: Path, contract: study.Contract) -> records.Stamp | None:
    """Follow the status line to the stamp; None when the line leads to none."""
    text = unit.article.read_text(encoding="utf-8")
    lines = declared.status_lines(text, contract)
    # The raw line, not the parsed part: a part has its letter case folded, and a run id keeps it.
    pointer = _POINTER.search(text.split("\n")[lines[0].line - 1]) if len(lines) == 1 else None
    if pointer is None:
        return None
    folder = run_folder(root, contract, pointer[2])
    if not (folder / records.STAMP).is_file():
        return None
    stamp = records.load_stamp(folder)
    if stamp.run != folder.name:
        raise schema.RecordError(
            f"{folder / records.STAMP} says run = {stamp.run!r}, but its folder is {folder.name!r}"
        )
    return stamp if stamp.digest.startswith(pointer[1]) else None


def _own(unit: units.Unit, found: Sequence[units.Unit], root: Path, contract: study.Contract) -> State:
    word = declared.declared(unit.article.read_text(encoding="utf-8"), contract)
    if word != VERIFIED:
        return State(word)
    stamp = stamp_of(unit, root, contract)
    if stamp is None:
        return State(DRAFT, "the line says verified, but no stamp stands behind it", "no-stamp")
    if digest.digest(unit, found, stamp.basis) != stamp.digest:
        return State(CHANGED, _accepted(stamp, root, contract), "edited", stamp)
    if digest.basis(unit.kind, contract).id != stamp.basis.id:
        return State(BASIS_CHANGED, "run `azvedi restamp --basis`", "basis", stamp)
    return State(VERIFIED, _accepted(stamp, root, contract), "", stamp)


def _accepted(stamp: records.Stamp, root: Path, contract: study.Contract) -> str:
    """The note of an accepted text: the run it came from and, in words, the kind of review behind it."""
    try:
        kind = _KINDS.get(records.load_run(run_folder(root, contract, stamp.run)).independence, "")
    except schema.RecordError:
        kind = "its run record cannot be read"
    return f"accepted in {stamp.run} · {kind}" if kind else f"accepted in {stamp.run}"
