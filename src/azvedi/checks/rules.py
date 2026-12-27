"""The project's rule files a review gives its reviewer: `[review].rules` of the contract (R45)."""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from pathlib import Path, PurePosixPath

from azvedi.checks.finding import Finding
from azvedi.contract import study, units

THEME = "{theme}"  # the one placeholder a rule path may hold: the first folder of the unit
_PLACEHOLDER = re.compile(r"\{[^{}]*\}")


def themes(found: Sequence[units.Unit]) -> tuple[str, ...]:
    """The themes a `{theme}` path stands for: the first folder of every unit, in order, without repeats."""
    return tuple(dict.fromkeys(unit.id.split("/", 1)[0] for unit in found))


def candidates(pattern: str, known: Sequence[str]) -> list[str]:
    """The paths a declared rule pattern stands for, `{theme}` replaced by each of `known`."""
    if THEME not in pattern:
        return [pattern]
    return [pattern.replace(THEME, theme) for theme in known]


def problems(root: Path, contract: study.Contract, found: Sequence[units.Unit]) -> Iterator[Finding]:
    """R45.2, once per check: every listed path that does not exist, leaves the project or is no UTF-8 text.

    A `{theme}` path without a file for some theme is no error. A file in a unit folder is refused too: a rule
    there could reveal the answer of the unit it stands in.
    """
    known = themes(found)
    folders = [unit.article.parent.resolve() for unit in found]
    for pattern in contract.rules:
        if unknown := next((hit for hit in _PLACEHOLDER.findall(pattern) if hit != THEME), None):
            yield Finding(pattern, 0, f"unknown placeholder {unknown}; only {THEME} is allowed")
            continue
        for candidate in candidates(pattern, known):
            if _leaves(candidate):
                yield Finding(pattern, 0, f"rule path {candidate} leaves the project")
                continue
            path = root / candidate
            if not path.is_file():
                if THEME not in pattern:
                    yield Finding(pattern, 0, f"no rule file at {candidate}")
                continue
            try:
                resolved = path.resolve()
                if not resolved.is_relative_to(root.resolve()):
                    yield Finding(pattern, 0, f"rule path {candidate} leaves the project")
                    continue
                if any(resolved.is_relative_to(folder) for folder in folders):
                    yield Finding(
                        pattern, 0, f"rule file {candidate} lies in a unit folder: a rule there could reveal the answer"
                    )
                    continue
                resolved.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                yield Finding(pattern, 0, f"rule file {candidate} is no UTF-8 text")


def serving(root: Path, contract: study.Contract, unit: units.Unit) -> tuple[Path, ...]:
    """The rule files a review of `unit` serves: each listed path that exists, `{theme}` stood for its theme.

    A `{theme}` path without a file for this theme simply lacks it (R45.1); the paths that leave the project or lie
    in a unit folder are refused by `check` before the review starts.
    """
    theme = unit.id.split("/", 1)[0]
    served = []
    for pattern in contract.rules:
        for candidate in candidates(pattern, [theme]):
            path = root / candidate
            if path.is_file():
                served.append(path)
    return tuple(dict.fromkeys(served))  # a file listed by name and by theme is served once


def _leaves(candidate: str) -> bool:
    """Whether a path leaves the project by its shape alone: `..` in it, or absolute."""
    path = PurePosixPath(candidate)
    return path.is_absolute() or ".." in path.parts
