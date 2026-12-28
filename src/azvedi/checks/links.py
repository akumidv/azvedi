"""Relative links and heading anchors under the GitHub slug rule."""

from __future__ import annotations

import functools
import re
import urllib.parse
from collections.abc import Iterator
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.contract import markers, units

_CODE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
_LINK = re.compile(r"\]\(\s*(<[^>]*>|[^\s()]*(?:\([^\s()]*\)[^\s()]*)*)(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//|/")
_HTML_ID = re.compile(r"<[^>]*\s(?:id|name)=[\"']([^\"']+)[\"']")
_INLINE_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")


def broken_links(path: Path, root: Path, counts: dict[str, int] | None = None) -> Iterator[Finding]:
    """Report every relative link of a Markdown file whose target or anchor does not exist."""
    file = path.relative_to(root).as_posix()
    for number, target in _relative_targets(path):
        if counts is not None:
            counts["links"] += 1
        if problem := _problem(path, target):
            yield Finding(file, number, f"{problem}: {target}")


def linked_folders(path: Path, root: Path) -> set[str]:
    """Return the ids of the folders a page links to, directly or through a file in them."""
    folders = set()
    for _, target in _relative_targets(path):
        destination = (path.parent / location(target)).resolve()
        folder = destination if destination.is_dir() else destination.parent
        if folder.is_relative_to(root):
            folders.add(units.unit_id(folder.relative_to(root).as_posix()))
    return folders


def relative_targets(text: str) -> Iterator[tuple[int, str]]:
    """Yield the line and target of every relative link of a Markdown text, outside code."""
    for number, line in markers.prose_lines(text):
        for match in _LINK.finditer(_CODE.sub("", line)):
            target = match[1].strip("<>")
            if target and not _SCHEME.match(target):
                yield number, target


def _relative_targets(path: Path) -> Iterator[tuple[int, str]]:
    return relative_targets(path.read_text(encoding="utf-8"))


def location(target: str) -> str:
    """The path a link target names, without its anchor and query and with `%` escapes read."""
    return urllib.parse.unquote(target.partition("#")[0].partition("?")[0])


def _problem(path: Path, target: str) -> str:
    """Return what is wrong with the link, or an empty string."""
    named, anchor = location(target), target.partition("#")[2]
    destination = path.parent / named if named else path
    if not destination.exists():
        return "missing link target"
    if anchor and destination.suffix == ".md" and urllib.parse.unquote(anchor) not in anchors(destination.resolve()):
        return "missing anchor"
    return ""


@functools.cache
def anchors(path: Path) -> frozenset[str]:
    """Return every anchor a Markdown file offers."""
    found: set[str] = set()
    for _, line in markers.prose_lines(path.read_text(encoding="utf-8")):
        found.update(_HTML_ID.findall(line))
        if match := markers.HEADING.match(line):
            base = slug = heading_slug(match[2])
            repeat = 0
            while slug in found:
                repeat += 1
                slug = f"{base}-{repeat}"
            found.add(slug)
    return frozenset(found)


def heading_slug(heading: str) -> str:
    """Return GitHub's anchor for a heading text."""
    text = _INLINE_LINK.sub(r"\1", heading.strip().rstrip("#").strip())
    text = re.sub(r"<[^>]+>", "", text).replace("`", "").replace("*", "")
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")
