"""The reader of Qwen Code logs: `chats/<session>.jsonl`, `chats/archive/` and `subagents/<session>/`.

Spend stands in two places that overlap: the `assistant` records with `usageMetadata`, and the telemetry events
`qwen-code.api_response`, which also cover calls that left no such record. Within a session the two are matched
by their token counts, so a call both name counts once; a call only one names counts too. The prompt count
holds the cached tokens and the answer count holds the thoughts.
"""

from __future__ import annotations

import collections
import dataclasses
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi.metrics import logs

_Usage = tuple[int, int, int]  # input, output, cached


@dataclasses.dataclass(frozen=True)
class _Call:
    """One answer as either place records it."""

    session: str
    model: str
    at: str
    usage: _Usage
    agent_id: str = ""
    agent: str = ""


def read(path: Path, since: str = "") -> logs.LogRead:
    """Read the requests made from the date `since` on (all without it)."""
    paths = [file for file in _files(path) if not file.name.endswith(".ledger.jsonl")]
    broken: collections.Counter[str] = collections.Counter()
    answers: dict[object, _Call] = {}
    events: dict[object, _Call] = {}
    for file in paths:
        if logs.modified_before(file, since):
            continue
        for record in logs.lines(file, ('"usageMetadata"', "qwen-code.api_response"), broken):
            if found := _answer(record):
                answers.setdefault(found[0], found[1])
            elif found := _event(record):
                events.setdefault(found[0], found[1])
    described = _described(paths, broken)
    requests = []
    for call in _merged(answers.values(), events.values()):
        if (since and call.at[:10] < since) or not any(call.usage):
            continue
        agent_type, description = described.get(call.agent_id, ("", ""))
        input_tokens, output, cached = call.usage
        requests.append(
            logs.Request(
                run=call.agent_id or call.session,
                session=call.session,
                model=call.model,
                at=call.at,
                input=input_tokens,
                output=output,
                cached=cached,
                kind="subagent" if call.agent_id or call.agent else "session",
                agent=agent_type or call.agent,
                description=description,
            )
        )
    return logs.LogRead(tuple(requests), broken["lines"])


def _files(path: Path) -> list[Path]:
    """The files of a log; a session file given by name brings the files of its subagents."""
    found = logs.files(path)
    if path.is_file() and "chats" in path.parts:
        project = Path(*path.parts[: path.parts.index("chats")])
        found += sorted((project / "subagents" / path.stem).glob("*.jsonl"))
    return found


def _answer(record: Mapping[str, Any]) -> tuple[object, _Call] | None:
    """The call of an `assistant` record, under its own id."""
    usage = record.get("usageMetadata")
    if record.get("type") != "assistant" or not isinstance(usage, dict):
        return None
    counts = tuple(
        logs.count(usage, name) for name in ("promptTokenCount", "candidatesTokenCount", "cachedContentTokenCount")
    )
    call = _Call(
        session=str(record.get("sessionId") or ""),
        model=str(record.get("model") or ""),
        at=str(record.get("timestamp") or ""),
        usage=counts,
        agent_id=str(record.get("agentId") or ""),
        agent=str(record.get("agentName") or ""),
    )
    return record.get("uuid") or (call.session, call.at, counts), call


def _event(record: Mapping[str, Any]) -> tuple[object, _Call] | None:
    """The call of a telemetry event, under its response id."""
    payload = record.get("systemPayload")
    event = payload.get("uiEvent") if isinstance(payload, dict) else None
    if not isinstance(event, dict) or event.get("event.name") != "qwen-code.api_response":
        return None
    counts = tuple(
        logs.count(event, name) for name in ("input_token_count", "output_token_count", "cached_content_token_count")
    )
    call = _Call(
        session=str(record.get("sessionId") or ""),
        model=str(event.get("model") or ""),
        at=str(record.get("timestamp") or ""),
        usage=counts,
        agent_id=str(event.get("subagent_id") or ""),
        agent=str(event.get("subagent_name") or ""),
    )
    return event.get("response_id") or (call.session, call.at, counts), call


def _merged(answers: Sequence[_Call], events: Sequence[_Call]) -> list[_Call]:
    """The answers, then the events no answer of their session matches; a matched event may name the subagent."""
    merged = list(answers)
    open_answers: dict[tuple[str, _Usage], list[int]] = collections.defaultdict(list)
    for index, call in enumerate(merged):
        open_answers[call.session, call.usage].append(index)
    for event in events:
        if not (matching := open_answers.get((event.session, event.usage))):
            merged.append(event)
            continue
        index = matching.pop(0)
        if not merged[index].agent_id:
            merged[index] = dataclasses.replace(merged[index], agent_id=event.agent_id, agent=event.agent)
    return merged


def _described(paths: Sequence[Path], broken: collections.Counter[str]) -> dict[str, tuple[str, str]]:
    """The type and the short description of each subagent, by its id, from the files beside the logs."""
    found = {}
    for file in paths:
        path = file.with_suffix(".meta.json")
        if "subagents" not in file.parts or not path.is_file():
            continue
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
            description = str(meta.get("description") or "")[: logs.DESCRIPTION_LIMIT]
            found[str(meta.get("agentId"))] = (str(meta.get("agentType") or ""), description)
        except (OSError, ValueError, AttributeError):
            broken["lines"] += 1
    return found
