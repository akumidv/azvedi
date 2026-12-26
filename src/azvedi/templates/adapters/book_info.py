"""Print one JSON record per book: metadata, ISBN, table of contents and a sketch of its text.

Reads a JSON list of paths on stdin. PDF needs pypdf (and cryptography for some encrypted files); azvedi runs this file
as a command and never imports it. EPUB and FB2 need the standard library only.
"""

from __future__ import annotations

import concurrent.futures
import concurrent.futures.process
import hashlib
import html
import html.parser
import json
import logging
import posixpath
import re
import sys
import urllib.parse
import zipfile
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any

PROCESSES = 6
BYTE_CAP = 20_000_000  # decompressed bytes read from one book
HEAD = 200_000  # characters in which XML metadata is looked for
FRONT_PAGES = 10
MIDDLE_PAGES = 20
SCAN_CHARACTERS = 100  # a middle page with fewer characters on average is a picture
SHINGLE = 5
TOC_DEPTH = 10
SKETCH_SIZE = 200
MIDDLE_WORDS = 20_000
TOC_LIMIT = 3000
_AFTER_LABEL = re.compile(
    r"ISBN(?:[\s-]*1[03])?\)?\s*:?\s*(?:\([^)\n]{0,30}\)\s*:?\s*)?([\dXx][\dXx \-\u2013]{8,20})", re.I
)
_BARE = re.compile(r"(?<![\d-])97[89][-\u2013 ]?(?:\d[-\u2013 ]?){9}\d(?![\d-])")


def valid_isbn(value: str) -> str:
    """Return the ISBN without separators when its checksum holds, else an empty string."""
    digits = re.sub(r"[\s\-\u2013]", "", value).upper()
    long, short = digits[:13], digits[:10]
    if re.fullmatch(r"97[89]\d{10}", long) and not sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(long)) % 10:
        return long
    if re.fullmatch(r"\d{9}[\dX]", short):
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(short))
        return "" if total % 11 else short
    return ""


def isbns(text: str) -> list[str]:
    """Find the ISBNs printed in a text."""
    found = [valid_isbn(match) for match in _AFTER_LABEL.findall(text)]
    found += [valid_isbn(match) for match in _BARE.findall(text)]
    return list(dict.fromkeys(value for value in found if value))


