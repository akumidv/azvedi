"""Checks of one article: its status line, rubric parts and planned claims."""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Iterator, Mapping, Set
from pathlib import Path

from azvedi.checks import links
from azvedi.checks.finding import Finding
from azvedi.contract import markers, skeleton, study, units
from azvedi.sources import grammar, library
from azvedi.status import declared

REQUIRED_PARTS = ("outcome", "prerequisites", "explanation", "example", "self-check")
_CLAIM = re.compile(r"<!--\s*azvedi:claim\s+(.*?)\s*-->")
_SOURCED = ("E1", "E2", "E3", "E6")  # the evidence levels a claim must name a source key for


@dataclasses.dataclass(frozen=True)
class Scope:
    """Where an article is and what its names mean: the project root, the existing unit ids and the aliases."""

    root: Path
    known: Set[str]
    aliases: Mapping[str, str]


def status_line(text: str, file: str, contract: study.Contract) -> Iterator[Finding]:
    """Require exactly one status line with a declared word."""
    lines = declared.status_lines(text, contract)
    if len(lines) != 1:
        yield Finding(file, 0, f"{len(lines)} status lines, expected exactly one")
    elif declared.declared(text, contract) == declared.MALFORMED:
        words = "|".join(contract.status_words.values())
        yield Finding(file, lines[0].line, f"unknown status word, expected {words}")


def rubric(text: str, file: str, contract: study.Contract) -> Iterator[Finding]:
    """Require every rubric part, with content; a part counts as empty only when all its occurrences are."""
    occurrences = collections.defaultdict(list)
    for part in markers.parts(text, contract.markers):
        occurrences[part.marker].append(part)
    for name in REQUIRED_PARTS:
        if name not in occurrences:
            spelled = " or ".join(f"`{alias}`" for alias in contract.markers.get(name, ())[:2])
            yield Finding(
                file, 0, f"no marker.{name} part (written as {spelled or 'nothing: declare markers.' + name})"
            )
    for name, found in occurrences.items():
        if name != "status" and all(part.is_empty for part in found):
            yield Finding(file, found[0].line, f"the part {contract.markers[name][0]!r} (marker.{name}) is empty")


def brief(unit: units.Unit, plan: skeleton.Skeleton, text: str, scope: Scope) -> Iterator[Finding]:
    """Check the skeleton and that the article carries the claims it plans."""
    file = unit.article.relative_to(scope.root).as_posix()
    brief_file = f"{unit.id}/{units.BRIEF}"
    linked = links.linked_folders(unit.article, scope.root)
    for declared_id in plan.prerequisites:
        current = units.resolve(declared_id, scope.aliases)
        if current not in scope.known:
            yield Finding(brief_file, 0, f"prerequisite {declared_id!r} is not an existing unit (a gap)", is_note=True)
        elif current not in linked:
            yield Finding(file, 0, f"no link to the prerequisite {current!r} that {units.BRIEF} declares")
    yield from _executions(plan, brief_file)
    yield from _claims(plan, text, file, brief_file)
    yield from _sources(plan, text, brief_file)


def _executions(plan: skeleton.Skeleton, brief_file: str) -> Iterator[Finding]:
    for execution_id, count in collections.Counter(plan.executions).items():
        if count > 1:
            yield Finding(brief_file, 0, f"execution id {execution_id!r} is declared {count} times")
    for claim in plan.claims:
        if claim.execution and claim.execution not in plan.executions:
            yield Finding(brief_file, 0, f"claim {claim.id!r} names the unknown execution {claim.execution!r}")
        elif claim.planned_evidence == "E5" and not claim.execution:
            yield Finding(brief_file, 0, f"claim {claim.id!r} plans E5 but names no execution")
    computed = collections.Counter(claim.execution for claim in plan.claims if claim.planned_evidence == "E5")
    for execution_id, rows in plan.expected.items():
        if computed[execution_id] > len(rows):
            message = (
                f"execution {execution_id!r} backs {computed[execution_id]} E5 claims, but `expect` has {len(rows)}"
            )
            yield Finding(brief_file, 0, message, is_note=True)


def _claims(plan: skeleton.Skeleton, text: str, file: str, brief_file: str) -> Iterator[Finding]:
    planned = collections.Counter(claim.id for claim in plan.claims)
    for claim_id, count in planned.items():
        if count > 1:
            yield Finding(brief_file, 0, f"claim id {claim_id!r} is declared {count} times")
    for claim in plan.claims:
        for other in set(claim.depends_on) - set(planned):
            yield Finding(brief_file, 0, f"claim {claim.id!r} depends on the unknown claim {other!r}")
    placed = [(claim_id, number) for number, line in markers.prose_lines(text) for claim_id in _CLAIM.findall(line)]
    for claim_id, number in placed:
        if claim_id not in planned:
            yield Finding(file, number, f"claim {claim_id!r} is not planned in {units.BRIEF}")
    needed = {claim.id for claim in plan.claims if claim.outcome_required}
    for claim_id in needed - {claim_id for claim_id, _ in placed}:
        yield Finding(file, 0, f"planned claim {claim_id!r} has no <!-- azvedi:claim {claim_id} --> marker")


def _sources(plan: skeleton.Skeleton, text: str, brief_file: str) -> Iterator[Finding]:
    """Check that a claim names the source keys it rests on, and that the article cites each of them."""
    cited = {key.casefold() for _, key in library.citations(text)}
    unnamed = []
    for claim in plan.claims:
        for key in claim.sources:
            if not grammar.named(key) or grammar.malformed(key):
                yield Finding(brief_file, 0, f"claim {claim.id!r} names the malformed source key {key!r}")
            elif key.casefold() not in cited:
                yield Finding(
                    brief_file, 0, f"claim {claim.id!r} names the source key {key!r}, which the article does not cite"
                )
        if not claim.sources and claim.planned_evidence in _SOURCED:
            unnamed.append(claim.id)
    if unnamed:
        listed = ", ".join(map(repr, unnamed))
        yield Finding(brief_file, 0, f"claims {listed} planned at E1-E3 or E6 name no sources", is_note=True)
