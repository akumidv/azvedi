"""Source keys cited by an article and the text of their local copies."""

from __future__ import annotations

import dataclasses
import hashlib
import html.parser
import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.contract import markers, schema, study
from azvedi.library import keys as book_keys
from azvedi.library import text as book_text
from azvedi.sources import grammar

_PDF_TIMEOUT = 300


@dataclasses.dataclass(frozen=True)
class Copy:
    """A verified local copy of a source; a book of the local library also carries its shelf."""

    key: str
    path: Path
    sha256: str
    shelf: book_keys.Shelf | None = None


def citations(text: str) -> list[tuple[int, str]]:
    """List `(line, key)` of every source key an article writes in backticks."""
    return [(number, key) for number, line in markers.prose_lines(text) for key in grammar.BACKTICK.findall(line)]


def cited(text: str) -> list[str]:
    """List the source keys an article writes in backticks, in order of first use."""
    return list(dict.fromkeys(key for _, key in citations(text)))


def copies(
    keys: Sequence[str], root: Path, contract: study.Contract, shelf: book_keys.Shelf | None = None
) -> dict[str, Copy]:
    """Return the usable copies by key; a copy whose bytes differ from its record is an error.

    With a shelf, `lib:` keys are books of the local library; every other key is looked up in the manifest.
    """
    books = [key for key in keys if shelf and grammar.is_lib(key)]
    found = {key: copy for key in books if (copy := _book(key, shelf)) is not None}
    manifest = root / contract.sources.manifest
    if not manifest.is_file():
        return found
    rows = {row["key"].casefold(): row for row in json.loads(manifest.read_text(encoding="utf-8")) if row.get("path")}
    for key in keys:
        if key in books:
            continue
        row = rows.get(key.casefold())
        path = manifest.parent / row["path"] if row else None
        if row is None or path is None or not path.is_file():
            continue
        sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        if sha256 != row["sha256"]:
            raise schema.RecordError(f"the copy of {key} at {path} differs from the manifest: its sha256 is {sha256}")
        found[key] = Copy(key, path, sha256)
    return {key: found[key] for key in keys if key in found}


def found(keys: Sequence[str], root: Path, contract: study.Contract, environ: Mapping[str, str]) -> dict[str, Copy]:
    """Return the usable copies by key, looking `lib:` keys up in the library of this machine when it has one."""
    shelf = book_keys.shelf(environ) if any(grammar.is_lib(key) for key in keys) else None
    return copies(keys, root, contract, shelf)


def _book(key: str, shelf: book_keys.Shelf) -> Copy | None:
    match = book_keys.lookup(shelf.listed, key)
    try:
        copy = book_keys.first_copy(match, shelf.machine) if match else None
    except schema.RecordError as error:
        raise schema.RecordError(f"the copy of {key}: {error}") from error
    if copy is None:
        return None
    file, path = copy
    return Copy(key, path, file.sha256, shelf)


def text_of(copy: Copy, pdf_text: Sequence[str]) -> str:
    """Return the readable text of a copy; a PDF goes through the contract's command, a book through the index.

    A `git:` copy is one file of a repository and is given as it is: markup inside code is part of the code.
    """
    if copy.shelf:
        return _book_text(copy, copy.shelf)
    raw = copy.path.read_bytes()
    if raw.startswith(b"%PDF"):
        if not pdf_text:
            raise schema.RecordError(f"{copy.key} is a PDF, and {study.FILE_NAME} has no sources.pdf_text command")
        done = subprocess.run(
            [*pdf_text, str(copy.path)], capture_output=True, text=True, timeout=_PDF_TIMEOUT, check=False
        )
        if done.returncode or not done.stdout.strip():
            raise schema.RecordError(f"no text from the PDF of {copy.key}: {done.stderr.strip()[-300:]}")
        return done.stdout
    text = raw.decode("utf-8", errors="replace")
    if grammar.scheme(copy.key) == "git" or not is_page(text):
        return text
    return visible(text)


def write_pack(texts: Mapping[str, str], folder: Path, notes: Sequence[str] = ()) -> None:
    """Write the `sources/` folder an engine works in: numbered files and an INDEX.md ending in `notes`."""
    folder.mkdir(parents=True)
    index = ["# Sources: key = file"]
    for number, (key, text) in enumerate(texts.items(), 1):
        name = f"{number:02}.txt"
        (folder / name).write_text(text, encoding="utf-8")
        index.append(f"- `{key}` = {name}")
    (folder / "INDEX.md").write_text("\n".join([*index, *notes]) + "\n", encoding="utf-8")


def is_page(text: str) -> bool:
    """Say whether a text is the markup of a page."""
    return re.search(r"<(?:html|body|article|p|div)\b", text, re.IGNORECASE) is not None


def visible(text: str) -> str:
    """Return the text of markup without its tags, scripts and styles."""
    reader = _Text()
    reader.feed(text)
    reader.close()  # text after the last tag is held back until then
    return re.sub(r"\n\s*\n\s*", "\n\n", "".join(reader.pieces)).strip() + "\n"


def _book_text(copy: Copy, shelf: book_keys.Shelf) -> str:
    """Return the whole text of a library book with a line before every page, indexing the file when needed."""
    book_text.ensure(shelf.database, book_text.Job(copy.key, copy.sha256, (copy.path,)), shelf.machine.page_text)
    unit = book_text.unit_of(copy.path.suffix.lower().removeprefix("."))
    return book_text.marked(book_text.pages(shelf.database, copy.sha256), unit)


class _Text(html.parser.HTMLParser):
    """Collect the visible text of a page."""

    _HIDDEN = frozenset({"script", "style", "noscript", "svg", "head"})
    _BREAKS = frozenset({"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "section", "title"})

    def __init__(self) -> None:
        super().__init__()
        self.pieces: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        del attrs
        self._hidden_depth += tag in self._HIDDEN
        if tag in self._BREAKS:
            self.pieces.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._HIDDEN and self._hidden_depth:
            self._hidden_depth -= 1
        if tag in self._BREAKS:
            self.pieces.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self.pieces.append(data)
