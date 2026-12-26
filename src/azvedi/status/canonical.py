"""Canonical text of a covered file, generation `d1`: what a digest sees.

Markdown keeps its blocks and loses only the way a paragraph is wrapped. When the reader of a line cannot be sure that
joining it to the previous one is neutral (a table row, a raw HTML line, indented code), the line stays as written: a
rewrap there changes the digest, which costs a review, while the opposite error would hide a change.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Sequence

from azvedi.contract import markers

GENERATED_START = "<!-- azvedi:generated -->"
GENERATED_END = "<!-- /azvedi:generated -->"
_HARD_BREAK = "\\\n"
_CODE_SPAN = re.compile(r"(?<![\\`])(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)
_BREAK = re.compile(r"(?: {2,}|\\)\n")
_QUOTE = re.compile(r"(?:\s{0,3}>)+ ?")
_LIST_ITEM = re.compile(r"\s*(?:[-*+]|\d{1,9}[.)])(?:\s+|$)")
_CLOSED = re.compile(
    r"\s{0,3}(?:#{1,6}(?:\s|$)"  # heading
    r"|(?:[-*_=]\s*){3,}$|[-=]+\s*$"  # thematic break or setext underline
    r"|\[[^\]]+\]:"  # link or footnote definition
    r"|`{3}|~{3})"
)
_HTML = re.compile(r"\s{0,3}<(?:!|\?|/?[a-zA-Z][\w-]*(?=[\s/>]|$))")
_RAW_ELEMENT = re.compile(r"\s{0,3}<(pre|script|style|textarea)\b", re.IGNORECASE)
_INDENTED = re.compile(r"(?: {4}|\t)")


def text_of(raw: bytes) -> str | None:
    """Decode a text file to NFC with LF line ends and no BOM; None for a binary file."""
    if b"\0" in raw:
        return None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))


def without_status_line(text: str, status_aliases: Sequence[str]) -> str:
    """Drop the article's status line; an article with several of them keeps them all."""
    found = markers.parts(text, {"status": status_aliases})
    if len(found) != 1:
        return text
    lines = text.split("\n")
    del lines[found[0].line - 1]
    return "\n".join(lines)


def without_generated(text: str) -> str:
    """Empty the tool-written blocks; a block that is never closed stays as it is."""
    prose = {number for number, _ in markers.prose_lines(text)}
    kept: list[str] = []
    held: list[str] | None = None
    for number, line in enumerate(text.split("\n"), 1):
        mark = line.strip() if number in prose or held is not None else ""
        if held is None:
            kept.append(line)
            if mark == GENERATED_START:
                held = []
        elif mark == GENERATED_END:
            kept.append(line)
            held = None
        else:
            held.append(line)
    return "\n".join(kept + (held or []))


def markdown(text: str) -> str:
    """Return Markdown with its blocks kept and every paragraph on one line."""
    return "\n".join(_blocks(text)).strip("\n") + "\n"


def _blocks(text: str) -> Iterator[str]:
    lines = text.split("\n")
    prose = {number for number, _ in markers.prose_lines(text)}
    paragraph: list[str] = []
    depth = 0
    exact_until: re.Pattern[str] | None = _front_matter(lines)
    is_blank_before = True
    in_table = False  # a line after a row is a row too, up to a blank line
    for number, line in enumerate(lines, 1):
        if exact_until or number not in prose:
            yield from _joined(paragraph)
            paragraph = []
            yield line
            is_blank_before = False
            if exact_until and number > 1 and exact_until.search(line):
                exact_until = None
            continue
        quote = _QUOTE.match(line)
        prefix = quote[0] if quote else ""
        rest, line_depth = line[len(prefix) :], prefix.count(">")
        if not rest.strip():
            yield from _joined(paragraph)
            paragraph = []
            if line_depth or not is_blank_before:
                yield ">" * line_depth
            is_blank_before = not line_depth
            in_table = False
            continue
        if paragraph and line_depth == depth and _continues(rest):
            paragraph.append(rest.lstrip())
            continue
        yield from _joined(paragraph)
        paragraph = []
        is_blank_before = False
        exact_until = _html_end(rest)
        in_table = in_table or "|" in rest
        shown = ">" * line_depth + (" " if line_depth else "") + rest
        if exact_until or _INDENTED.match(rest):
            yield shown
            if exact_until and exact_until.search(line):
                exact_until = None
        elif in_table or _is_closed(rest):
            yield from _joined([shown])
        else:
            paragraph, depth = [shown], line_depth
    yield from _joined(paragraph)


def _continues(rest: str) -> bool:
    return not (_is_closed(rest) or _LIST_ITEM.match(rest) or _HTML.match(rest))


def _is_closed(rest: str) -> bool:
    """Whether the line is a block of its own that the next line never joins."""
    item = _LIST_ITEM.match(rest)
    body = rest[item.end() :] if item and not re.fullmatch(r"\s{0,3}(?:[-*]\s*){3,}", rest) else rest
    is_nested_block = bool(item) and bool(_LIST_ITEM.match(body) or _HTML.match(body) or _QUOTE.match(body))
    return is_nested_block or "|" in body or not body.strip() or bool(_CLOSED.match(body))


def _front_matter(lines: Sequence[str]) -> re.Pattern[str] | None:
    return re.compile(r"^(?:---|\.\.\.)\s*$") if lines[0].rstrip() == "---" and "---" in lines[1:] else None


def _html_end(rest: str) -> re.Pattern[str] | None:
    """Return what ends the raw HTML block that the line opens."""
    if not _HTML.match(rest):
        return None
    if rest.lstrip().startswith("<!--"):
        return re.compile("-->")
    element = _RAW_ELEMENT.match(rest)
    return re.compile(rf"</{element[1]}>", re.IGNORECASE) if element else re.compile(r"^[\s>]*$")


def _joined(paragraph: Sequence[str]) -> Iterator[str]:
    """Yield the paragraph as one line, its indentation and its inline code kept."""
    if not paragraph:
        return
    text = "\n".join(paragraph)
    opening = _LIST_ITEM.match(text) or re.match(r"\s*", text)
    start = opening.end() if opening else 0
    pieces = []
    position = start
    for span in _CODE_SPAN.finditer(text, start):
        pieces += [_collapsed(text[position : span.start()]), span[0].replace("\n", " ")]
        position = span.end()
    pieces.append(_collapsed(text[position:]))
    yield text[:start].replace("\n", " ") + "".join(pieces).rstrip(" ")


def _collapsed(text: str) -> str:
    return _HARD_BREAK.join(re.sub(r"[ \t\n]+", " ", piece) for piece in _BREAK.split(text))
