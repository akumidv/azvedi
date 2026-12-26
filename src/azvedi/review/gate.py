"""The one predicate that decides whether a review chain may stamp a unit (ADR 0001 D04).

The numbers in the messages are the conditions of design §6. Conditions 1, 3, 4, 9 and 10 hold for every run of the
chain; conditions 5 to 8 are judged on the chain as a whole — a claim takes its row from the latest run that has one,
and a claim in the impact set of a run takes no row from before that run. A chain of one run behaves as the single-run
rule. Corroborated evidence (E6) and the bound source versions come with later steps; until then a run that needs
them is refused.
"""

from __future__ import annotations

import dataclasses
import fnmatch
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.contract import skeleton, study, units
from azvedi.review import chain, changes, records, rerun
from azvedi.status import derived

STAMPING_MODES = ("full", "change", "upgrade")
_LOWEST = {"cross-family": 1, "same-family-clean": 0}  # the lowest independence of the chain is the weakest kind


@dataclasses.dataclass(frozen=True)
class World:
    """The unit, the project root and the contract a chain is judged in; the run folders live under `root`."""

    unit: units.Unit
    root: Path
    contract: study.Contract


def refusals(
    built: chain.Chain, plan: skeleton.Skeleton | None, answers: Sequence[str], current: str, world: World
) -> list[str]:
    """List every condition the chain does not meet; an empty list lets the stamp through.

    `plan` is None for a section or theme, `answers` are the unit's answer files, `current` is the reviewed digest now.
    """
    if built.broken:
        return [f"(2) the chain is broken: {built.broken}"]
    out: list[str] = []
    for index, entry in enumerate(built.runs):
        out += _run(entry.run, current, last=index == 0)
        out += _answers(entry, answers, last=index == 0, world=world)
        if entry.run.mode == "change":
            out += _change(entry.run, entry.result)
    if plan is not None:
        out += _claims(built, plan)
    out += _findings(built, world)
    return out


def independence(built: chain.Chain) -> str:
    """The lowest independence of the chain, the stamp at its start included."""
    kinds = [entry.run.independence for entry in built.runs]
    if built.stamp is not None:
        kinds.append(built.stamp.independence)
    return min(kinds, key=lambda kind: _LOWEST.get(kind, 0))


def chain_evidence(
    built: chain.Chain, plan: skeleton.Skeleton | None
) -> tuple[tuple[records.SourceRow, records.Run | None], ...]:
    """The supporting rows of the planned claims, each with the run that gave it, or None for the stamp's.

    They are the rows the gate judged, so nothing from before a run that reached the claim is recorded.
    """
    rows = []
    for claim in plan.claims if plan else ():
        giver, found = _rows_for(built, claim)
        run = giver.run if giver else None
        rows += [(row, run) for row in dict.fromkeys(found) if row.outcome == "supports"]
    return tuple(rows)


def _run(run: records.Run, current: str, *, last: bool) -> Iterator[str]:
    if run.mode not in STAMPING_MODES:
        yield f"(1) a `{run.mode}` run cannot stamp; expected {' or '.join(STAMPING_MODES)}"
    if last and run.digest != current:
        yield f"(2) the review saw digest {run.digest[:12]}, the text now has {current[:12]}"
    if run.reviewer_level == "worker":
        yield f"(3) the worker-level reviewer {run.reviewer!r} never stamps"
    elif run.reviewer_level != "verifier":
        yield f"(3) the reviewer {run.reviewer!r} has no level in the run record; a run without a level never stamps"
    is_same_family = run.author_family.casefold() == run.reviewer_family.casefold()
    if is_same_family and run.independence == "cross-family":
        yield f"(3) the run says cross-family, but author and reviewer are both {run.author_family!r}"
    if run.contaminated == "yes":
        yield "(3) the reviewer read files outside its copy"
    elif run.contaminated == "unknown" and (is_same_family or run.independence == "same-family-clean"):
        yield "(3) contaminated = unknown: a same-family review needs a log of what was read"
    if run.check_errors or run.check_findings:
        details = "; ".join(run.check_findings) or f"{run.check_errors} error(s)"
        yield f"(4) `azvedi check` failed at the reviewed text: {details}"


def _answers(entry: chain.ChainRun, answers: Sequence[str], *, last: bool, world: World) -> Iterator[str]:
    for path in entry.run.copied:
        if any(fnmatch.fnmatchcase(path, answer) for answer in answers):
            yield f"(9) the answer file {path} was in the review copy"
    # The driver asks for an attempt whenever the unit has an answer file: an earlier run without one had none to hide.
    if last and answers and not entry.run.has_attempt_before_reveal and not _skipped(entry, answers, world):
        yield "(9) no attempt of the reviewer at the self-check is recorded before the answer was shown"


