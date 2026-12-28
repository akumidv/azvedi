"""Checks of one article: its status line, rubric parts and planned claims."""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Iterator, Mapping, Set
from pathlib import Path

from azvedi.checks import citations, links
from azvedi.checks.finding import Finding
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.graph import declarations
from azvedi.library import keys as book_keys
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


def length(text: str, file: str, contract: study.Contract) -> Iterator[Finding]:
    """One note when the article has more words than `check.max_words` allows before the cut should be looked at."""
    words = len(text.split())
    if contract.max_words is not None and words > contract.max_words:
        note = (
            f"{words} words, more than check.max_words = {contract.max_words}: "
            "look whether the section should be cut differently"
        )
        yield Finding(file, 0, note, is_note=True)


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


def plan(unit: units.Unit, plan: skeleton.Skeleton, text: str, scope: Scope) -> Iterator[Finding]:
    """Check the skeleton and that the article carries the claims it plans."""
    file = unit.article.relative_to(scope.root).as_posix()
    plan_file = unit.data.relative_to(scope.root).as_posix()
    linked = links.linked_folders(unit.article, scope.root)
    for declared_id in plan.prerequisites:
        current = units.resolve(declared_id, scope.aliases)
        if current not in scope.known:
            yield Finding(plan_file, 0, f"prerequisite {declared_id!r} is not an existing unit (a gap)", is_note=True)
        elif current not in linked:
            yield Finding(file, 0, f"no link to the prerequisite {current!r} that {plan_file} declares")
    for current in declarations.named_twice(plan, scope.aliases):
        yield Finding(plan_file, 0, f"prerequisite {current!r} is named twice in [plan]")
    yield from _executions(plan, plan_file)
    yield from _claims(plan, text, file, plan_file)
    yield from _sources(plan, text, plan_file)
    yield from _topics(plan, plan_file, scope)


def evidence(plan: skeleton.Skeleton, plan_file: str) -> Iterator[Finding]:
    """A required claim's planned evidence must fit its kind; E6, which the gate cannot accept yet, is a note."""
    for claim in plan.claims:
        if not claim.outcome_required:
            continue
        allowed = skeleton.ALLOWED[claim.kind]
        if claim.planned_evidence not in allowed:
            listed = ", ".join(allowed)
            yield Finding(
                plan_file,
                0,
                f"claim {claim.id!r} of kind {claim.kind!r} is planned at {claim.planned_evidence}, "
                f"which the kind does not allow: {listed}",
            )
        elif claim.planned_evidence == "E6":
            note = f"claim {claim.id!r} is planned at E6, which the gate cannot accept yet"
            yield Finding(plan_file, 0, note, is_note=True)


def unfilled(plan: skeleton.Skeleton, plan_file: str) -> Iterator[Finding]:
    """One error per expected number that is still to be taken from the program's output."""
    for execution_id, rows in plan.expected.items():
        for row in rows:
            if row.value is None:
                message = (
                    f"execution {execution_id!r}: label {row.label!r} has no value yet; "
                    "take it from the program's output"
                )
                yield Finding(plan_file, 0, message)


def copies(
    text: str, article: str, root: Path, contract: study.Contract, environ: Mapping[str, str]
) -> Iterator[Finding]:
    """One note per unit: the article cites source keys with no local copy, and a review would ask for them.

    With a numbered list the keys of its labelled entries need no copy, so a review does not ask for them either.
    `lib:` keys are left out on a machine without a library; a copy or a library that cannot be used is the note.
    """
    keys = [key for key in library.cited(text) if not grammar.malformed(key)]
    needed = citations.unlabelled(text, contract)
    if needed is not None:
        keys = [key for key in keys if key.casefold() in needed]
    try:
        if any(grammar.is_lib(key) for key in keys):  # a key the catalogue lacks is an error of its own
            shelf = book_keys.shelf(environ)
            keys = [key for key in keys if not grammar.is_lib(key) or (shelf and book_keys.lookup(shelf.listed, key))]
        copied = library.found(keys, root, contract, environ)
    except schema.RecordError as error:
        yield Finding(article, 0, f"a review would stop at the sources: {error}", is_note=True)
        return
    if missing := [key for key in keys if key not in copied]:
        note = f"a review will ask for local copies of {', '.join(missing)}: {contract.sources.manifest} has none"
        yield Finding(article, 0, note, is_note=True)


