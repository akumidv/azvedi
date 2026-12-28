"""The printed forms of a plan: text for the learner in the material language, and one JSON document."""

from __future__ import annotations

import dataclasses
import itertools
import json
from collections.abc import Mapping, Sequence

from azvedi.contract import study
from azvedi.plan import author, by_date, revision
from azvedi.plan import study as study_plan

SHOWN = 3  # names listed before a count
LISTED = 20  # blocked targets and blockers listed in text before "see --json"


def words(language: str) -> dict[str, str]:
    """The strings of plan output: the English ones, replaced by those of the language's catalogue where it has them."""
    return {**study.catalogue("en")["plan"], **study.catalogue(language).get("plan", {})}


def study_text(
    plan: study_plan.Plan,
    states: Mapping[str, str],
    titles: Mapping[str, str],
    said: Mapping[str, str],
    unknown_ids: Sequence[str] = (),
) -> str:
    """Return the study plan as lines: steps, then everything the learner should know about them."""
    lines = [_heading("study", plan.track, said)]
    lines.append(said["counts"].format(steps=len(plan.steps), targets=len(plan.targets), blocked=len(plan.blocked)))
    for number, step in enumerate(plan.steps, 1):
        others = [target for target in step.targets if target != step.unit]
        why = [said["target"]] if step.unit in step.targets else []
        if others:
            is_shared = len(others) > 1 and len(set(plan.targets) - set(step.targets) - {step.unit}) == 0
            why.append(said["needed_by_all"] if is_shared else said["needed_by"].format(names=_first(others, said)))
        if study_plan.STUDIED in step.flags:
            why.append(said["studied"])
        head = _unit_line(number, step.unit, states, titles, said)
        lines.append(f"{head}  [{'; '.join(why)}]")
    lines += _blocked_lines(plan, said)
    lines += _circle_lines(plan.circles, said)
    if plan.route_conflicts:
        lines += ["", said["conflicts"]]
        lines += [f"  {said['conflict'].format(**dataclasses.asdict(conflict))}" for conflict in plan.route_conflicts]
    if plan.route_gaps:
        lines += ["", said["route_gaps"].format(names=", ".join(plan.route_gaps))]
    if plan.proposals:
        lines += ["", said["proposals"]]
        for proposal in plan.proposals:
            lines.append(f"  {said['proposal'].format(unit=proposal.unit, needs=proposal.needs)}")
            lines.append(f"    {_change(proposal, said)}")
    unknown = sum(study_plan.UNKNOWN in step.flags for step in plan.steps)
    unreviewed = sum(study_plan.UNREVIEWED in step.flags for step in plan.steps)
    lines += ["", said["unknown"].format(count=unknown), said["unreviewed"].format(count=unreviewed)]
    if plan.notes:
        lines.append(said["notes"].format(count=len(plan.notes)))
    lines += _unknown_id_lines(unknown_ids, said)
    return "\n".join(lines)


def author_text(plan: author.Plan, titles: Mapping[str, str], said: Mapping[str, str]) -> str:
    """Return the author plan as lines."""
    lines = [_heading("author", plan.track, said)]
    lines.append(said["rows"].format(rows=len(plan.rows), targets=len(plan.targets)))
    for number, row in enumerate(plan.rows, 1):
        title = titles.get(row.unit, "")
        line = f"{number:>4}. {said[f'state_{row.what}']}  {row.unit}" + (f" \N{EM DASH} {title}" if title else "")
        line += f"  [{said['unblocks'].format(count=len(row.targets))}"
        if row.named_by:
            line += f"; {said['named_by'].format(names=_names(row.named_by, said))}"
        lines.append(line + "]")
    lines += _circle_lines(plan.circles, said)
    return "\n".join(lines)


def study_json(
    plan: study_plan.Plan,
    states: Mapping[str, str],
    titles: Mapping[str, str],
    unknown_ids: Sequence[str] = (),
) -> str:
    """Return the study plan as one JSON document."""
    document = {
        "schema": 1,
        "plan": "study",
        "track": dataclasses.asdict(plan.track),
        "verified_only": plan.verified_only,
        "targets": plan.targets,
        "steps": [
            {
                "number": number,
                "unit": step.unit,
                "title": titles.get(step.unit, ""),
                "state": states[step.unit],
                "targets": step.targets,
                "flags": step.flags,
            }
            for number, step in enumerate(plan.steps, 1)
        ],
        "blocked": [
            {"target": blocked.target, "paths": [{"kind": kind, "path": path} for kind, path in blocked.paths]}
            for blocked in plan.blocked
        ],
        "blockers": [dataclasses.asdict(blocker) for blocker in plan.blockers],
        "circles": [dataclasses.asdict(circle) for circle in plan.circles],
        "route_conflicts": [dataclasses.asdict(conflict) for conflict in plan.route_conflicts],
        "route_gaps": plan.route_gaps,
        "proposals": [
            {
                **dataclasses.asdict(proposal),
                "moved": [{"unit": unit, "from": old, "to": new} for unit, old, new in proposal.moved],
            }
            for proposal in plan.proposals
        ],
        "unknown_prerequisites": [step.unit for step in plan.steps if study_plan.UNKNOWN in step.flags],
        "unreviewed_ordering": [step.unit for step in plan.steps if study_plan.UNREVIEWED in step.flags],
        "notes": [dataclasses.asdict(note) for note in plan.notes],
        **({"unknown_state_ids": unknown_ids} if unknown_ids else {}),
    }
    return json.dumps(document, ensure_ascii=False, indent=2)


