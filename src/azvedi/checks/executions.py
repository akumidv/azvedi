"""Running the executions a plan declares and comparing the numbers they print (R13.15)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.contract import skeleton, units
from azvedi.review import rerun

KEEP = 200  # characters of a failing command's last output line a finding may carry


def run_all(
    root: Path, unit: units.Unit, plan: skeleton.Skeleton, say: Callable[[str], None], counts: dict[str, int]
) -> Iterator[Finding]:
    """Run every declared execution from the project root, each distinct command once.

    One finding per failed execution, one per bad label.
    """
    plan_file = unit.data.relative_to(root).as_posix()
    done: dict[tuple[str, ...], tuple[int, str]] = {}
    for execution_id in plan.executions:
        say(f"running {unit.id} {execution_id}")
        counts["run"] += 1
        (output,) = rerun.run([execution_id], plan, root, done)
        if output.exit_status:
            reason = _last_line(output.text)
            end = f": {reason}" if reason else ""
            yield Finding(plan_file, 0, f"execution {execution_id!r} of {unit.id} exited {output.exit_status}{end}")
            continue
        for row in output.expected:
            got = output.values.get(row.label)
            if got is None:
                yield Finding(
                    plan_file, 0, f"execution {execution_id!r} of {unit.id} did not print label {row.label!r}"
                )
            elif row.value is None:
                yield Finding(
                    plan_file,
                    0,
                    f"execution {execution_id!r} of {unit.id}: label {row.label!r} printed {got}; "
                    "write it in the plan as its value",
                )
            elif not rerun.is_within(got, row):
                yield Finding(
                    plan_file,
                    0,
                    f"execution {execution_id!r} of {unit.id}: label {row.label!r} printed {got}, "
                    f"expected {row.value} within {row.tolerance}",
                )


def _last_line(text: str) -> str:
    """The last non-empty line of an output, shortened to KEEP characters."""
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped:
            return stripped if len(stripped) <= KEEP else stripped[: KEEP - 3] + "..."
    return ""
