"""The reader of Claude Code session logs: `<session>.jsonl` and `<session>/subagents/`.

One answer of a model is written on several lines under the same message id, and a continued or copied session
repeats it in another file: each id counts once, with the largest value of every field. A file given by name
brings the subagents of its session with it. A request's input is the uncached, the cache-read and the
cache-written tokens together.
"""

from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import Any

from azvedi.metrics import logs

_FIELDS = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")


def read(path: Path, since: str = "") -> logs.LogRead:
    """Read the requests made from the date `since` on (all without it)."""
    paths = logs.files(path)
    if path.is_file():
        paths += sorted(path.with_suffix("").rglob("*.jsonl"))
    broken: collections.Counter[str] = collections.Counter()
    seen: dict[str, tuple[Path, dict[str, Any], list[int]]] = {}
    # A copy of a request counts for the main session first, then for the file that sorts first.
    for file in sorted(paths, key=lambda one: ("subagents" in one.parts, one)):
        if logs.modified_before(file, since):
            continue
        for record in logs.lines(file, ('"usage"',), broken):
            message = record.get("message")
            if record.get("type") != "assistant" or not isinstance(message, dict) or not message.get("id"):
                continue
            tokens = [logs.count(message.get("usage"), name) for name in _FIELDS]
            if held := seen.get(message["id"]):
                held[2][:] = map(max, held[2], tokens)
            else:
                seen[message["id"]] = (file, record, tokens)
    told: dict[Path, tuple[str, str]] = {}
    requests = []
    for file, record, (plain, cached, written, output) in seen.values():
        at = str(record.get("timestamp") or "")
        if (since and at[:10] < since) or not plain + cached + written + output:
            continue
        is_subagent = "subagents" in file.parts
        if file not in told:
            told[file] = _meta(file, broken) if is_subagent else ("", "")
        session = file.parts[file.parts.index("subagents") - 1] if is_subagent else file.stem
        requests.append(
            logs.Request(
                run=file.stem,
                session=session,
                model=str(record["message"].get("model") or ""),
                at=at,
                input=plain + cached + written,
                cached=cached,
                cache_write=written,
                output=output,
                kind="subagent" if is_subagent else "session",
                agent=told[file][0],
                description=told[file][1],
            )
        )
    return logs.LogRead(tuple(requests), broken["lines"])


def _meta(file: Path, broken: collections.Counter[str]) -> tuple[str, str]:
    """The type and the short description of a subagent, from the file beside its log."""
    path = file.with_suffix(".meta.json")
    if not path.is_file():
        return "", ""
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))
        return str(meta.get("agentType") or ""), str(meta.get("description") or "")[: logs.DESCRIPTION_LIMIT]
    except (OSError, ValueError, AttributeError):
        broken["lines"] += 1
        return "", ""
