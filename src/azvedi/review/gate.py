"""The one predicate that decides whether a review run may stamp a unit (ADR 0001 D04).

The numbers in the messages are the conditions of design §6. Corroborated evidence (E6), bound source versions and the
change modes come with later steps, and until then a run that needs them is refused.
"""

from __future__ import annotations

import fnmatch
from collections.abc import Iterator, Mapping, Sequence

from azvedi.contract import skeleton
from azvedi.review import records, rerun

STAMPING_MODES = ("full", "upgrade")
_SOURCED = ("E1", "E2", "E3")
ALLOWED: Mapping[str, tuple[str, ...]] = {
    "definition": (*_SOURCED, "E6"),
    "formula": (*_SOURCED, "E4"),
    "computed": ("E4", "E5"),
    "third-party-number": (*_SOURCED, "E5"),
    "product-behaviour": _SOURCED,
    "practice": (*_SOURCED, "E6"),
    "comparison": _SOURCED,
    "historical": _SOURCED,
    "inference": (*_SOURCED, "E4"),
}


def refusals(
    run: records.Run, result: records.Result, plan: skeleton.Skeleton | None, answers: Sequence[str], current: str
) -> list[str]:
    """List every condition the run does not meet; an empty list lets the stamp through.

    `plan` is None for a section or theme, `answers` are the unit's answer files, `current` is its digest now.
    """
    return [
        *_run(run, current),
        *_answers(run, answers),
        *_findings(result),
        *(_claims(run, result, plan) if plan else ()),
    ]


def accepted_evidence(result: records.Result, plan: skeleton.Skeleton | None) -> dict[str, tuple[str, ...]]:
    """Return the evidence each planned claim was accepted on."""
    planned = {claim.id for claim in plan.claims} if plan else set()
    rows = [row for row in result.sources if row.outcome == "supports" and row.claim in planned]
    return {row.claim: tuple(dict.fromkeys(other.id for other in rows if other.claim == row.claim)) for row in rows}


def _run(run: records.Run, current: str) -> Iterator[str]:
    if run.mode not in STAMPING_MODES:
        yield f"(1) a `{run.mode}` run cannot stamp; expected {' or '.join(STAMPING_MODES)}"
    if run.digest != current:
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


def _answers(run: records.Run, answers: Sequence[str]) -> Iterator[str]:
    for path in run.copied:
        if any(fnmatch.fnmatchcase(path, answer) for answer in answers):
            yield f"(9) the answer file {path} was in the review copy"
    if answers and not run.has_attempt_before_reveal:
        yield "(9) no attempt of the reviewer at the self-check is recorded before the answer was shown"


def _findings(result: records.Result) -> Iterator[str]:
    for finding in result.findings:
        disposition = result.dispositions.get(finding.id)
        if finding.is_blocking:
            yield f"(6) the blocking finding {finding.id!r} is open at this text; fix it and review again"
        elif not finding.is_major:
            continue
        elif disposition is None:
            yield f"(6) the major finding {finding.id!r} has no disposition"
        elif disposition.by not in ("verifier", "human"):
            yield f"(6) the disposition of {finding.id!r} was written by the {disposition.by}, not by the triage"
        elif disposition.decision == "fixed":
            yield f"(6) {finding.id!r} is marked fixed, but this is the text it was found in; review the fixed text"


def _claims(run: records.Run, result: records.Result, plan: skeleton.Skeleton) -> Iterator[str]:
    if not result.inventory_complete:
        yield "(5) the reviewer did not confirm that the list of claims is complete"
    for claim in plan.claims:
        rows = [row for row in result.sources if row.claim == claim.id]
        if any(row.outcome == "contradicts" for row in rows):
            yield f"(5) a source contradicts the claim {claim.id!r}"
        elif claim.outcome_required:
            reasons = [_row_refusal(row, claim, run) for row in rows]
            if all(reasons):
                yield f"(5) the claim {claim.id!r} is not supported: {'; '.join(reasons) or 'no evidence row'}"
        if claim.planned_evidence == "E5":
            yield from _rerun(run, plan, claim)


def _row_refusal(row: records.SourceRow, claim: skeleton.Claim, run: records.Run) -> str:
    """Return why the row does not count, or an empty string when it does."""
    if row.outcome != "supports":
        return f"{row.id} is `{row.outcome}`"
    if row.evidence not in ALLOWED[claim.kind]:
        return f"{row.evidence} is not enough for a claim of kind `{claim.kind}`"
    if row.evidence == "E6":
        return "agreement of several sources (E6) cannot be accepted yet"
    if row.evidence in _SOURCED and run.spans.isdisjoint({(row.key, row.locator), (row.key, records.WHOLE)}):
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
