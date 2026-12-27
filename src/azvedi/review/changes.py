"""What changed between two texts of a unit: the snapshot, the hunks and the impact set (D-CHANGE-BASE, D06).

The snapshot is the normalised covered content a run reviewed, one JSON file so no tool takes the copy for material.
Hunks are the changed places over that normalised content; the impact set is what the change reaches: sections and
claims, closed over `depends_on`.
"""

from __future__ import annotations

import collections
import dataclasses
import difflib
import hashlib
import json
import re
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.checks import citations
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.review import records
from azvedi.sources import grammar
from azvedi.status import canonical, digest

_CLAIM = re.compile(r"<!--\s*azvedi:claim\s+(.*?)\s*-->")
_ALWAYS = ("outcome", "example", "self-check")  # the parts the impact set always holds


@dataclasses.dataclass(frozen=True)
class Side:
    """One text of a covered file: its normalised text, or the sha256 of a binary one."""

    text: str = ""
    sha256: str = ""

    @property
    def binary(self) -> bool:
        """Whether the file is binary; then `sha256` is what it is."""
        return bool(self.sha256)

    @property
    def shown(self) -> str:
        """The text a hunk shows; a binary file, its sha256."""
        return f"sha256 {self.sha256}" if self.binary else self.text

    @property
    def lines(self) -> list[str]:
        """Its lines; a binary file has none."""
        return [] if self.binary else self.text.split("\n")


@dataclasses.dataclass(frozen=True)
class Impact:
    """The sections and claims a change reaches."""

    sections: tuple[str, ...]
    claims: tuple[str, ...]


def snapshot(unit: units.Unit, files: Sequence[tuple[str, Path]], rests_on: digest.Basis) -> str:
    """Render the reviewed text: one JSON file, so that no tool takes the copy for study material.

    The data file stands under its own name with `[review]` blanked: the reviewer reads the plan and never the
    earlier verdict (R41.13).
    """
    copies = {}
    for path, file in files:
        raw = digest.content(file, unit, rests_on)
        is_text = canonical.text_of(raw) is not None
        copies[path] = {"text": raw.decode("utf-8")} if is_text else {"sha256": hashlib.sha256(raw).hexdigest()}
    plan = records.plan_text(unit)
    if plan is not None:
        copies[unit.data.name] = {"text": plan}
    return json.dumps(copies, ensure_ascii=False, indent=1) + "\n"


def sides_of_snapshot(text: str) -> dict[str, Side]:
    """Read a snapshot back into the sides it holds."""
    sides = {}
    for name, row in json.loads(text).items():
        sides[name] = Side(text=row["text"]) if "text" in row else Side(sha256=row["sha256"])
    return sides


def current_sides(files: Sequence[tuple[str, Path]], unit: units.Unit, rests_on: digest.Basis) -> dict[str, Side]:
    """The covered files as they are now, normalised as the digest sees them; the plan text as the author wrote it."""
    sides = {}
    for name, file in files:
        raw = file.read_bytes()
        if canonical.text_of(raw) is None:
            sides[name] = Side(sha256=hashlib.sha256(raw).hexdigest())
        else:
            sides[name] = Side(text=digest.content(file, unit, rests_on).decode("utf-8"))
    plan = records.plan_text(unit)
    if plan is not None:
        sides[unit.data.name] = Side(text=plan)
    return sides


def same_plan(base: Mapping[str, Side], now: Mapping[str, Side], name: str) -> bool:
    """Whether both sides hold a plan under `name` with the same values: comments and layout are no change (R41.13)."""
    if name not in base or name not in now:
        return False
    try:
        old, new = (tomllib.loads(side.text).get("plan") for side in (base[name], now[name]))
    except ValueError:
        return False
    return old is not None and old == new