def sketch(text: str) -> list[int]:
    """Return the smallest 48-bit hashes of the text's shingles of five words (a bottom-k sketch)."""
    words = re.findall(r"[^\W\d_]+", text.casefold())
    shingles = {" ".join(words[i : i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}
    hashes = {int.from_bytes(hashlib.blake2b(s.encode(), digest_size=6).digest(), "big") for s in shingles}
    return sorted(hashes)[:SKETCH_SIZE]


def split_authors(value: str) -> list[str]:
    """Split a PDF's author field; commas stay, because `Hull, John` is one author."""
    return [name.strip() for name in re.split(r";|&|\band\b", value) if name.strip()]


def read_pdf(path: Path) -> dict[str, Any]:
    """Read a PDF with pypdf."""
    from pypdf import PdfReader  # noqa: PLC0415 - only this format needs the package

    reader = PdfReader(path)
    if reader.is_encrypted:
        reader.decrypt("")
    count = len(reader.pages)
    meta = reader.metadata
    start = max(0, count // 2 - MIDDLE_PAGES // 2)
    middle = [_page_text(reader, number) for number in range(start, min(count, start + MIDDLE_PAGES))]
    front = "\n".join(_page_text(reader, number) for number in range(min(count, FRONT_PAGES)))
    average = sum(len(text.strip()) for text in middle) / len(middle) if middle else 0
    is_text = average >= SCAN_CHARACTERS
    return {
        "title": str(meta.title or "") if meta else "",
        "authors": split_authors(str(meta.author or "")) if meta else [],
        "isbn": isbns(front),
        "pages": count,
        "text": "ok" if is_text else "scan",
        "toc": _outline(reader),
        "sketch": sketch("\n".join(middle)) if is_text else [],
    }


def _page_text(reader: Any, number: int) -> str:
    try:
        return reader.pages[number].extract_text() or ""
    except Exception:  # noqa: BLE001 - pypdf raises many kinds on a damaged page; the rest of the book still counts
        return ""


def _outline(reader: Any) -> list[tuple[int, int, str]]:
    try:
        outline = reader.outline
    except Exception:  # noqa: BLE001 - a damaged outline leaves the book without a table of contents
        return []
    entries: list[tuple[int, int, str]] = []
    pending = [(item, 1) for item in reversed(outline)]
    while pending and len(entries) < TOC_LIMIT:
        item, level = pending.pop()
        if isinstance(item, list):
            if level < TOC_DEPTH:
                pending += [(child, level + 1) for child in reversed(item)]
            continue
        try:
            page = reader.get_destination_page_number(item)
            if page is not None and page >= 0:
                entries.append((page + 1, level, str(item.title)))
        except Exception:  # noqa: BLE001, S112 - one broken entry is left out
            continue
    return entries


class _Text(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skipped = 0

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        self.skipped += tag in ("script", "style", "binary")

    def handle_endtag(self, tag: str) -> None:
        self.skipped -= tag in ("script", "style", "binary") and self.skipped > 0

    def handle_data(self, data: str) -> None:
        if not self.skipped:
            self.parts.append(data)


def plain_text(markup: str) -> str:
    """Return the text of XHTML or FB2 markup; entities a document declares itself are not expanded."""
    parser = _Text()
    parser.feed(markup)
    return " ".join(parser.parts)


def _elements(markup: str, tag: str) -> list[str]:
    pattern = rf"<(?:[\w-]+:)?{tag}(?:\s[^<>]*)?(?<!/)>(.*?)</(?:[\w-]+:)?{tag}\s*>"
    found = re.findall(pattern, markup, re.S | re.I)
    return [" ".join(html.unescape(re.sub(r"<[^<>]*>", " ", value)).split()) for value in found]


def _decode(data: bytes) -> str:
    declared = re.match(rb"<\?xml[^>]*encoding=[\"']([\w.-]+)", data[:200])
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode(declared.group(1).decode() if declared else "utf-8-sig", errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _year(values: Iterable[str]) -> int | None:
    for value in values:
        match = re.search(r"(?<!\d)(?:19|20)\d\d(?!\d)", value)
        if match:
            return int(match.group())
    return None


def _book(title: str, authors: list[str], year: int | None, numbers: list[str], text: str) -> dict[str, Any]:
    words = text.split()
    third = len(words) // 3
    return {
        "title": title,
        "authors": authors,
        "year": year,
        "isbn": list(dict.fromkeys([*numbers, *isbns(text[:30_000])])),
        "text": "ok" if words else "unknown",
        "sketch": sketch(" ".join(words[third : min(2 * third, third + MIDDLE_WORDS)])),
    }


def read_epub(path: Path) -> dict[str, Any]:
    """Read an EPUB with the standard library, up to the byte cap."""
    with zipfile.ZipFile(path) as archive:
        budget = [BYTE_CAP]

        def read(name: str) -> str:
            with archive.open(name) as member:
                data = member.read(budget[0])
            budget[0] -= len(data)
            return _decode(data)

        container = read("META-INF/container.xml")
        root = html.unescape(re.search(r"full-path\s*=\s*[\"']([^\"']+)", container).group(1))
        package = read(root)
        items = {}
        for tag in re.findall(r"<(?:[\w-]+:)?item\s[^<>]*>", package):
            attributes = dict(re.findall(r"([\w-]+)\s*=\s*\"([^\"]*)\"", tag))
            attributes |= dict(re.findall(r"([\w-]+)\s*=\s*'([^']*)'", tag))
            items[attributes.get("id")] = attributes.get("href", "")
        texts = []
        for reference in re.findall(r"<(?:[\w-]+:)?itemref\s[^<>]*?idref\s*=\s*[\"']([^\"']+)", package):
            href = urllib.parse.unquote(html.unescape(items.get(reference, "")))
            name = posixpath.normpath(posixpath.join(posixpath.dirname(root), href))
            if href and budget[0] > 0 and name in archive.namelist():
                texts.append(plain_text(read(name)))
        head = package[:HEAD]
        identifiers = [valid_isbn(re.sub(r"(?i)^(urn:)?isbn:", "", v)) for v in _elements(head, "identifier")]
        return _book(
            next(iter(_elements(head, "title")), ""),
            [name for name in _elements(head, "creator") if name],
            _year(_elements(head, "date")),
            [value for value in identifiers if value],
            " ".join(texts),
        )


def read_fb2(path: Path) -> dict[str, Any]:
    """Read a FictionBook file with the standard library, up to the byte cap."""
    with path.open("rb") as handle:
        markup = _decode(handle.read(BYTE_CAP))
    head = markup[:HEAD]
    info = next(iter(re.findall(r"<title-info>.*?</title-info>", head, re.S)), "")
    published = next(iter(re.findall(r"<publish-info>.*?</publish-info>", head, re.S)), "")
    authors = []
    for author in re.findall(r"<author>(.*?)</author>", info, re.S):
        names = [next(iter(_elements(author, tag)), "") for tag in ("first-name", "middle-name", "last-name")]
        authors.append(" ".join(name for name in names if name))
    body = markup[markup.find("<body") :] if "<body" in markup else ""
    return _book(
        next(iter(_elements(info, "book-title")), ""),
        [name for name in authors if name],
        _year(_elements(published, "year")),
        [value for value in map(valid_isbn, _elements(published, "isbn")) if value],
        plain_text(body.split("<binary", 1)[0]),
    )


READERS = {".pdf": read_pdf, ".epub": read_epub, ".fb2": read_fb2}


def record(path: str) -> dict[str, Any]:
    """Return the record of one file; a file that cannot be read gets an `error`."""
    logging.disable(logging.WARNING)
    reader = READERS.get(Path(path).suffix.lower())
    if reader is None:
        return {"path": path, "text": "unknown"}
    try:
        return {"path": path, **reader(Path(path))}
    except Exception as error:  # noqa: BLE001 - one broken file must not fail the run
        return _failed(path, f"{type(error).__name__}: {error}")


def _failed(path: str, reason: str) -> dict[str, Any]:
    return {"path": path, "text": "unknown", "error": " ".join(reason.split())[:200]}


def records(paths: Sequence[str]) -> Iterator[dict[str, Any]]:
    """Read the files in parallel; a file that kills its process is reported and the others are read again."""
    remaining = list(paths)
    workers = PROCESSES
    while remaining:
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {path: pool.submit(record, path) for path in remaining}
            broken = []
            for path, future in futures.items():
                try:
                    yield future.result()
                except concurrent.futures.process.BrokenProcessPool:
                    broken.append(path)
        if broken and workers == 1:
            # One process at a time: the first unfinished file is the one that killed it.
            yield _failed(broken.pop(0), "the reading process died")
        remaining, workers = broken, 1


def main() -> None:
    """Print one record per line."""
    for item in records(json.load(sys.stdin)):
        print(json.dumps(item), flush=True)


if __name__ == "__main__":
    main()
