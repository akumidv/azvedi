"""The one predicate that decides whether a review chain may stamp a unit (ADR 0001 D04).

The numbers in the messages are the conditions of design §6. Conditions 1, 3, 4, 9 and 10 hold for every run of the
chain; conditions 5 to 8 are judged on the chain as a whole — a claim takes its row from the latest run that has one,
and a claim in the impact set of a run takes no row from before that run. A chain of one run behaves as the single-run
rule. Corroborated evidence (E6) and the bound source versions come with later steps; until then a run that needs
them is refused.
"""

from __future__ import annotations

import fnmatch
from collections.abc import Iterator, Mapping, Sequence

from azvedi.contract import skeleton
from azvedi.review import chain, records, rerun

STAMPING_MODES = ("full", "change", "upgrade")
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
_LOWEST = {"cross-family": 1, "same-family-clean": 0}  # the lowest independence of the chain is the weakest kind


def refusals(built: chain.Chain, plan: skeleton.Skeleton | None, answers: Sequence[str], current: str) -> list[str]:
    """List every condition the chain does not meet; an empty list lets the stamp through.

    `plan` is None for a section or theme, `answers` are the unit's answer files, `current` is the reviewed digest now.
    """
    if built.broken:
        return [f"(2) the chain is broken: {built.broken}"]
    out: list[str] = []
    for index, entry in enumerate(built.runs):
        out += _run(entry.run, current, last=index == 0)
        out += _answers(entry.run, answers, last=index == 0)
        if entry.run.mode == "change":
            out += _change(entry.run, entry.result)
    if plan is not None:
        out += _claims(built, plan)
    out += _findings(built)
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


def _answers(run: records.Run, answers: Sequence[str], *, last: bool) -> Iterator[str]:
    for path in run.copied:
        if any(fnmatch.fnmatchcase(path, answer) for answer in answers):
            yield f"(9) the answer file {path} was in the review copy"
    # The driver asks for an attempt whenever the unit has an answer file: an earlier run without one had none to hide.
    if last and answers and not run.has_attempt_before_reveal:
        yield "(9) no attempt of the reviewer at the self-check is recorded before the answer was shown"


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
    if row.evidence not in ALLOWED[claim.kind]:
        return f"{row.evidence} is not enough for a claim of kind `{claim.kind}`"
    if row.evidence == "E6":
        return "agreement of several sources (E6) cannot be accepted yet"
    if run and row.evidence in _SOURCED and run.spans.isdisjoint({(row.key, row.locator), (row.key, records.WHOLE)}):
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


def _findings(built: chain.Chain) -> Iterator[str]:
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
