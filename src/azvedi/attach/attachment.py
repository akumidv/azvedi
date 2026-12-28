"""Everything `azvedi` keeps in a consuming project, planned as one: what differs and what `verify` reports."""

from __future__ import annotations

import dataclasses
from pathlib import Path

from azvedi.attach import agents, hooks, record, skills
from azvedi.checks import rules
from azvedi.contract import study, units


@dataclasses.dataclass(frozen=True)
class Attachment:
    """The plans of the settings files, the stubs, the block, the record and the entry file.

    No record when the block is broken. `entry`: a `CLAUDE.md` is to be written, only when attaching.
    """

    settings: list[hooks.Settings]
    stubs: list[skills.Target]
    block: agents.Block
    record: record.Record | None
    entry: bool = False


def plan(root: Path, contract: study.Contract, *, attaching: bool = False) -> Attachment:
    """Compare the project with what it should hold; write nothing.

    `attaching`: a missing block is to be appended, so the record lists it too.
    """
    settings = hooks.plan(root, contract)
    stubs = skills.plan(root, contract.providers)
    block = agents.plan(root, contract)
    if block.state == agents.BROKEN:
        return Attachment(settings, stubs, block, None)
    files = {target.name: target.text for target in stubs if target.state != skills.STALE}
    if block.state != agents.MISSING or attaching:
        files[agents.NAME] = block.block
    entry = attaching and agents.needs_entry(root, contract)
    return Attachment(settings, stubs, block, record.plan(root, files), entry)


def drift(found: Attachment) -> tuple[list[str], int, int]:
    """Return the lines of what differs, how many files were checked and how many of them differ."""
    states = [(target.name, target.state, "") for target in found.stubs]
    states.append((agents.NAME, found.block.state, found.block.reason if found.block.state == agents.BROKEN else ""))
    if found.record is not None:
        states.append((record.FILE_NAME, found.record.state, ""))
    differing = [
        f"{state:<7} {name}" + (f": {reason}" if reason else "")
        for name, state, reason in states
        if state != skills.CLEAN
    ]
    return [*hooks.check(found.settings), *differing], len(states), len(differing)


def problems(root: Path, contract: study.Contract) -> list[str]:
    """Return what `verify` reports, one line each: the drift, rule files that are not there, the entry file."""
    lines = drift(plan(root, contract))[0]
    rows = dataclasses.asdict(contract.attach_rules)
    for row, listed in rows.items():
        for name in listed:
            path = root / name
            if not path.is_file():
                lines.append(f"missing {name}: [attach.rules].{row} names it")
            elif not path.resolve().is_relative_to(root.resolve()):
                lines.append(f"outside {name}: [attach.rules].{row} names it, and it leaves the project")
    lines += [str(finding) for finding in rules.problems(root, contract, units.discover(root, contract))]
    if entry := agents.entry_problem(root, contract):
        lines.append(entry)
    return lines
