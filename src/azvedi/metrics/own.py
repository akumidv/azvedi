"""Spend as azvedi's own records hold it: the review runs and the record of `azvedi work`."""

from __future__ import annotations

import collections
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi import work_command
from azvedi.contract import schema, study, units
from azvedi.metrics import records
from azvedi.review import chain
from azvedi.review import records as review_records

_Group = tuple[str, str, str]  # engine, model, level


def runs(root: Path, contract: study.Contract) -> list[tuple[Path, review_records.Run]]:
    """Every run folder of the contract with its record, the runs of a unit oldest first."""
    found = []
    for path in (root / contract.runs).glob(f"*/{review_records.RUN}"):
        run = review_records.load_run(path.parent)
        unit = units.resolve(run.unit, contract.aliases)
        found.append((unit, chain.order(path.parent.name, chain.slug(unit)), path.parent, run))
    return [(folder, run) for _, _, folder, run in sorted(found, key=lambda row: row[:2])]


def review_spend(
    found: Sequence[tuple[Path, review_records.Run]], contract: study.Contract
) -> list[records.CostRecord]:
    """One record per run, engine and level; runs of older versions hold no time, so theirs have none."""
    spent = []
    for folder, run in found:
        models = {row["engine"]: row["model"] for row in run.replaced}
        models[run.reviewer] = run.reviewer_model
        for (engine, model, level), calls in _grouped(run.calls, models):
            spent.append(
                _record(
                    calls,
                    origin="review",
                    harness=engine,
                    run=folder.name,
                    kind="review",
                    at=run.at,
                    unit=units.resolve(run.unit, contract.aliases),
                    model=model,
                    level=level,
                )
            )
    return spent


def work_spend(root: Path) -> list[records.CostRecord]:
    """One record per line, engine and level of the record of `azvedi work`; empty when there is none."""
    path = root / work_command.RECORD
    if not path.is_file():
        return []
    spent = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise schema.RecordError(f"{path} cannot be read: {error}") from error
    for number, line in enumerate(text.split("\n"), 1):
        if line.strip():
            try:
                spent += _command_spend(json.loads(line), f"work-{number}")
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                raise schema.RecordError(f"{path}:{number} is not a record of `azvedi work`: {error!r}") from error
    return spent


def _command_spend(line: Mapping[str, Any], run: str) -> list[records.CostRecord]:
    models = {row["engine"]: row["model"] for row in line["replaced"]}
    models[line["engine"]] = line["model"]
    # Only a failed review writes a line of this kind; it counts as a run even when no engine answered.
    is_failed_review = line["kind"] == "review"
    groups = _grouped(line["calls"], models)
    if is_failed_review and not groups:
        groups = [((line["engine"], line["model"], ""), [])]
    spent = []
    for (engine, model, level), calls in groups:
        spent.append(
            _record(
                calls,
                origin="work",
                harness=engine,
                run=run,
                kind=line["kind"],
                at=line["time"],
                unit=line.get("unit", ""),
                outcome="failed" if is_failed_review else "",
                model=model,
                level=level,
                # the wall time is the whole command's: it stands once, with the engine that ended it
                seconds=line["seconds"] if engine == line["engine"] else None,
            )
        )
    return spent


def _grouped(
    calls: Sequence[Mapping[str, Any]], models: Mapping[str, str]
) -> list[tuple[_Group, list[Mapping[str, Any]]]]:
    groups: dict[_Group, list[Mapping[str, Any]]] = collections.defaultdict(list)
    for call in calls:
        engine = call.get("engine", "")
        groups[engine, models.get(engine, ""), call.get("level", "")].append(call)
    return sorted(groups.items())


def _record(calls: Sequence[Mapping[str, Any]], **fields: object) -> records.CostRecord:
    """Sum the calls; what none of them records stays absent."""
    cached = [call["cached"] for call in calls if "cached" in call]
    rejected = [call["rejected"] for call in calls if "rejected" in call]
    return records.CostRecord(
        input=sum(call["input"] for call in calls),
        output=sum(call["output"] for call in calls),
        cached=sum(cached) if cached else None,
        # without one call the spend is unknown: the zero is an estimate
        source="estimated" if not calls or any(call["source"] == "estimated" for call in calls) else "reported",
        escalation=", ".join(dict.fromkeys(call["escalation"] for call in calls if call.get("escalation"))),
        rejected=sum(rejected) if rejected else None,
        **fields,
    )
