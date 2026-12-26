"""Checks of the numbered source citations: the numbered list a `sources` part holds and the `[N]` references to it."""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.contract import markers, skeleton, study, units
from azvedi.sources import grammar, library

# An entry line: up to three spaces, one to three digits, a dot or a parenthesis, then its text.
_ENTRY = re.compile(r"^ {0,3}(\d{1,3})[.)]\s+")
# A reference: [N] or [N, place], N from 1 to 999 without a leading zero. The place must not start with a digit,
# a minus or a plus (ASCII or U+2212) and must hold a digit or two letters in a row, so `[1, 3]`, `[1, -5]`,
# `[1, n]` and `[0, T]` are no references. Nor is one after `]` or `!` or before `(`, `[` or `:`: a link, an image
# or a definition, not a citation.
_REFERENCE = re.compile(
    r"(?<![\]!])\[(?P<number>[1-9][0-9]{0,2})"
    r"(?:,\s*(?![\s0-9+\-\u2212])[^\[\]]*?(?:\d|[^\W\d_]{2})[^\[\]]*)?\](?![\[:\(])"
)
# A code span ends with as many backticks as it starts with and never crosses a blank line: a stray backtick is text.
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_CLAIM = re.compile(r"<!--\s*azvedi:claim\s+(.*?)\s*-->")


@dataclasses.dataclass(frozen=True)
class Entry:
    """One numbered entry of the sources list; `number` is the one it writes, `keys` every key in backticks."""

    number: int
    line: int
    keys: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Reference:
    """One `[N]` reference; `file` is the article or an answer file, `line` is 1-based."""

    file: str
    line: int
    number: int


def findings(
    unit: units.Unit, plan: skeleton.Skeleton, text: str, contract: study.Contract, root: Path
) -> Iterator[Finding]:
    """Check the numbered sources list of the article and every `[N]` reference to it, in the article and answers."""
    file = unit.article.relative_to(root).as_posix()
    entries = _entries(text, contract)
    if not entries:
        yield from _uncounted(file, text, contract)
        return
    in_article = _collect(file, text, _article_skip(text, contract))
    references = list(in_article)
    for path in _answers(unit, contract):
        answer = path.read_text(encoding="utf-8")
        references += _collect(path.relative_to(root).as_posix(), answer, _fenced(answer))
    yield from _numbering(file, entries)
    yield from _unlisted(entries, references)
    yield from _unused(file, entries, references)
    yield from _shared_first_keys(file, entries)
    yield from _claims(file, plan, _claim_references(text, in_article), entries)
    for entry in entries:
        if not entry.keys:
            yield Finding(
                file, entry.line, f"entry {entry.number}. names no source key in backticks; add it", is_note=True
            )


def referenced(text: str, contract: study.Contract, chunks: Sequence[str]) -> set[str]:
    """The source keys of the numbered entries the `[N]` references written in `chunks` point at."""
    entries = {entry.number: entry for entry in _entries(text, contract)}
    keys: set[str] = set()
    for chunk in chunks:
        for match in _REFERENCE.finditer(chunk):
            if (entry := entries.get(int(match["number"]))) is not None:
                keys.update(entry.keys)
    return keys


def _uncounted(file: str, text: str, contract: study.Contract) -> Iterator[Finding]:
    """No entry anywhere: one note when the article cites keys, so the reader knows why nothing was checked."""
    cited = {key for _, key in library.citations(text)}
    if not cited:
        return
    declare = "" if "sources" in contract.markers else "; declare markers.sources"
    yield Finding(
        file,
        0,
        f"the article cites {len(cited)} source key(s), but the sources are not a numbered list, "
        f"so the citations were not checked{declare}",
        is_note=True,
    )


def _fenced(text: str) -> set[int]:
    """The lines of the text a code fence holds."""
    prose = {number for number, _ in markers.prose_lines(text)}
    return set(range(1, len(text.split("\n")) + 1)) - prose


def _article_skip(text: str, contract: study.Contract) -> set[int]:
    """The lines of an article the reference scan leaves out: the fenced ones and every sources part."""
    skip = _fenced(text)
    for part in markers.parts(text, contract.markers):
        if part.marker == "sources":
            skip.update(range(part.line, _first_line(part, text) + len(part.text.split("\n"))))
    return skip


def _first_line(part: markers.Part, text: str) -> int:
    """The line of the article the part's text starts on: below a heading, or the marker line itself."""
    is_heading = markers.HEADING.match(text.split("\n")[part.line - 1]) is not None
    return part.line + is_heading


def _collect(file: str, text: str, skip: set[int]) -> list[Reference]:
    """Every reference in the text outside the skipped lines, code spans and HTML comments."""
    # The skipped lines go first: a backtick in a code fence must not open a span in the prose after it.
    kept = "\n".join("" if number in skip else line for number, line in enumerate(text.split("\n"), 1))
    masked = _COMMENT.sub(_blank, _CODE_SPAN.sub(_blank, kept))
    found = []
    for number, line in enumerate(masked.split("\n"), 1):
        found += [Reference(file, number, int(match["number"])) for match in _REFERENCE.finditer(line)]
    return found


def _blank(match: re.Match[str]) -> str:
    """The match as dots, newlines kept, so the line numbers of the text stay."""
    return re.sub(r"[^\n]", ".", match.group(0))


def _answers(unit: units.Unit, contract: study.Contract) -> Iterator[Path]:
    """The unit's Markdown answer files by the contract's patterns; the article and the brief are no answers."""
    folder = unit.article.parent
    for path in sorted(folder.rglob("*.md")):
        name = unicodedata.normalize("NFC", path.relative_to(folder).as_posix())
        if path not in (unit.article, unit.brief) and units.matches(name, contract.answers(unit.kind)):
            yield path