def hunks(base: Mapping[str, Side], current: Mapping[str, Side]) -> tuple[records.Hunk, ...]:
    """The changed places of every covered file, as H1, H2, ... in order of file and place.

    Changes separated only by blank lines are one hunk; an added or a deleted file and a changed binary file are one
    hunk each, without the text of an added one (it is in the copy).
    """
    out: list[records.Hunk] = []
    names = list(current) + sorted(name for name in base if name not in current)
    for name in names:
        old, new = base.get(name), current.get(name)
        if old is None:
            out.append(records.Hunk(f"H{len(out) + 1}", name))
        elif new is None:
            out.append(records.Hunk(f"H{len(out) + 1}", name, "", old.shown))
        elif old != new:
            if old.binary or new.binary:
                out.append(records.Hunk(f"H{len(out) + 1}", name, "", old.shown, new.shown))
            else:
                old_titles, new_titles = _titles(name, old.lines), _titles(name, new.lines)
                for old_first, old_last, new_first, new_last in _spans(old.lines, new.lines):
                    before, after = old.lines[old_first:old_last], new.lines[new_first:new_last]
                    section = _first_title(after, new_titles[new_first:new_last]) or _first_title(
                        before, old_titles[old_first:old_last]
                    )
                    out.append(records.Hunk(f"H{len(out) + 1}", name, section, "\n".join(before), "\n".join(after)))
    return tuple(out)