def revision_text(
    plan: revision.Plan, states: Mapping[str, str], titles: Mapping[str, str], said: Mapping[str, str]
) -> str:
    """Return the revision plan as lines; when nothing is due, one line that gives the nearest date."""
    if not plan.due:
        nearest = said["nearest"].format(date=plan.nearest) if plan.nearest else said["no_later_date"]
        lines = [f"{said['nothing_due'].format(date=plan.date)} {nearest}"]
        return "\n".join(lines + _revision_notes(plan, said))
    lines = [f"{_heading('revision', plan.track, said)}, {plan.date}"]
    lines.append(said["due_count"].format(count=len(plan.due)))
    for number, row in enumerate(plan.due[:LISTED], 1):
        facts = [said["box"].format(box=row.entry.box), said["due"].format(date=row.due, days=row.overdue)]
        if row.demonstrated:
            facts.append(said["demonstrated"])
        lines.append(f"{_unit_line(number, row.unit, states, titles, said)}  [{'; '.join(facts)}]")
    lines += _rest(len(plan.due), said)
    later = said["later"].format(count=plan.later)
    if plan.nearest:
        later += f" {said['nearest'].format(date=plan.nearest)}"
    lines += ["", later, said["undated"].format(count=plan.undated)]
    lines.append(said["not_studied"].format(count=plan.not_studied))
    return "\n".join(lines + _revision_notes(plan, said))


def revision_json(plan: revision.Plan, states: Mapping[str, str], titles: Mapping[str, str]) -> str:
    """Return the revision plan as one JSON document."""
    document = {
        "schema": 1,
        "plan": "revision",
        "date": plan.date.isoformat(),
        "track": dataclasses.asdict(plan.track),
        "due": [
            {
                "number": number,
                "unit": row.unit,
                "title": titles.get(row.unit, ""),
                "state": states[row.unit],
                "learner_status": row.entry.status,
                "box": row.entry.box,
                "due": row.due.isoformat(),
                "days_overdue": row.overdue,
                "demonstrated": row.demonstrated,
            }
            for number, row in enumerate(plan.due, 1)
        ],
        "later": {"count": plan.later, "nearest": plan.nearest.isoformat() if plan.nearest else None},
        "studied_without_date": plan.undated,
        "not_studied": plan.not_studied,
        "targets_without_units": plan.targets_without_units,
        "unknown_state_ids": plan.unknown,
    }
    return json.dumps(document, ensure_ascii=False, indent=2)


def author_json(plan: author.Plan, titles: Mapping[str, str]) -> str:
    """Return the author plan as one JSON document."""
    document = {
        "schema": 1,
        "plan": "author",
        "track": dataclasses.asdict(plan.track),
        "targets": plan.targets,
        "rows": [
            {
                "number": number,
                "unit": row.unit,
                "title": titles.get(row.unit, ""),
                "what": row.what,
                "unblocks": len(row.targets),
                "targets": row.targets,
                "named_by": row.named_by,
            }
            for number, row in enumerate(plan.rows, 1)
        ],
        "circles": [dataclasses.asdict(circle) for circle in plan.circles],
    }
    return json.dumps(document, ensure_ascii=False, indent=2)


