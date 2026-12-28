"""Checks of the numbered source citations: the numbered list a `sources` part holds and the `[N]` references to it."""

from __future__ import annotations

import dataclasses
import re
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.contract import markers, schema, skeleton, study, units
from azvedi.sources import access, grammar, library, numbered

# A link: a Markdown link or an autolink with an http or https address; an address in a code span is no link.
_LINKED = re.compile(r"\]\(\s*https?://|<\s*https?://")
# A reference: [N] or [N, place], N from 1 to 999 without a leading zero. The place must not start with a digit,
# a minus or a plus (ASCII or U+2212) and must hold a digit or two letters in a row, so `[1, 3]`, `[1, -5]`,
# `[1, n]` and `[0, T]` are no references. Nor is one after `]` or `!` or before `(` or `[`: a link or an
# image, not a citation. `[N]:` that begins a line is a link definition; before any other colon the reference counts.
_REFERENCE = re.compile(
    r"(?!(?:(?<=^)|(?<=^ )|(?<=^  )|(?<=^   ))\[[0-9]+\]:)(?<![\]!])\[(?P<number>[1-9][0-9]{0,2})"
    r"(?:,\s*(?P<place>(?![\s0-9+\-\u2212])[^\[\]]*?(?:\d|[^\W\d_]{2})[^\[\]]*))?\](?![\[\(])",
    re.MULTILINE,
)
# A code span ends with as many backticks as it starts with and never crosses a blank line: a stray backtick is text.
_CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)", re.DOTALL)
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_CLAIM = re.compile(r"<!--\s*azvedi:claim\s+(.*?)\s*-->")


@dataclasses.dataclass(frozen=True)
class Reference:
    """One `[N]` reference; `file` and `line` of it, and the `place` that follows the number."""

    file: str
    line: int
    number: int
    place: str = ""


def findings(
    unit: units.Unit, plan: skeleton.Skeleton, text: str, contract: study.Contract, root: Path
) -> Iterator[Finding]:
    """Check the numbered sources list of the article and every `[N]` reference to it, in the article and answers."""
    file = unit.article.relative_to(root).as_posix()
    entries = numbered.entries(text, contract)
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
    yield from _label_conflicts(entries, references, contract)
    yield from _claims(file, plan, _claim_references(text, in_article), entries)
    yield from _label_note(file, entries, root, contract)
    yield from _unlinked(file, entries)
    for entry in entries:
        if not entry.keys:
            yield Finding(
                file, entry.line, f"entry {entry.number}. names no source key in backticks; add it", is_note=True
            )


def referenced(text: str, contract: study.Contract, chunks: Sequence[str]) -> set[str]:
    """The source keys of the numbered entries the `[N]` references written in `chunks` point at."""
    listed = {entry.number: entry for entry in numbered.entries(text, contract)}
    keys: set[str] = set()
    for chunk in chunks:
        for match in _REFERENCE.finditer(chunk):
            if (entry := listed.get(int(match["number"]))) is not None:
                keys.update(entry.keys)
    return keys


def labelled(text: str, contract: study.Contract) -> frozenset[str]:
    """The source keys only labelled entries hold, folded for comparison; empty when the article keeps no labels.

    An indirect entry may also name the source that quotes it: that one was read when it has an entry of its own.
    """
    entries = numbered.entries(text, contract)
    read = {key.casefold() for entry in entries if not entry.label for key in entry.keys}
    return frozenset(key.casefold() for entry in entries if entry.label for key in entry.keys) - read


def unlabelled(text: str, contract: study.Contract) -> frozenset[str] | None:
    """The keys of the unlabelled entries of a numbered list.

    None when every cited key needs a copy as before: no list, or no labels.
    """
    if not numbered.labels(contract):
        return None
    entries = numbered.entries(text, contract)
    if not entries:
        return None
    return frozenset(key.casefold() for entry in entries if not entry.label for key in entry.keys)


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
            skip.update(range(part.line, numbered.first_line(part, text) + len(part.text.split("\n"))))
    return skip


def _collect(file: str, text: str, skip: set[int]) -> list[Reference]:
    """Every reference in the text outside the skipped lines, code spans and HTML comments."""
    # The skipped lines go first: a backtick in a code fence must not open a span in the prose after it.
    kept = "\n".join("" if number in skip else line for number, line in enumerate(text.split("\n"), 1))
    masked = _COMMENT.sub(_blank, _CODE_SPAN.sub(_blank, kept))
    found = []
    for number, line in enumerate(masked.split("\n"), 1):
        found += [
            Reference(file, number, int(match["number"]), match["place"] or "") for match in _REFERENCE.finditer(line)
        ]
    return found


def _blank(match: re.Match[str]) -> str:
    """The match as dots, newlines kept, so the line numbers of the text stay."""
    return re.sub(r"[^\n]", ".", match.group(0))


def _answers(unit: units.Unit, contract: study.Contract) -> Iterator[Path]:
    """The unit's Markdown answer files by the contract's patterns; the article is no answer."""
    folder = unit.article.parent
    for path in sorted(folder.rglob("*.md")):
        name = unicodedata.normalize("NFC", path.relative_to(folder).as_posix())
        if path != unit.article and units.matches(name, contract.answers(unit.kind)):
            yield path


