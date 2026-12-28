"""The one record of spend, whatever wrote it: azvedi's own records and the logs of a harness (R20.1)."""

from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True)
class CostRecord:
    """What one run spent on one model; an empty or None field was not recorded and is left out, never guessed.

    `origin` is `review` or `work` for azvedi's own records and `log` for a harness log. `input` counts every
    input token, those read from the cache (`cached`) and written to it (`cache_write`) included. `at` is the
    time the record names, `seconds` the wall time; `outcome` is `failed` for a review that left no run record.
    """

    origin: str
    harness: str
    run: str
    kind: str
    input: int
    output: int
    source: str
    session: str = ""
    at: str = ""
    model: str = ""
    level: str = ""
    unit: str = ""
    agent: str = ""
    description: str = ""
    cached: int | None = None
    cache_write: int | None = None
    seconds: float | None = None
    escalation: str = ""
    rejected: int | None = None
    outcome: str = ""

    def row(self) -> dict[str, object]:
        """The record as written: the fields that hold a value."""
        return {name: value for name, value in dataclasses.asdict(self).items() if value not in ("", None)}