def by_date_text(plan: by_date.Plan, titles: Mapping[str, str], said: Mapping[str, str]) -> str:
    """Return the by-date plan as lines: the result, the weeks, then what is left out and what is uncertain."""
    budget = plan.budget
    lines = [f"{_heading('by_date', plan.track, said)}, {budget.date}"]
    lines.append(_result_line(plan, said))
    if not plan.with_state:
        lines.append(said["no_state"])
    lines += ["", *_week_lines(plan.weeks, titles, said)]
    if any(item.added_for for week in plan.weeks for item in week.items):
        lines.append(said["ahead_note"])
    if plan.unpaid_revisions:
        lines.append(said["unpaid"].format(count=plan.unpaid_revisions))
    if plan.uncovered:
        lines += ["", said["uncovered"]]
        for row in plan.uncovered[:LISTED]:
            path = f" ({' -> '.join(row.path)})" if row.path else ""
            lines.append(f"  {row.target}: {said[f'reason_{row.reason}']}{path}")
        lines += _rest(len(plan.uncovered), said)
    if plan.chain.units:
        lines += ["", said["chain"]]
        lines += [f"  {number}. {unit}" for number, unit in enumerate(plan.chain.units[:LISTED], 1)]
        lines += _rest(len(plan.chain.units), said)
        lines.append(
            said["chain_weeks"].format(
                weeks=f"{plan.chain.minutes / budget.weekly_minutes:.1f}" if budget.weekly_minutes else "-",
                left=f"{(budget.deadline - budget.date).days / 7:.1f}",
                unknown=plan.chain.unknown,
            )
        )
    lines.append("")
    if plan.unknown_effort:
        lines.append(said["unknown_effort"].format(count=len(plan.unknown_effort)))
        lines += [f"  {unit}" for unit in plan.unknown_effort[:LISTED]]
        lines += _rest(len(plan.unknown_effort), said)
    if budget.revision_minutes is None:
        lines.append(said["unknown_revision"])
    if plan.lower_bound:
        lines.append(said["lower_bound"])
    lines.append(said["on_default"].format(count=plan.on_default))
    lines.append(said["assumption"])
    lines.append(said["practice"].format(count=len(plan.practice)))
    return "\n".join(lines + _unknown_id_lines(plan.unknown_ids, said))


def _result_line(plan: by_date.Plan, said: Mapping[str, str]) -> str:
    """Say whether the plan fits; a plan short of written material only is not short of hours."""
    missing = sum(row.reason == by_date.MATERIAL for row in plan.uncovered)
    if plan.fits:
        key = "by_date_fits"
    elif missing == len(plan.uncovered) and not plan.unpaid_revisions:
        key = "by_date_unwritten"
    else:
        key = "by_date_short"
    return said[key].format(
        deadline=plan.budget.deadline,
        covered=len(plan.covered),
        targets=len(plan.targets),
        missing=missing,
        needed=_hours(plan.needed_study + plan.needed_revision),
        available=_hours(plan.available),
    )


def by_date_json(plan: by_date.Plan, titles: Mapping[str, str]) -> str:
    """Return the by-date plan as one JSON document."""
    budget = plan.budget
    document = {
        "schema": 1,
        "plan": "by-date",
        "track": dataclasses.asdict(plan.track),
        "date": budget.date.isoformat(),
        "by": budget.deadline.isoformat(),
        "weekly_minutes": budget.weekly_minutes,
        "effort": {"study": budget.study_minutes, "revision": budget.revision_minutes},
        "learner_state": plan.with_state,
        "fits": plan.fits,
        "available_minutes": plan.available,
        "needed_minutes": {"study": plan.needed_study, "revision": plan.needed_revision},
        "lower_bound": plan.lower_bound,
        "targets": plan.targets,
        "covered": plan.covered,
        "uncovered": [dataclasses.asdict(row) for row in plan.uncovered],
        "weeks": [
            {
                "number": number,
                "start": week.start.isoformat(),
                "end": week.end.isoformat(),
                "available_minutes": week.available,
                "used_minutes": week.used,
                "units": [{**dataclasses.asdict(item), "title": titles.get(item.unit, "")} for item in week.items],
                "revisions": week.revisions,
            }
            for number, week in enumerate(plan.weeks, 1)
        ],
        "unpaid_revisions": plan.unpaid_revisions,
        "longest_chain": dataclasses.asdict(plan.chain),
        "unknown_effort": plan.unknown_effort,
        "units_on_default_time": plan.on_default,
        "practice_units": plan.practice,
        "unknown_state_ids": plan.unknown_ids,
    }
    return json.dumps(document, ensure_ascii=False, indent=2)


def _hours(minutes: int) -> str:
    return f"{minutes / 60:.1f}"


def _week_lines(weeks: Sequence[by_date.Week], titles: Mapping[str, str], said: Mapping[str, str]) -> list[str]:
    """One block per week; neighbouring weeks with nothing in them share one line."""
    lines = []
    numbered = enumerate(weeks, 1)
    for is_quiet, group in itertools.groupby(numbered, key=lambda pair: not (pair[1].items or pair[1].revisions)):
        rows = list(group)
        if is_quiet:
            (first, begun), (last, ended) = rows[0], rows[-1]
            key = "quiet_week" if first == last else "quiet_weeks"
            lines.append(said[key].format(number=first, first=first, last=last, start=begun.start, end=ended.end))
            continue
        for number, week in rows:
            lines.append(
                said["week"].format(
                    number=number,
                    start=week.start,
                    end=week.end,
                    used=week.used,
                    available=week.available,
                    revisions=week.revisions,
                )
            )
            lines += [f"    {_item_line(item, titles, said)}" for item in week.items[:LISTED]]
            lines += _rest(len(week.items), said)
    return lines


