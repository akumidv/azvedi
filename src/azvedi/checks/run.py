"""Run every check on the units under the given paths."""

from __future__ import annotations

import collections
import dataclasses
import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.checks import articles, citations, executions, library_keys, links
from azvedi.checks.finding import Finding
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.review import records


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
    without_brief: int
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
    scope = articles.Scope(root, known, contract.aliases)
    tally = Tally(say=say)
    for unit in chosen:
        findings += _unit_findings(contract, unit, scope, tally, os.environ if environ is None else environ)
    legacy = [unit for unit in chosen if unit.kind == "unit" and not unit.brief.is_file()]
    if contract.legacy_units:
        listed = _legacy_units(root, contract)
        findings += [
            Finding(unit.id, 0, f"a new unit needs a {units.BRIEF} (it is not listed in {contract.legacy_units})")
            for unit in legacy
            if unit.id not in listed
        ]
    if paths and not contract.rubric_for_all:
        findings += [Finding(unit.id, 0, "no brief.md, so the rubric was not checked", is_note=True) for unit in legacy]
    articles_read = {unit.article.relative_to(root).as_posix(): unit.article for unit in chosen}
    findings += library_keys.findings(articles_read, os.environ if environ is None else environ, tally.counts)
    return Report(tuple(sorted(set(findings))), len(chosen), len(legacy), Looked(**tally.counts))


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
    yield from articles.status_line(text, file, contract)
    if unit.data.is_file():
        try:
            records.load_review(unit.data)
        except schema.RecordError as error:
            yield Finding(unit.data.relative_to(root).as_posix(), 0, str(error))
    pages = [unit.article]
    if unit.kind == "unit":
        pages = sorted(unit.article.parent.rglob("*.md"))
        has_brief = unit.brief.is_file()
        if has_brief or contract.rubric_for_all:
            yield from articles.rubric(text, file, contract)
        if has_brief:
            brief_file = f"{unit.id}/{units.BRIEF}"
            try:
                plan = skeleton.load(unit.brief)
            except schema.RecordError as error:
                yield Finding(brief_file, 0, str(error))
                plan = None
            if plan is not None:
                tally.counts["claims"] += len(plan.claims)
                tally.counts["declared"] += len(plan.executions)
                yield from articles.brief(unit, plan, text, scope)
                yield from articles.evidence(plan, brief_file)
                yield from articles.copies(text, file, root, contract, environ)
                yield from citations.findings(unit, plan, text, contract, scope.root)
                if tally.say is not None:
                    yield from executions.run_all(root, unit, plan, tally.say, tally.counts)
    for page in pages:
        yield from links.broken_links(page, root, tally.counts)