def _skipped(entry: chain.ChainRun, answers: Sequence[str], world: World) -> bool:
    """R24.16: the run says the self-check was not solved again, and its recorded hunks and impact claims show why.

    The flag alone is trusted for nothing: the rule is computed again from the run's own record and snapshot.
    """
    run = entry.run
    if run.mode != "change" or run.solved_again:
        return False
    sides = _snapshot_of(entry.folder)
    if sides is None or world.unit.article.name not in sides:
        return False
    headings, claims = changes.self_check_parts(sides[world.unit.article.name], world.contract)
    return changes.self_check_untouched(run.hunks, run.impact_claims, answers, headings, claims)


def _snapshot_of(folder: Path) -> Mapping[str, changes.Side] | None:
    """The snapshot a run folder holds; None when it is gone or cannot be read."""
    try:
        return changes.sides_of_snapshot((folder / records.SNAPSHOT).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return None


def _change(run: records.Run, result: records.Result) -> Iterator[str]:
    """Condition 10: every tool-computed hunk has a disposition and the reviewer answered `impact_bounded = yes`."""
    if result.impact_bounded is not True:
        yield "(10) the change run did not answer that the impact is bounded; a `full` review is needed"
    answered = {row.id: row for row in result.hunk_rows}
    known = {hunk.id for hunk in run.hunks}
    for hunk in run.hunks:
        row = answered.get(hunk.id)
        if row is None:
            yield f"(10) the hunk {hunk.id} ({hunk.file}) has no disposition"
        elif row.outcome == "finding" and not row.finding:
            yield f"(10) the hunk {hunk.id} answers finding but names none"
    for row in result.hunk_rows:
        if row.id not in known:
            yield f"(10) the answer has an unknown hunk {row.id}"
    for row in result.previous_rows:
        if row.id not in {previous.id for previous in run.previous}:
            yield f"(10) the answer has an unknown earlier finding {row.id}"


def _claims(built: chain.Chain, plan: skeleton.Skeleton) -> Iterator[str]:
    top = built.runs[0]
    if not top.result.inventory_complete:
        yield "(5) the reviewer did not confirm that the list of claims is complete"
    for claim in plan.claims:
        giver, found = _rows_for(built, claim)
        if any(row.outcome == "contradicts" for row in found):
            yield f"(5) a source contradicts the claim {claim.id!r}"
        elif claim.outcome_required:
            reasons = [_row_refusal(row, claim, giver.run if giver else None) for row in found]
            if all(reasons):
                why = "; ".join(reasons) or (
                    f"the change that run {giver.run.id} reviewed reaches it, and the run has no row for it"
                    if giver
                    else "no evidence row"
                )
                yield f"(5) the claim {claim.id!r} is not supported: {why}"
        if claim.planned_evidence == "E5":
            yield from _rerun(top.run, plan, claim)


def _rows_for(built: chain.Chain, claim: skeleton.Claim) -> tuple[chain.ChainRun | None, list[records.SourceRow]]:
    """The claim's rows and their run: the latest one with a row, or the one whose change reached the claim.

    No run and rows mean the evidence of the stamp the chain starts with.
    """
    for entry in built.runs:
        found = [row for row in entry.result.sources if row.claim == claim.id]
        if found or claim.id in entry.run.impact_claims:
            return entry, found
    evidence = built.stamp.evidence if built.stamp else ()
    return None, [
        records.SourceRow(row.claim, row.evidence, row.key, row.locator, "supports")
        for row in evidence
        if row.claim == claim.id
    ]


def _row_refusal(row: records.SourceRow, claim: skeleton.Claim, run: records.Run | None) -> str:
    """Return why the row does not count, or an empty string when it does; `run` is None for a row of the stamp."""
    if row.outcome != "supports":
        return f"{row.id} is `{row.outcome}`"
    if row.evidence not in skeleton.ALLOWED[claim.kind]:
        return f"{row.evidence} is not enough for a claim of kind `{claim.kind}`"
    if row.evidence == "E6":
        return "agreement of several sources (E6) cannot be accepted yet"
    if (
        run
        and row.evidence in skeleton.SOURCED
        and run.spans.isdisjoint({(row.key, row.locator), (row.key, records.WHOLE)})
    ):
        return f"the reviewer was never given {row.id}"
    return ""


def _rerun(run: records.Run, plan: skeleton.Skeleton, claim: skeleton.Claim) -> Iterator[str]:
    repeated = next((row for row in run.reruns if row.execution == claim.execution), None)
    if repeated is None:
        yield f"(7) the code behind the claim {claim.id!r} was not rerun ({claim.execution or 'no execution named'})"
        return
    if repeated.exit_status:
        yield f"(7) the rerun {repeated.execution!r} ended with status {repeated.exit_status}"
    for expected in plan.expected.get(claim.execution, ()):
        got = repeated.values.get(expected.label)
        if got is None:
            yield f"(7) claim {claim.id!r}: the rerun printed no {expected.label!r}"
        elif not rerun.is_within(got, expected):
            yield f"(7) claim {claim.id!r}: {expected.label!r} is {got}, the article says {expected.value}"


def _findings(built: chain.Chain, world: World) -> Iterator[str]:
    for index, entry in enumerate(built.runs):
        for finding in entry.result.findings:
            if chain.settled(built.runs, index, finding):
                continue
            disposition = chain.latest(entry, built.runs[:index], finding)
            if finding.blocking:
                yield f"(6) the blocking finding {finding.id!r} of run {entry.run.id} is open; fix it and review again"
            elif finding.is_major:
                if disposition is None:
                    yield f"(6) the major finding {finding.id!r} has no disposition"
                elif disposition.by not in ("verifier", "human"):
                    yield (
                        f"(6) the disposition of {finding.id!r} was written by the {disposition.by}, not by the triage"
                    )
                elif disposition.decision == "fixed":
                    yield (
                        f"(6) {finding.id!r} is marked fixed in run {entry.run.id}, but no later run of the chain "
                        "answers that it is resolved or obsolete"
                    )
                elif disposition.decision == "deferred":
                    yield from _deferred(built, world, entry, finding, disposition)


def _deferred(
    built: chain.Chain,
    world: World,
    entry: chain.ChainRun,
    finding: records.ReviewFinding,
    disposition: records.Disposition,
) -> Iterator[str]:
    """R6.23: a major, not blocking finding may wait only from the last round on, on old text, and with a reason."""
    if not disposition.reason.strip():
        yield f"(6) the major finding {finding.id!r} is deferred without a reason: give the reason it stands on"
    made = entry.run.id
    round_number = _round_of(built, world, made)
    if round_number < world.contract.max_rounds:
        yield (
            f"(6) the major finding {finding.id!r} of run {made} is deferred before the last round "
            f"({round_number} of {world.contract.max_rounds}): fix it and review again"
        )
    if not _stood(built, world, entry, finding):
        yield (
            f"(6) the major finding {finding.id!r} is deferred on new text: the line {finding.place!r} of run "
            f"{made} did not stand in the text an earlier run reviewed"
        )


def _round_of(built: chain.Chain, world: World, run_id: str) -> int:
    """The round a run was made in: the unit's runs after the one the `[review]` table names, before this one."""
    unit_id = built.runs[0].run.unit
    current = chain.slug(unit_id)
    named = built.stamp.run if built.stamp is not None else ""
    target = chain.order(named, current) if named else None
    bound = chain.order(run_id, current)
    count = 0
    for record in (world.root / world.contract.runs).glob(f"*/{records.RUN}"):
        if chain.unit_of(record, world.contract) != unit_id:
            continue
        position = chain.order(record.parent.name, current)
        if (target is None or position > target) and position < bound:
            count += 1
    return count


def _stood(built: chain.Chain, world: World, entry: chain.ChainRun, finding: records.ReviewFinding) -> bool:
    """Whether the lines the finding names stood in a snapshot an earlier run read, spaces collapsed."""
    sides = _snapshot_of(entry.folder)
    named = _named(sides, finding.place) if sides is not None else None
    if not named:
        return False  # the place names no line of the run's snapshot, or the lines are blank
    name, _, _ = finding.place.rpartition(":")
    for earlier in _earlier(built, world, entry):
        text = earlier.get(name)
        if text is None or text.binary:
            continue
        stood = {" ".join(line.split()) for line in text.lines}
        if all(line in stood for line in named):
            return True
    return False


def _named(sides: Mapping[str, changes.Side], place: str) -> list[str] | None:
    """The lines `place` names in the snapshot, spaces collapsed; None when they cannot be read or are blank."""
    name, _, span = place.rpartition(":")
    start, _, end = span.partition("-")
    article = sides.get(name)
    if article is None or article.binary or not start.isdecimal() or (end and not end.isdecimal()):
        return None
    first = int(start)
    last = int(end) if end else first
    if first < 1 or last > len(article.lines):
        return None
    named = [" ".join(line.split()) for line in article.lines[first - 1 : last]]
    return named if all(named) else None  # a blank line does not count


def _earlier(built: chain.Chain, world: World, entry: chain.ChainRun) -> list[Mapping[str, changes.Side]]:
    """The snapshots of every earlier run of the unit, and of the run the stamp accepted below the chain."""
    unit_id = built.runs[0].run.unit
    current = chain.slug(unit_id)
    bound = chain.order(entry.run.id, current)
    folders = {
        record.parent
        for record in (world.root / world.contract.runs).glob(f"*/{records.RUN}")
        if chain.unit_of(record, world.contract) == unit_id and chain.order(record.parent.name, current) < bound
    }
    if built.stamp is not None:
        folders.add(derived.run_folder(world.root, world.contract, built.stamp.run))
    return [sides for folder in sorted(folders) if (sides := _snapshot_of(folder)) is not None]