def _unlinked(file: str, entries: Sequence[numbered.Entry]) -> Iterator[Finding]:
    """R44.1: one note per unit names the entries without a link to the source.

    The address stands where the key gives one; for `lib:` and `wiki:` none is invented.
    """
    unlinked = [entry for entry in entries if not _LINKED.search(_CODE_SPAN.sub(_blank, entry.text))]
    if not unlinked:
        return
    listed = []
    for entry in unlinked:
        item = f"{entry.number}."
        if entry.keys:
            item += f" `{entry.keys[0]}`"
            if address := grammar.address(entry.keys[0]):
                item += f" {address}"
        listed.append(item)
    yield Finding(
        file, 0, f"entries {', '.join(listed)} have no link to the source: link the title to the address", is_note=True
    )


def _numbering(file: str, entries: Sequence[numbered.Entry]) -> Iterator[Finding]:
    """The entries must write 1, 2, 3 … in order: Markdown renders a list with numbers of its own otherwise."""
    for position, entry in enumerate(entries, 1):
        if entry.number != position:
            yield Finding(
                file,
                entry.line,
                f"entry writes {entry.number}. but is number {position} in the list: renumber it 1, 2, 3 … in order",
            )


def _unlisted(entries: Sequence[numbered.Entry], references: Sequence[Reference]) -> Iterator[Finding]:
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


def _unused(file: str, entries: Sequence[numbered.Entry], references: Sequence[Reference]) -> Iterator[Finding]:
    """Every entry must be cited somewhere, in the article or in an answer file."""
    used = {reference.number for reference in references}
    for entry in entries:
        if entry.number not in used:
            yield Finding(
                file,
                entry.line,
                f"entry {entry.number}. is referenced nowhere: cite [{entry.number}] in the text or drop the entry",
            )


def _shared_first_keys(file: str, entries: Sequence[numbered.Entry]) -> Iterator[Finding]:
    """One key may be the first key of one entry only; letter case is no difference."""
    firsts: dict[str, list[numbered.Entry]] = {}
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


def _label_conflicts(
    entries: Sequence[numbered.Entry], references: Sequence[Reference], contract: study.Contract
) -> Iterator[Finding]:
    """R43.1: a reference carries the label of its entry, and a labelled entry is never referred to without it.

    A page means the source was read; a bare number hides from the reader that it was not.
    """
    labels = numbered.labels(contract)
    by_number = {entry.number: entry for entry in entries}
    for reference in references if labels else ():
        entry = by_number.get(reference.number)  # an unknown number is R42.1's
        if entry is not None and (problem := _label_problem(entry, reference, labels)):
            yield Finding(reference.file, reference.line, problem)


def _label_problem(entry: numbered.Entry, reference: Reference, labels: Sequence[str]) -> str:
    """What is wrong between the label of an entry and one reference to it; empty when they agree."""
    number, place = reference.number, numbered.fold(reference.place)
    carried = next((label for label in labels if place == numbered.fold(label)), "")
    if carried and carried != entry.label:
        has = f"carries {entry.label!r}" if entry.label else "does not"
        return (
            f"reference [{number}] carries the label {carried!r}, but entry {number}. {has}: "
            "the text and the entry must carry the same one"
        )
    if carried or not (place or entry.label):
        return ""
    if not place:
        return (
            f"entry {number}. is labelled {entry.label!r}, but reference [{number}] does not say so: "
            f"write [{number}, {entry.label}]"
        )
    if any(numbered.carries(reference.place, label) for label in labels):
        return (
            f"reference [{number}] gives the label and more than it: a page means the source was read, "
            "so drop the label or the page"
        )
    if entry.label:
        return (
            f"entry {number}. is labelled {entry.label!r}, but reference [{number}] gives the page "
            f"{reference.place!r}: a page means the source was read"
        )
    return ""


def _label_note(
    file: str, entries: Sequence[numbered.Entry], root: Path, contract: study.Contract
) -> Iterator[Finding]:
    """R43.3: one note per unit counts the labelled entries.

    An entry whose copy is recorded as read is named as ready to lose its label.
    """
    labelled = [entry for entry in entries if entry.label]
    if not labelled:
        return
    try:
        records = access.load(access.path_of(root / contract.sources.manifest))
    except schema.RecordError:  # a broken access file is the sources commands' business, not this note's
        records = {}
    read = {key.casefold() for key, record in records.items() if record.read}
    # The first key is the entry's own; the others name where an indirect source is quoted.
    keys = list(dict.fromkeys(entry.keys[0] for entry in labelled if entry.keys))
    listed = ", ".join(f"{entry.number}." + (f" `{entry.keys[0]}`" if entry.keys else "") for entry in labelled)
    message = f"{len(labelled)} source(s) labelled as not read: {listed}"
    ready = [key for key in keys if key.casefold() in read]
    if ready:
        message += f"; {'; '.join(f'`{key}`' for key in ready)} recorded as read, ready to lose the label"
    yield Finding(file, 0, message, is_note=True)


def _claims(
    file: str, plan: skeleton.Skeleton, cited: Mapping[str, tuple[int, set[int]]], entries: Sequence[numbered.Entry]
) -> Iterator[Finding]:
    """A claim with sources must cite, in its own text, an entry that holds each of its keys.

    A required claim must not rest on labelled entries alone (R43.2). `cited` gives the first line and the
    referenced numbers of every claim the article marks.
    """
    by_number = {entry.number: entry for entry in entries}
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
        held = [by_number[number] for number in numbers if number in by_number]
        if claim.outcome_required and held and all(entry.label for entry in held):
            listed = ", ".join(f"[{number}]" for number in sorted(numbers) if number in by_number)
            yield Finding(
                file,
                line,
                f"claim {claim.id!r} rests on labelled sources only ({listed}): a required claim needs one "
                "reference to a source that was read",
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
