"""Markers and the parts of an article they open.

A line carries a marker when it starts with one of its aliases and the alias ends there at a word boundary; the
longest matching alias wins. Case, Unicode form and a heading's number are ignored; code fences hold no markers.
A heading opens a part that runs to the next heading of the same or a higher level or to the next marker. Any other
marker line opens a part that runs to the end of its paragraph and includes the rest of the marker line itself.
"""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from collections.abc import Mapping, Sequence

HEADING = re.compile(r"(#{1,6})\s+(.*)")
_FENCE = re.compile(r"\s*(?:>\s*)*(`{3,}|~{3,})(.*)")
_FENCE_START = re.compile(r"\s*(?:(?:>|[-*+]|\d{1,9}[.)])\s*)*(`{3,}|~{3,})(.*)")
_NUMBER = re.compile(r"^(#{1,6} )\d+(?:\.\d+)*\.? ")
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_QUOTE = re.compile(r"^\s*>\s?", re.MULTILINE)


@dataclasses.dataclass(frozen=True)
class Part:
    """One occurrence of a marked part; `line` and `end`, its first and last line, are 1-based."""

    marker: str
    line: int
    text: str
    end: int

    @property
    def is_empty(self) -> bool:
        """Whether the part holds nothing but headings, comments and blank space."""
        lines = _QUOTE.sub("", _COMMENT.sub("", self.text)).splitlines()
        return not any(line.strip() and not HEADING.match(line) for line in lines)


def prose_lines(text: str) -> list[tuple[int, str]]:
    """Return the numbered lines outside code fences."""
    lines = []
    fence = ""
    for number, line in enumerate(text.split("\n"), 1):
        match = (_FENCE if fence else _FENCE_START).fullmatch(line)
        if fence:
            if match and match[1].startswith(fence) and not match[2].strip():
                fence = ""
        elif match and not (match[1][0] == "`" and "`" in match[2]):
            fence = match[1]
        else:
            lines.append((number, line))
    return lines


def parts(text: str, markers: Mapping[str, Sequence[str]]) -> list[Part]:
    """List every marked part of an article in order."""
    lines = text.split("\n")
    prose = prose_lines(text)
    aliases = {_folded(alias): name for name, spelled in markers.items() for alias in spelled}
    marked = {number: hit for number, line in prose if (hit := _match(line, aliases))}
    headings = {number: len(match[1]) for number, line in prose if (match := HEADING.match(line))}
    found = []
    for number, (name, alias) in marked.items():
        if number in headings:
            level = headings[number]
            stops = [n for n in marked if n > number]
            stops += [n for n, depth in headings.items() if n > number and depth <= level]
            body = lines[number : min(stops, default=len(lines) + 1) - 1]
            end = number + len(body)
        else:
            body = [_rest(lines[number - 1], alias)]
            for line_number in range(number + 1, len(lines) + 1):
                if not lines[line_number - 1].strip(" >\t") or line_number in marked or line_number in headings:
                    break
                body.append(lines[line_number - 1])
            end = number + len(body) - 1
        found.append(Part(name, number, "\n".join(body), end))
    return found


def title(text: str) -> str | None:
    """Return the first H1 outside code fences; None when the article has none."""
    for _, line in prose_lines(text):
        if (match := HEADING.match(line)) and len(match[1]) == 1:  # an H1 only
            return match[2].strip()
    return None


def collisions(markers: Mapping[str, Sequence[str]]) -> list[str]:
    """Describe aliases that belong to two marker ids after normalisation."""
    owners: dict[str, str] = {}
    found = []
    for name, spelled in markers.items():
        for alias in spelled:
            owner = owners.setdefault(_folded(alias), name)
            if owner != name:
                found.append(f"markers.{owner} and markers.{name} share the alias {alias!r}")
    return found


def _folded(line: str) -> str:
    line = " ".join(unicodedata.normalize("NFC", line).casefold().split())
    return _NUMBER.sub(r"\1", line)


def _match(line: str, aliases: Mapping[str, str]) -> tuple[str, str] | None:
    folded = _folded(line)
    hits = [alias for alias in aliases if re.match(re.escape(alias) + r"(?!\w)", folded)]
    if not hits:
        return None
    longest = max(hits, key=len)
    return aliases[longest], longest


def _rest(line: str, alias: str) -> str:
    """Return what follows the alias on its own line, in folded form: enough to tell whether it is empty."""
    return _folded(line)[len(alias) :].strip(" :*-\N{EM DASH}\N{EN DASH}")
