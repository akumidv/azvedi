"""The numbered sources list an article holds: its entries, and the labels their text may start with."""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Sequence

from azvedi.contract import markers, study
from azvedi.sources import grammar

# An entry line: up to three spaces, one to three digits, a dot or a parenthesis, then its text.
_ENTRY = re.compile(r"^ {0,3}(\d{1,3})[.)]\s+")


@dataclasses.dataclass(frozen=True)
class Entry:
    """One numbered entry of the sources list; `number`, its `keys`, the `label` its text starts with, `text`."""

    number: int
    line: int
    keys: tuple[str, ...]
    label: str = ""
    text: str = ""


def entries(text: str, contract: study.Contract) -> list[Entry]:
    """The numbered entries of every sources part, in order."""
    kept = labels(contract)
    found = []
    for part in markers.parts(text, contract.markers):
        if part.marker == "sources":
            found += _part_entries(part, first_line(part, text) - 1, kept)
    return found


def first_line(part: markers.Part, text: str) -> int:
    """The line of the article the part's text starts on: below a heading, or the marker line itself."""
    is_heading = markers.HEADING.match(text.split("\n")[part.line - 1]) is not None
    return part.line + is_heading


def labels(contract: study.Contract) -> tuple[str, ...]:
    """The labels the contract keeps, the empty ones left out."""
    return tuple(label for label in (contract.labels.unverified, contract.labels.indirect) if label.strip())


def fold(text: str) -> str:
    """The text case-folded with every whitespace run to one space, as labels are compared."""
    return " ".join(text.casefold().split())


def carries(text: str, label: str) -> bool:
    """Whether the text starts with the label and the label ends there.

    A mark must follow it, not a word: "Indirect — Smith" is labelled, "Indirect inference" is a title.
    """
    return _past(text, label) is not None


def unlabelled_text(entry: Entry) -> str:
    """The text of an entry past its label."""
    stripped = entry.text.lstrip(" \t*")
    rest = _past(stripped, entry.label) if entry.label else None
    return entry.text if rest is None else rest


def _past(text: str, label: str) -> str | None:
    """What follows the label the text starts with; None when it does not start with it or a word follows."""
    words = [re.escape(word) for word in label.split()]
    hit = re.match(r"\s+".join(words) + r"(?!\w)(?!\s+\w)", text, re.IGNORECASE) if words else None
    return text[hit.end() :] if hit else None


def entry_label(text: str, labels: Sequence[str]) -> str:
    """The label an entry carries: the one its text starts with, past any `*`."""
    stripped = text.lstrip(" \t*")
    return next((label for label in labels if carries(stripped, label)), "")


def _part_entries(part: markers.Part, offset: int, labels: Sequence[str]) -> list[Entry]:
    """The entries of one sources part.

    An entry's text runs to the next entry, to a non-blank unindented line after a blank line, or to the end of
    the part. `offset` is one below the absolute line of the part's first text line.
    """
    found = []
    match, rows = None, []
    blank = False
    for number, line in markers.prose_lines(part.text):
        hit = _ENTRY.match(line)
        if hit:
            if match is not None:
                found.append(_entry(match, rows, labels))
            match, rows, blank = hit, [(offset + number, line)], False
            continue
        if match is None:
            continue
        if not line.strip():
            blank = True
        elif blank and not line[0].isspace():
            found.append(_entry(match, rows, labels))
            match, rows = None, []
        else:
            rows.append((offset + number, line))
    if match is not None:
        found.append(_entry(match, rows, labels))
    return found


def _entry(match: re.Match[str], rows: Sequence[tuple[int, str]], labels: Sequence[str]) -> Entry:
    """One entry: its written number, its first line, every key in backticks of its text, its label and text."""
    body = "\n".join([rows[0][1][match.end() :], *(line for _, line in rows[1:])])
    return Entry(
        number=int(match[1]),
        line=rows[0][0],
        keys=tuple(grammar.BACKTICK.findall(body)),
        label=entry_label(body, labels),
        text=body,
    )