def _spans(old: Sequence[str], new: Sequence[str]) -> list[tuple[int, int, int, int]]:
    """The changed line ranges, as (old start, old end, new start, new end), merged across blank lines only."""
    matcher = difflib.SequenceMatcher(None, list(old), list(new), autojunk=False)
    spans: list[tuple[int, int, int, int]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            if spans and not any(line.strip() for line in old[i1:i2]):
                spans[-1] = (spans[-1][0], i2, spans[-1][2], j2)
        else:
            spans.append((i1, i2, j1, j2))
    return spans


def _titles(name: str, lines: Sequence[str]) -> list[str]:
    """The heading each line stands under; empty before the first one and in a file that is not Markdown."""
    if not name.endswith(".md"):
        return [""] * len(lines)
    prose = {number for number, _ in markers.prose_lines("\n".join(lines))}  # a `#` in a code fence is no heading
    titles, title = [], ""
    for number, line in enumerate(lines, 1):
        if number in prose and (match := markers.HEADING.match(line)):
            title = match[2].strip()
        titles.append(title)
    return titles


def _first_title(lines: Sequence[str], titles: Sequence[str]) -> str:
    """The heading of the first line that is not blank."""
    return next((title for line, title in zip(lines, titles, strict=True) if line.strip()), "")


def _touched(base: Mapping[str, Side], now: Mapping[str, Side]) -> list[tuple[str, str]]:
    """Every (file, heading) with a changed line on either side, so that a renamed or a removed heading counts too."""
    out: dict[tuple[str, str], None] = {}
    for name in [*now, *(name for name in base if name not in now)]:
        old, new = base.get(name, Side()), now.get(name, Side())
        if old == new or old.binary or new.binary:
            continue
        old_titles, new_titles = _titles(name, old.lines), _titles(name, new.lines)
        for old_first, old_last, new_first, new_last in _spans(old.lines, new.lines):
            sides = ((old.lines, old_titles, old_first, old_last), (new.lines, new_titles, new_first, new_last))
            for lines, titles, first, last in sides:
                out |= {(name, titles[index]): None for index in range(first, last) if lines[index].strip()}
    return list(out)


@dataclasses.dataclass(frozen=True)
class Scope:
    """What a change is measured against: the contract, the plan, the sources and the article."""

    contract: study.Contract
    plan: skeleton.Skeleton | None
    copies: Mapping[str, str]
    base_sha: Mapping[str, str]
    base_keys: Mapping[str, set[str]]  # the source keys the evidence of a claim rests on so far
    article: str  # the name of its file
    data: str  # the name of the unit's data file, the `[plan]` of the base stands under it


def impact(base: Mapping[str, Side], now: Mapping[str, Side], scope: Scope) -> Impact:
    """The sections and claims the change reaches, closed over `depends_on`.

    A section is the part of the article under the nearest heading; the outcome, example and self-check parts are always
    in. The other files are named by their hunks: a heading of an answer file must not be seen before the attempt.
    """
    touched = _touched(base, now)
    article = now[scope.article]
    sections = [title or "before the first heading" for name, title in touched if name == scope.article]
    titles = _titles(scope.article, article.lines)
    parts = markers.parts(article.text, scope.contract.markers)
    sections += [titles[part.line - 1] for part in parts if part.marker in _ALWAYS]
    return Impact(tuple(dict.fromkeys(filter(None, sections))), tuple(sorted(_reached(set(touched), base, now, scope))))


def _reached(
    touched: set[tuple[str, str]], base: Mapping[str, Side], now: Mapping[str, Side], scope: Scope
) -> set[str]:
    """The claims the change reaches: by marker, by plan, by source, by code, and all they reach through depends_on."""
    if scope.plan is None:
        return set()
    plan = scope.plan
    before, after = _markers(base), _markers(now)
    claims = {claim for claim, places in after.items() if claim not in before or places & touched}
    claims |= {claim for claim, places in before.items() if places & touched}
    claims |= _plan_diff(plan, base.get(scope.data), scope.data)
    renewed = {key for key, sha in scope.copies.items() if scope.base_sha.get(key, sha) != sha}
    claims |= {claim.id for claim in plan.claims if renewed & {*claim.sources, *scope.base_keys.get(claim.id, set())}}
    others = {name for name in {*now, *base} if not name.endswith(".md") and name != scope.data}
    if any(base.get(name) != now.get(name) for name in others):  # the plan's own changes are compared above
        claims |= {claim.id for claim in plan.claims if claim.planned_evidence == "E5"}
    return _closure(claims, plan) & {claim.id for claim in plan.claims}


def _markers(sides: Mapping[str, Side]) -> dict[str, set[tuple[str, str]]]:
    """The places, as (file, heading), of the marker of every claim."""
    places: dict[str, set[tuple[str, str]]] = collections.defaultdict(set)
    for name, side in sides.items():
        titles = _titles(name, side.lines)
        for number, line in markers.prose_lines(side.text) if not side.binary else ():
            for claim_id in _CLAIM.findall(line):
                places[claim_id].add((name, titles[number - 1]))
    return places


def _plan_diff(plan: skeleton.Skeleton, base_plan: Side | None, name: str) -> set[str]:
    """The claims whose `[[plan.claim]]` or `[[plan.execution]]` record changed.

    All of them when the base plan cannot be read; a base whose plan was `brief.md`, a file no longer read, is one.
    """
    try:
        old = skeleton.parse(base_plan.text if base_plan else "", f"the earlier plan ({name})")
    except schema.RecordError:
        return {claim.id for claim in plan.claims}
    past = {claim.id: claim for claim in old.claims}
    changed = {claim.id for claim in plan.claims if past.get(claim.id) != claim}
    for execution in plan.commands:
        if (plan.commands[execution], plan.expected[execution]) != (
            old.commands.get(execution),
            old.expected.get(execution),
        ):
            changed |= {claim.id for claim in plan.claims if claim.execution == execution}
    return changed


def _closure(claims: set[str], plan: skeleton.Skeleton) -> set[str]:
    """Everything that reaches one of `claims` through `depends_on`, transitively."""
    reach: dict[str, set[str]] = collections.defaultdict(set)
    for claim in plan.claims:
        for parent in claim.depends_on:
            reach[parent].add(claim.id)
    out, queue = set(claims), list(claims)
    while queue:
        for child in reach[queue.pop()]:
            if child not in out:
                out.add(child)
                queue.append(child)
    return out


def self_check_parts(article: Side, contract: study.Contract) -> tuple[set[str], set[str]]:
    """The headings of the article's self-check part and the claim ids marked in that part."""
    headings: set[str] = set()
    claims: set[str] = set()
    prose = {number for number, _ in markers.prose_lines(article.text)}
    lines = article.lines
    for part in markers.parts(article.text, contract.markers):
        if part.marker != "self-check" or part.line > len(lines):
            continue
        end = min(part.line + len(part.text.split("\n")) - 1, len(lines))
        for number in range(part.line, end + 1):
            if number not in prose:
                continue
            line = lines[number - 1]
            if hit := markers.HEADING.match(line):
                headings.add(hit[2].strip())
            claims.update(_CLAIM.findall(line))
    return headings, claims


def self_check_untouched(
    hunks: Sequence[records.Hunk],
    impact_claims: Sequence[str],
    answers: Sequence[str],
    headings: set[str],
    claims: set[str],
) -> bool:
    """R24.16: whether the change touches neither an answer file, the self-check part, nor a claim marked in it.

    Without a self-check part to look at (its heading is gone or renamed) nothing shows that it is untouched.
    """
    if not headings or set(impact_claims) & claims:
        return False
    return not any(hunk.file in answers or hunk.section in headings for hunk in hunks)


def served_keys(
    scope: Scope, hunks: Sequence[records.Hunk], impact: Impact, now: Mapping[str, Side]
) -> tuple[str, ...]:
    """The source keys a change pack serves (R24.17); empty when the pack serves all of them.

    The sources of the impact claims, or for a claim without them the keys its evidence used in the chain; every
    key cited in a changed hunk or an impacted section; and, with a numbered list, the entries the changed text
    refers to. A required claim of the impact set with no known key at all takes the whole set with it.
    """
    plan = scope.plan
    if plan is None:
        return ()
    keys: set[str] = set()
    for claim in plan.claims:
        if claim.id not in impact.claims:
            continue
        if claim.sources:
            keys.update(claim.sources)
        else:
            keys.update(scope.base_keys.get(claim.id, set()))
        if claim.outcome_required and not (claim.sources or scope.base_keys.get(claim.id)):
            return ()  # a required claim must never lose its source
    article = now.get(scope.article, Side())
    chunks = [hunk.old for hunk in hunks]
    chunks += [hunk.new for hunk in hunks]
    chunks += [_impacted(article, scope.article, impact.sections)]
    for chunk in chunks:
        keys.update(grammar.BACKTICK.findall(chunk))
    if not article.binary:
        keys.update(citations.referenced(article.text, scope.contract, chunks))
    return tuple(keys)


def _impacted(article: Side, name: str, sections: Sequence[str]) -> str:
    """The article's text under the headings of the impact set."""
    if article.binary:
        return ""
    wanted = set(sections)
    titles = _titles(name, article.lines)
    return "\n".join(line for line, title in zip(article.lines, titles, strict=True) if title in wanted)


def changes_text(
    hunks: Sequence[records.Hunk],
    impact: Impact | None,
    previous: Sequence[records.PreviousRow],
    title: str,
) -> str:
    """The body of changes.md, or of changes-answers.md: the hunks, the impact and the earlier findings."""
    lines = [f"# {title}", "", "## Changed places", ""]
    lines += _hunk_lines(hunks) or ["None.", ""]
    if impact is not None:
        lines += [
            "",
            "## Impact",
            "",
            f"- sections: {', '.join(impact.sections) or 'none'}",
            f"- claims: {', '.join(impact.claims) or 'none'}",
        ]
    lines += ["", "## Earlier findings", ""]
    lines += _previous_lines(previous) or ["None.", ""]
    return "\n".join(lines).rstrip("\n") + "\n"


def _hunk_lines(hunks: Sequence[records.Hunk]) -> list[str]:
    out: list[str] = []
    for hunk in hunks:
        out.append(f"**{hunk.id}** — {hunk.file}" + (f', under "{hunk.section}"' if hunk.section else ""))
        out.append("")
        if hunk.old or hunk.new:
            out += _side_lines("before", hunk.old) + _side_lines("after", hunk.new)
        else:
            out.append("an added file; read it in the copy")
        out.append("")
    return out


def _side_lines(what: str, text: str) -> list[str]:
    if not text:
        return [f"{what}: (none)"]
    return [f"{what}:", *(f"    {line}" for line in text.split("\n"))]


def _previous_lines(rows: Sequence[records.PreviousRow]) -> list[str]:
    out: list[str] = []
    for row in rows:
        note = row.finding
        out.append(
            f"**{row.id}** ({row.run or 'the data file'}, {note.severity}, "
            f"blocking {str(note.blocking).lower()}, {note.place})"
        )
        out.append(f"    {note.text}")
        if note.decision:
            out.append(f"    decision: {note.decision}" + (f" — {note.reason}" if note.reason else ""))
        out.append("")
    return out
