"""A conversation with an engine through its adapter command, shared by `review` and `work`."""

from __future__ import annotations

import dataclasses
import datetime
import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from azvedi.contract import schema, study

ENGINE_TIMEOUT = 3600
_OUT_OF_REACH = 75  # the exit status an adapter gives when the engine cannot be reached (R46)
_KEPT_OF_FAILURE = 1500  # characters of each end of what a failed engine said
_JSON_BLOCK = re.compile(r"```json[ \t]*\n(.*?)\n```", re.DOTALL)


class OutOfReachError(Exception):
    """The engine could not be reached: a reason to try the next engine of the list, not a failure of the task."""

    def __init__(self, name: str, model: str, reason: str, retry_at: datetime.datetime | None, calls: list) -> None:
        super().__init__(f"the engine {name} failed: {reason}")
        self.engine = name
        self.model = model
        self.reason = reason
        self.retry_at = retry_at
        self.calls = calls


@dataclasses.dataclass
class Session:
    """A conversation with the engine: every step continues the previous one.

    `work` is the scratch folder; the engine works in its `copy` folder.
    """

    engine: study.Engine
    work: Path
    id: str = ""
    calls: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    is_asked: bool = False  # the engine was called, whether or not it answered

    def ask(self, prompt: str) -> str:
        """Run one step through the adapter and return the engine's last message."""
        answer = self.work / f"answer-{len(self.calls) + 1}.md"
        request = {
            "prompt": prompt,
            "copy": str(self.work / "copy"),
            "answer": str(answer),
            "log": str(self.work / "engine.log"),
            "session": self.id,
            "model": self.engine.model,
            "effort": self.engine.effort,
        }
        self.is_asked = True
        reply, text = self._step(request, answer)
        self.id = reply["session"]
        usage = reply.get("usage")
        spent = usage or {"input": len(prompt) // 3, "output": answer.stat().st_size // 3}
        row = {"level": self.engine.level, "engine": self.engine.name, **spent}
        self.calls.append({**row, "source": "reported" if usage else "estimated"})
        return text

    def _step(self, request: Mapping[str, str], answer: Path) -> tuple[dict[str, Any], str]:
        """Call the adapter; every way it can fail is a failure of the engine, not of the answer's form.

        A missing program, a timeout and an exit status of 75 are out of reach instead (R46).
        """
        failed = f"the engine {self.engine.name} failed"
        try:
            done = subprocess.run(
                self.engine.command,
                input=json.dumps(request),
                capture_output=True,
                text=True,
                timeout=ENGINE_TIMEOUT,
                check=False,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired) as error:
            raise OutOfReachError(self.engine.name, self.engine.model, str(error), None, self.calls) from error
        except OSError as error:
            raise schema.RecordError(f"{failed}: {error}") from error
        if done.returncode == _OUT_OF_REACH:
            reason = _shortened(done.stderr.strip()) or "exit status 75 with no reason"
            raise OutOfReachError(self.engine.name, self.engine.model, reason, _retry_at(done.stdout), self.calls)
        if done.returncode or not answer.is_file():
            reason = _shortened(done.stderr.strip()) or "it wrote no answer"
            raise schema.RecordError(f"{failed}: {reason}")
        try:
            reply = json.loads(done.stdout)
            text = answer.read_text(encoding="utf-8")
        except (OSError, ValueError) as error:
            raise schema.RecordError(f"{failed}: {error}") from error
        if not isinstance(reply, dict) or not reply.get("session"):
            raise schema.RecordError(f"the adapter of {self.engine.name} reported no session")
        return reply, text


def json_block(answer: str) -> str:
    """The last ```json block of an answer; the whole answer when it has none."""
    blocks = _JSON_BLOCK.findall(answer)
    return blocks[-1] if blocks else answer


def spend_line(calls: Sequence[Mapping[str, Any]]) -> str:
    """Sum the tokens the calls spent; `estimated` when any adapter reported no usage."""
    totals = {name: sum(call.get(name, 0) for call in calls) for name in ("input", "cached", "output")}
    return f"spend: input {totals['input']}, cached {totals['cached']}, output {totals['output']} tokens" + (
        " (estimated)" if any(call["source"] == "estimated" for call in calls) else ""
    )


def _retry_at(text: str) -> datetime.datetime | None:
    """The retry time the adapter named on standard output, with its offset; None when it named none believable."""
    try:
        moment = datetime.datetime.fromisoformat(json.loads(text)["retry_at"])
    except (ValueError, KeyError, TypeError):
        return None
    return moment if moment.tzinfo else None


def _shortened(text: str) -> str:
    """Keep both ends of a long failure: an adapter puts the engine's reason first, a crash ends with its own."""
    return text if len(text) <= 2 * _KEPT_OF_FAILURE else f"{text[:_KEPT_OF_FAILURE]}\n...\n{text[-_KEPT_OF_FAILURE:]}"