def _executions(plan: skeleton.Skeleton, plan_file: str) -> Iterator[Finding]:
    for execution_id, count in collections.Counter(plan.executions).items():
        if count > 1:
            yield Finding(plan_file, 0, f"execution id {execution_id!r} is declared {count} times")
    for claim in plan.claims:
        if claim.execution and claim.execution not in plan.executions:
            yield Finding(plan_file, 0, f"claim {claim.id!r} names the unknown execution {claim.execution!r}")
        elif claim.planned_evidence == "E5" and not claim.execution:
            yield Finding(plan_file, 0, f"claim {claim.id!r} plans E5 but names no execution")
    computed = collections.Counter(claim.execution for claim in plan.claims if claim.planned_evidence == "E5")
    for execution_id, rows in plan.expected.items():
        if computed[execution_id] > len(rows):
            message = (
                f"execution {execution_id!r} backs {computed[execution_id]} E5 claims, but `expect` has {len(rows)}"
            )
            yield Finding(plan_file, 0, message, is_note=True)


def _claims(plan: skeleton.Skeleton, text: str, file: str, plan_file: str) -> Iterator[Finding]:
    planned = collections.Counter(claim.id for claim in plan.claims)
    for claim_id, count in planned.items():
        if count > 1:
            yield Finding(plan_file, 0, f"claim id {claim_id!r} is declared {count} times")
    for claim in plan.claims:
        for other in set(claim.depends_on) - set(planned):
            yield Finding(plan_file, 0, f"claim {claim.id!r} depends on the unknown claim {other!r}")
    placed = [(claim_id, number) for number, line in markers.prose_lines(text) for claim_id in _CLAIM.findall(line)]
    for claim_id, number in placed:
        if claim_id not in planned:
            yield Finding(file, number, f"claim {claim_id!r} is not planned in {plan_file}")
    needed = {claim.id for claim in plan.claims if claim.outcome_required}
    for claim_id in needed - {claim_id for claim_id, _ in placed}:
        yield Finding(file, 0, f"planned claim {claim_id!r} has no <!-- azvedi:claim {claim_id} --> marker")
    if unstated := [claim.id for claim in plan.claims if not claim.statement]:
        listed = ", ".join(map(repr, unstated))
        yield Finding(plan_file, 0, f"claims {listed} have no statement", is_note=True)


def _sources(plan: skeleton.Skeleton, text: str, plan_file: str) -> Iterator[Finding]:
    """Check that a claim names the source keys it rests on, and that the article cites each of them."""
    cited = {key.casefold() for _, key in library.citations(text)}
    unnamed = []
    for claim in plan.claims:
        for key in claim.sources:
            if not grammar.named(key) or grammar.malformed(key):
                yield Finding(plan_file, 0, f"claim {claim.id!r} names the malformed source key {key!r}")
            elif key.casefold() not in cited:
                yield Finding(
                    plan_file, 0, f"claim {claim.id!r} names the source key {key!r}, which the article does not cite"
                )
        if not claim.sources and claim.planned_evidence in _SOURCED:
            unnamed.append(claim.id)
    if unnamed:
        listed = ", ".join(map(repr, unnamed))
        yield Finding(plan_file, 0, f"claims {listed} planned at E1-E3 or E6 name no sources", is_note=True)


def _topics(plan: skeleton.Skeleton, plan_file: str, scope: Scope) -> Iterator[Finding]:
    """Check the coverage map: every topic is carried as its `treat` says, and every claim belongs to a topic."""
    planned = dict.fromkeys(claim.id for claim in plan.claims)
    for topic in plan.topics:
        name = f"topic {topic.topic!r}"
        if topic.treat == "required" and not topic.claims:
            message = f"{name} is required but names no claim: name one in `claims`, or choose another `treat`"
            yield Finding(plan_file, 0, message)
        for claim_id in topic.claims:
            if claim_id not in planned:
                yield Finding(plan_file, 0, f"{name} names the unknown claim {claim_id!r}")
        if topic.treat == "elsewhere" and not topic.unit:
            yield Finding(plan_file, 0, f"{name} is treated elsewhere but names no `unit`")
        if topic.treat == "left-out" and not topic.why:
            yield Finding(plan_file, 0, f"{name} is left out but gives no `why`")
        if topic.unit and units.resolve(topic.unit, scope.aliases) not in scope.known:
            message = f"{name}: {topic.unit!r} is not an existing unit (a gap)"
            yield Finding(plan_file, 0, message, is_note=True)
    named = {claim_id for topic in plan.topics for claim_id in topic.claims}
    if plan.topics and (unnamed := [claim_id for claim_id in planned if claim_id not in named]):
        listed = ", ".join(map(repr, unnamed))
        yield Finding(plan_file, 0, f"claims {listed} are named by no topic", is_note=True)
