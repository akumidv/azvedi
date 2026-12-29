"""Running the code behind an article again and reading the numbers it prints."""

from __future__ import annotations

import dataclasses
import os
import re
import shlex
import subprocess
from collections.abc import MutableMapping, Sequence
from pathlib import Path

from azvedi.contract import skeleton

TIMEOUT = 900
# Kept by exact name, never by the `UV_` prefix: a prefix lets variables through that may hold
# credentials (`UV_PUBLISH_TOKEN`, `UV_INDEX_*_PASSWORD`).
_KEPT = ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "USER", "UV_PROJECT_ENVIRONMENT", "UV_NO_SYNC")
_KEPT_LINES = 15  # the end of a failed execution's output the message of a failed review keeps (R47.1)
_NUMBER = re.compile(r"\s*([-+\N{MINUS SIGN}]?\d+(?:[.,]\d+)?(?:[eE][-+]?\d+)?)")


@dataclasses.dataclass(frozen=True)
class Output:
    """What one execution printed; `values` holds the numbers found after their labels."""

    execution: str
    exit_status: int
    text: str
    expected: tuple[skeleton.Expectation, ...]

    @property
    def values(self) -> dict[str, float]:
        """The number after each expected label; a label that was not printed is absent."""
        found = {}
        for row in self.expected:
            number = value_after(row.label, self.text)
            if number is not None:
                found[row.label] = number
        return found


def value_after(label: str, text: str) -> float | None:
    """Return the number right after the first occurrence of the label."""
    match = re.search(re.escape(label) + _NUMBER.pattern, text)
    return float(match[1].replace("\N{MINUS SIGN}", "-").replace(",", ".")) if match else None


def is_within(got: float, expected: skeleton.Expectation) -> bool:
    """Say whether a printed number is the stated one within its tolerance, allowing for float rounding.

    No number is within a value that is not filled in yet.
    """
    if expected.value is None:
        return False
    return abs(got - expected.value) <= expected.tolerance + 1e-9 * max(1.0, abs(expected.value))


def failure_text(failed: Sequence[Output], plan: skeleton.Skeleton) -> str:
    """Name every failed execution: its id, its command as the plan holds it, its status and the end of its output."""
    lines = ["the code behind the claims did not run again; no engine was called"]
    for output in failed:
        lines.append(f"{output.execution}: {plan.commands[output.execution]} ended with status {output.exit_status}")
        lines += [f"  {line}" for line in output.text.splitlines()[-_KEPT_LINES:]]
    return "\n".join(lines)


def run(
    names: Sequence[str],
    plan: skeleton.Skeleton,
    root: Path,
    done: MutableMapping[tuple[str, ...], tuple[int, str]] | None = None,
) -> list[Output]:
    """Run the named executions from the project root, with an environment cleared of everything not needed to start.

    They run in the project itself, not in an isolated copy: the plan does not list their inputs yet.
    Equal commands start once and share the status and the text, a failure included (R47.4). `done` carries them
    across calls for one unit.
    """
    done = {} if done is None else done
    environment = {name: os.environ[name] for name in _KEPT if name in os.environ}
    outputs = []
    for name in names:
        command = tuple(shlex.split(plan.commands[name]))
        if command not in done:
            done[command] = _start(command, root, environment)
        outputs.append(Output(name, *done[command], plan.expected[name]))
    return outputs


def _start(command: Sequence[str], root: Path, environment: dict[str, str]) -> tuple[int, str]:
    """Start one command and return its exit status and text."""
    try:
        done = subprocess.run(
            command, cwd=root, env=environment, capture_output=True, text=True, timeout=TIMEOUT, check=False
        )
    except subprocess.TimeoutExpired:
        return 124, f"stopped after {TIMEOUT} s"
    except OSError as error:
        return 127, str(error)
    return done.returncode, done.stdout + (done.stderr if done.returncode else "")