def _item_line(item: by_date.Item, titles: Mapping[str, str], said: Mapping[str, str]) -> str:
    title = titles.get(item.unit, "")
    name = item.unit + (f" \N{EM DASH} {title}" if title else "")
    time = said["minutes_unknown"] if item.minutes is None else said["minutes"].format(minutes=item.minutes)
    marks = [said[mark] for mark, held in (("continued", item.continued), ("ahead", item.added_for)) if held]
    return ", ".join((f"{name}: {time}", *marks))


def _first(names: Sequence[str], said: Mapping[str, str]) -> str:
    """The first name and how many more there are: a step's line stays short."""
    return " ".join((names[0], *([said["more"].format(count=len(names) - 1)] if len(names) > 1 else [])))


def _heading(kind: str, track: study.Track, said: Mapping[str, str]) -> str:
    if track.id:
        chosen = said["track"].format(id=track.id)
    elif track.targets:
        chosen = said["outcomes"].format(names=", ".join(track.targets))
    else:
        chosen = said["every_unit"]
    conditions = [f"{said[name]} {value}" for name in ("goal", "role", "branch") if (value := getattr(track, name))]
    return f"{said[f'{kind}_plan']}: {chosen} ({', '.join(conditions)})"


def _unit_line(
    number: int, unit: str, states: Mapping[str, str], titles: Mapping[str, str], said: Mapping[str, str]
) -> str:
    title = titles.get(unit, "")
    return f"{number:>4}. {said[f'state_{states[unit]}']}  {unit}" + (f" \N{EM DASH} {title}" if title else "")


def _names(names: Sequence[str], said: Mapping[str, str]) -> str:
    listed = ", ".join(names[:SHOWN])
    rest = len(names) - SHOWN
    return f"{listed} {said['more'].format(count=rest)}" if rest > 0 else listed


def _unknown_id_lines(names: Sequence[str], said: Mapping[str, str]) -> list[str]:
    return [said["unknown_ids"].format(names=_names(names, said))] if names else []


def _revision_notes(plan: revision.Plan, said: Mapping[str, str]) -> list[str]:
    lines = []
    if plan.targets_without_units:
        lines.append(said["empty_targets"].format(names=_names(plan.targets_without_units, said)))
    return lines + _unknown_id_lines(plan.unknown, said)


def _rest(total: int, said: Mapping[str, str]) -> list[str]:
    return [f"  {said['in_json'].format(count=total - LISTED)}"] if total > LISTED else []


def _blocked_lines(plan: study_plan.Plan, said: Mapping[str, str]) -> list[str]:
    if not plan.blocked:
        return []
    lines = ["", said["blocked"]]
    for blocked in plan.blocked[:LISTED]:
        kind, path = blocked.paths[0]
        more = f" {said['more'].format(count=len(blocked.paths) - 1)}" if len(blocked.paths) > 1 else ""
        lines.append(f"  {blocked.target}: {' -> '.join(path)} ({said[f'blocker_{kind}']}){more}")
    lines += _rest(len(plan.blocked), said)
    lines.append(said["freeing"])
    for blocker in plan.blockers[:LISTED]:
        line = f"  {said[f'resolve_{blocker.kind}'].format(units=', '.join(blocker.units))}"
        if blocker.named_by:
            line += f" ({said['named_by'].format(names=_names(blocker.named_by, said))})"
        line += ": " + (
            said["frees"].format(names=_names(blocker.frees, said))
            if blocker.frees
            else said["frees_nothing"].format(count=len(blocker.blocks))
        )
        lines.append(line)
    lines += _rest(len(plan.blockers), said)
    return lines


def _circle_lines(circles: Sequence[study_plan.Circle], said: Mapping[str, str]) -> list[str]:
    if not circles:
        return []
    lines = ["", said["circles"]]
    for circle in circles:
        if circle.kind == "text":
            lines.append(f"  {said['circle_text'].format(names=_names(circle.units, said))}")
        else:
            lines.append(f"  {said['circle_required'].format(path=' -> '.join(circle.path))}")
    return lines


def _change(proposal: study_plan.Proposal, said: Mapping[str, str]) -> str:
    changes = []
    if proposal.added:
        changes.append(said["added"].format(names=_names(proposal.added, said)))
    if proposal.removed:
        changes.append(said["removed"].format(names=_names(proposal.removed, said)))
    if proposal.moved:
        moves = [said["move"].format(unit=unit, old=old, new=new) for unit, old, new in proposal.moved]
        changes.append(said["moved"].format(names=_names(moves, said)))
    return "; ".join(changes) or said["no_change"]
