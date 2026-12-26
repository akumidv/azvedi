"""Print the text of one book as JSON lines `{"page": n, "text": ..., "extractor": ...}`, one per page.

Takes one path. A PDF goes through `pdftotext` when it is installed, else pypdf; a page is the page of the file. DjVu
needs `djvutxt`. EPUB and FB2 need the standard library only and have no pages: `page` is the number of the document
part (an item of the EPUB spine, a top-level section of an FB2 body). azvedi runs this file as a command and never
imports it.
"""

from __future__ import annotations

import html
import html.parser
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import zipfile
from collections.abc import Iterator, Sequence
from pathlib import Path

BYTE_CAP = 50_000_000  # decompressed bytes read from one book
CHUNK = 65_536


def read_pdf(path: Path) -> tuple[str, Iterator[str]]:
    """Return the extractor's name and the text of each page of a PDF."""
    if tool := shutil.which("pdftotext"):
        return "pdftotext", _form_fed([tool, "-enc", "UTF-8", str(path), "-"])
    return "pypdf", _pypdf(path)


def read_djvu(path: Path) -> tuple[str, Iterator[str]]:
    """Return the text of each page of a DjVu file."""
    tool = shutil.which("djvutxt")
    if not tool:
        raise ValueError("djvutxt is not installed")
    return "djvutxt", _form_fed([tool, str(path)])


def _form_fed(command: Sequence[str]) -> Iterator[str]:
    """Run a command whose pages end with a form feed and yield them one by one."""
    with (
        tempfile.TemporaryFile() as errors,
        subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors, encoding="utf-8", errors="replace") as tool,
    ):
        rest = ""
        while chunk := tool.stdout.read(CHUNK):
            *pages, rest = (rest + chunk).split("\f")
            yield from pages
        if tool.wait():
            errors.seek(0)
            tail = errors.read().decode("utf-8", errors="replace").strip()[-200:]
            raise ValueError(f"{Path(command[0]).name} failed with exit code {tool.returncode}: {tail}")
        if rest.strip():
            yield rest


def _pypdf(path: Path) -> Iterator[str]:
    from pypdf import PdfReader  # noqa: PLC0415 - only this case needs the package

    reader = PdfReader(path)
    if reader.is_encrypted:
        reader.decrypt("")
    for number in range(len(reader.pages)):
        try:
            yield reader.pages[number].extract_text() or ""
        except Exception:  # noqa: BLE001 - pypdf raises many kinds on a damaged page; the rest still counts
            yield ""


class _Text(html.parser.HTMLParser):
    """Collect visible text; with `sections`, cut it after every top-level `<section>`."""

    _HIDDEN = frozenset({"script", "style", "binary"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.sections: list[str] = []
        self.depth = 0
        self.skipped = 0

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        self.skipped += tag in self._HIDDEN
        self.depth += tag == "section"

    def handle_endtag(self, tag: str) -> None:
        self.skipped -= tag in self._HIDDEN and self.skipped > 0
        if tag == "section" and self.depth:
            self.depth -= 1
            if not self.depth:
                self.cut()

    def handle_data(self, data: str) -> None:
        if not self.skipped:
            self.parts.append(data)

    def cut(self) -> None:
        self.sections.append(self.text())
        self.parts = []

    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


def _decode(data: bytes) -> str:
    declared = re.match(rb"<\?xml[^>]*encoding=[\"']([\w.-]+)", data[:200])
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode(declared.group(1).decode() if declared else "utf-8-sig", errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def _capped(data: bytes, budget: int) -> bytes:
    if len(data) > budget:
        raise ValueError(f"more than {BYTE_CAP} bytes of text when unpacked")
    return data


def read_epub(path: Path) -> tuple[str, Iterator[str]]:
    """Return the text of each item of an EPUB's spine, in reading order."""
    return "epub", _spine(path)


def _spine(path: Path) -> Iterator[str]:
    with zipfile.ZipFile(path) as archive:
        budget = BYTE_CAP

        def read(name: str) -> str:
            nonlocal budget
            with archive.open(name) as member:
                data = _capped(member.read(budget + 1), budget)
            budget -= len(data)
            return _decode(data)

        container = read("META-INF/container.xml")
        root = html.unescape(re.search(r"full-path\s*=\s*[\"']([^\"']+)", container).group(1))
        package = read(root)
        items = {}
        for tag in re.findall(r"<(?:[\w-]+:)?item\s[^<>]*>", package):
            attributes = dict(re.findall(r"([\w-]+)\s*=\s*\"([^\"]*)\"", tag))
            attributes |= dict(re.findall(r"([\w-]+)\s*=\s*'([^']*)'", tag))
            items[attributes.get("id")] = attributes.get("href", "")
        names = set(archive.namelist())
        for reference in re.findall(r"<(?:[\w-]+:)?itemref\s[^<>]*?idref\s*=\s*[\"']([^\"']+)", package):
            href = urllib.parse.unquote(html.unescape(items.get(reference, "")))
            name = posixpath.normpath(posixpath.join(posixpath.dirname(root), href))
            parser = _Text()  # entities a document declares itself are not expanded
            if href and name in names:
                parser.feed(read(name))
                parser.close()
            yield " ".join([*parser.sections, parser.text()]).strip()


def read_fb2(path: Path) -> tuple[str, Iterator[str]]:
    """Return the text of each top-level section of an FB2 file."""
    with path.open("rb") as handle:
        markup = _decode(_capped(handle.read(BYTE_CAP + 1), BYTE_CAP))
    parser = _Text()
    for body in re.findall(r"<body[\s>].*?</body>", markup, re.S):
        # HTMLParser reads what is inside <title> as plain characters, and FB2 puts paragraphs there.
        parser.feed(re.sub(r"</?title(?=[\s/>])[^<>]*>", " ", body))
    parser.close()
    rest = parser.text()
    return "fb2", iter([*parser.sections, rest] if rest else parser.sections)


READERS = {".pdf": read_pdf, ".djvu": read_djvu, ".djv": read_djvu, ".epub": read_epub, ".fb2": read_fb2}


def main() -> None:
    """Print the pages of the file named by the only argument; say why when it cannot be read."""
    path = Path(sys.argv[1]).resolve()
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        sys.exit(f"no text reader for {path.suffix or 'a file without a suffix'}")
    try:
        extractor, pages = reader(path)
        for number, text in enumerate(pages, 1):
            print(json.dumps({"page": number, "text": text, "extractor": extractor}))
    except Exception as error:  # noqa: BLE001 - every failure becomes one line the caller can show
        sys.exit(" ".join(f"{type(error).__name__}: {error}".split())[:300])


if __name__ == "__main__":
    main()
