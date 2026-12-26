"""The result of a check."""

from __future__ import annotations

import dataclasses


@dataclasses.dataclass(frozen=True, order=True)
class Finding:
    """One finding; a note informs and never fails the check."""

    file: str
    line: int
    message: str
    is_note: bool = False

    def __str__(self) -> str:
        place = f"{self.file}:{self.line}" if self.line else self.file
        return f"{'note ' if self.is_note else 'ERROR'} {place}: {self.message}"