def _entries(text: str, contract: study.Contract) -> list[Entry]:
    """The numbered entries of every sources part, in order."""
    found = []
    for part in markers.parts(text, contract.markers):
        if part.marker == "sources":
            found += _part_entries(part, _first_line(part, text) - 1)
    return found


def _part_entries(part: markers.Part, offset: int) -> list[Entry]:
    """The entries of one sources part.

    An entry's text runs to the next entry, to a non-blank unindented line after a blank line, or to the end of
    the part. `offset` is one below the absolute line of the part's first text line.
    """
    entries = []
    match, rows = None, []
    blank = False
    for number, line in markers.prose_lines(part.text):
        hit = _ENTRY.match(line)
        if hit:
            if match is not None:
                entries.append(_entry(match, rows))
            match, rows, blank = hit, [(offset + number, line)], False
            continue
        if match is None:
            continue
        if not line.strip():
            blank = True
        elif blank and not line[0].isspace():
            entries.append(_entry(match, rows))
            match, rows = None, []
        else:
            rows.append((offset + number, line))
    if match is not None:
        entries.append(_entry(match, rows))
    return entries


def _entry(match: re.Match[str], rows: Sequence[tuple[int, str]]) -> Entry:
    """One entry: its written number, its first line, and every key in backticks of its text."""
    body = "\n".join(line for _, line in rows)
    return Entry(number=int(match[1]), line=rows[0][0], keys=tuple(grammar.BACKTICK.findall(body)))


def _numbering(file: str, entries: Sequence[Entry]) -> Iterator[Finding]:
    """The entries must write 1, 2, 3 … in order: Markdown renders a list with numbers of its own otherwise."""
    for position, entry in enumerate(entries, 1):
        if entry.number != position:
            yield Finding(
                file,
                entry.line,
                f"entry writes {entry.number}. but is number {position} in the list: renumber it 1, 2, 3 … in order",
            )


def _unlisted(entries: Sequence[Entry], references: Sequence[Reference]) -> Iterator[Finding]:
    """A reference must name an entry of the list, in the article or in an answer file."""
    known = {entry.number for entry in entries}
    for reference in references:
        if reference.number not in known:
            yield Finding(
                reference.file,
                reference.line,
                f"reference [{reference.number}] names no entry of the sources list: "
                f"add entry {reference.number}. or drop the reference",
            )


def _unused(file: str, entries: Sequence[Entry], references: Sequence[Reference]) -> Iterator[Finding]:
    """Every entry must be cited somewhere, in the article or in an answer file."""
    used = {reference.number for reference in references}
    for entry in entries:
        if entry.number not in used:
            yield Finding(
                file,
                entry.line,
                f"entry {entry.number}. is referenced nowhere: cite [{entry.number}] in the text or drop the entry",
            )


def _shared_first_keys(file: str, entries: Sequence[Entry]) -> Iterator[Finding]:
    """One key may be the first key of one entry only; letter case is no difference."""
    firsts: dict[str, list[Entry]] = {}
    for entry in entries:
        if entry.keys:
            firsts.setdefault(entry.keys[0].casefold(), []).append(entry)
    for group in firsts.values():
        if len(group) > 1:
            listed = ", ".join(f"{entry.number}." for entry in group)
            yield Finding(
                file,
                group[1].line,
                f"entries {listed} share the first key `{group[0].keys[0]}`: give each entry its own first key",
            )


def _claims(
    file: str, plan: skeleton.Skeleton, cited: Mapping[str, tuple[int, set[int]]], entries: Sequence[Entry]
) -> Iterator[Finding]:
    """A claim with sources must cite, in its own text, an entry that holds each of its keys.

    `cited` gives the first line and the referenced numbers of every claim the article marks.
    """
    for claim in plan.claims:
        if claim.id not in cited:
            continue  # a claim with no marker is reported elsewhere
        line, numbers = cited[claim.id]
        for key in claim.sources:
            held = {entry.number for entry in entries if key.casefold() in map(str.casefold, entry.keys)}
            if not held:
                yield Finding(file, line, f"claim {claim.id!r} names the source key `{key}`, which is in no entry")
            elif not numbers & held:
                listed = " or ".join(f"[{number}]" for number in sorted(held))
                yield Finding(
                    file, line, f"claim {claim.id!r} rests on `{key}`, but its text does not refer to it as {listed}"
                )


def _claim_references(text: str, references: Sequence[Reference]) -> dict[str, tuple[int, set[int]]]:
    """The first line of every marked claim and the numbers its text refers to.

    Its text is the block of its marker, up to a blank line; a block that holds nothing but comments also takes the
    one before it, and several markers of one claim join their blocks.
    """
    blocks = _blocks(text.split("\n"))
    lines_of: dict[str, set[int]] = {}
    for number, line in markers.prose_lines(text):
        for claim_id in _CLAIM.findall(line):
            index = next(i for i, block in enumerate(blocks) if number in block)
            lines = set(blocks[index])
            if index and not _COMMENT.sub("", "\n".join(blocks[index].values())).strip():
                lines |= set(blocks[index - 1])
            lines_of.setdefault(claim_id, set()).update(lines)
    # By line of the whole article, not by the block's own text: a block may be the tail of a code fence or a comment.
    return {
        claim_id: (min(lines), {reference.number for reference in references if reference.line in lines})
        for claim_id, lines in lines_of.items()
    }


def _blocks(lines: Sequence[str]) -> list[dict[int, str]]:
    """The runs of non-blank lines, each as line number to line."""
    blocks: list[dict[int, str]] = [{}]
    for number, line in enumerate(lines, 1):
        if line.strip():
            blocks[-1][number] = line
        elif blocks[-1]:
            blocks.append({})
    return [block for block in blocks if block]
