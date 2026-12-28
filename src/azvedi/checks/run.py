"""Run every check on the units under the given paths."""

from __future__ import annotations

import collections
import dataclasses
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.checks import articles, citations, executions, library_keys, links, rules
from azvedi.checks.finding import Finding
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.review import records

BRIEF = "brief.md"  # R41.12: the one place that still names the old file, to tell its fate


@dataclasses.dataclass(frozen=True)
class Looked:
    """What a check read, for the summary's second line (R13.17)."""

    claims: int = 0
    links: int = 0
    keys: int = 0
    run: int = 0
    declared: int = 0


@dataclasses.dataclass
class Tally:
    """What one check has counted so far, and the voice that announces each execution; `say` None: none runs."""

    counts: collections.Counter[str] = dataclasses.field(default_factory=collections.Counter)
    say: Callable[[str], None] | None = None


@dataclasses.dataclass(frozen=True)
class Report:
    """The findings and what was looked at."""

    findings: tuple[Finding, ...]
    checked: int
    without_plan: int
    looked: Looked

    @property
    def errors(self) -> int:
        """The number of findings that fail the check."""
        return sum(not finding.is_note for finding in self.findings)


def select(found: Sequence[units.Unit], paths: Sequence[str]) -> list[units.Unit]:
    """Keep the units at or under the given ids; a path that matches nothing is an error."""
    if not paths:
        return list(found)
    chosen = []
    for path in map(units.unit_id, paths):
        matching = [unit for unit in found if unit.id == path or unit.id.startswith(f"{path}/")]
        if not matching:
            raise ValueError(f"no unit at or under {path!r}")
        chosen += [unit for unit in matching if unit not in chosen]
    return chosen


def run(
    root: Path,
    contract: study.Contract,
    paths: Sequence[str] = (),
    environ: Mapping[str, str] | None = None,
    say: Callable[[str], None] | None = None,
) -> Report:
    """Check the contract and the selected units; `environ` says where this machine's library is.

    With `say`, every declared execution of the chosen units runs once each, announced through it.
    """
    found = units.discover(root, contract)
    chosen = select(found, paths)
    known = {unit.id for unit in found if unit.kind == "unit"}
    findings = [Finding(study.FILE_NAME, 0, problem) for problem in markers.collisions(contract.markers)]
    findings += [
        Finding(study.FILE_NAME, 0, f"markers.{name} is not declared and no {contract.language} catalogue has it")
        for name in ("status", *articles.REQUIRED_PARTS)
        if name not in contract.markers
    ]
    findings += [
        Finding(study.FILE_NAME, 0, f"engine {engine.name} lacks {' and '.join(missing)}", is_note=True)
        for engine in contract.engines
        if (missing := [word for word, value in (("level", engine.level), ("model", engine.model)) if not value])
    ]
    findings += list(rules.problems(root, contract, found))  # R45.2: once per check, not once per unit
    scope = articles.Scope(root, known, contract.aliases)
    tally = Tally(say=say)
    for unit in chosen:
        findings += _unit_findings(contract, unit, scope, tally, os.environ if environ is None else environ)
    legacy = [unit for unit in chosen if unit.kind == "unit" and not _has_plan(unit)]
    if contract.legacy_units:
        listed = _legacy_units(root, contract)
        findings += [
            Finding(
                unit.id,
                0,
                f"a new unit needs a plan ([plan] in its data file), and it is not listed in {contract.legacy_units}",
            )
            for unit in legacy
            if unit.id not in listed
        ]
    if paths and not contract.rubric_for_all:
        findings += [Finding(unit.id, 0, "no plan, so the rubric was not checked", is_note=True) for unit in legacy]
    articles_read = {unit.article.relative_to(root).as_posix(): unit.article for unit in chosen}
    findings += library_keys.findings(articles_read, os.environ if environ is None else environ, tally.counts)
    return Report(tuple(sorted(set(findings))), len(chosen), len(legacy), Looked(**tally.counts))


def _has_plan(unit: units.Unit) -> bool:
    """Whether the unit's data file holds a readable `[plan]`; a broken file has none, and `check` reports it."""
    try:
        return skeleton.load(unit.data) is not None
    except schema.RecordError:
        return False


def _legacy_units(root: Path, contract: study.Contract) -> set[str]:
    path = root / contract.legacy_units
    if not path.is_file():
        raise schema.RecordError(f"check.legacy_units names {contract.legacy_units}, which does not exist")
    lines = path.read_text(encoding="utf-8").splitlines()
    return {units.resolve(line, contract.aliases) for line in lines if line.strip() and not line.startswith("#")}


def _unit_findings(
    contract: study.Contract,
    unit: units.Unit,
    scope: articles.Scope,
    tally: Tally,
    environ: Mapping[str, str],
) -> Iterator[Finding]:
    root = scope.root
    text = unit.article.read_text(encoding="utf-8")
    file = unit.article.relative_to(root).as_posix()
    data_file = unit.data.relative_to(root).as_posix()
    yield from articles.status_line(text, file, contract)
    findings, plan = _plan_of(unit, data_file)
    yield from findings
    yield from _leftover_brief(unit, root, data_file, plan)
    if plan is not None:  # of any kind of unit, so that a review of a section stops here too
        yield from articles.unfilled(plan, data_file)
    pages = [unit.article]
    if unit.kind == "unit":
        pages = sorted(unit.article.parent.rglob("*.md"))
        yield from articles.length(text, file, contract)
        if plan is not None or contract.rubric_for_all:
            yield from articles.rubric(text, file, contract)
        if plan is not None:
            tally.counts["claims"] += len(plan.claims)
            tally.counts["declared"] += len(plan.executions)
            yield from articles.plan(unit, plan, text, scope)
            yield from articles.evidence(plan, data_file)
            yield from articles.copies(text, file, root, contract, environ)
            yield from citations.findings(unit, plan, text, contract, scope.root)
            if tally.say is not None:
                yield from executions.run_all(root, unit, plan, tally.say, tally.counts)
    for page in pages:
        yield from links.broken_links(page, root, tally.counts)


def _plan_of(unit: units.Unit, data_file: str) -> tuple[list[Finding], skeleton.Skeleton | None]:
    """The findings on the unit's data file and the plan it holds; an invalid file is an error and holds none."""
    if not unit.data.is_file():
        return [], None
    try:
        records.load_review(unit.data)  # not valid TOML is an error even when the file holds no [review]
    except schema.RecordError as error:
        return [Finding(data_file, 0, str(error))], None
    try:
        return [], skeleton.load(unit.data)
    except schema.RecordError as error:
        return [Finding(data_file, 0, str(error))], None


def _leftover_brief(unit: units.Unit, root: Path, data_file: str, plan: skeleton.Skeleton | None) -> list[Finding]:
    """R41.12: the old file is noted or refused, never taken silently for no plan."""
    brief = unit.article.parent / BRIEF
    if not brief.is_file():
        return []
    brief_file = brief.relative_to(root).as_posix()
    if plan is not None:
        return [
            Finding(brief_file, 0, f"{BRIEF} is no longer read: the plan stands in [plan] of {data_file}", is_note=True)
        ]
    return [Finding(brief_file, 0, f"{BRIEF} is no longer read: move its plan into [plan] of {data_file}")]
