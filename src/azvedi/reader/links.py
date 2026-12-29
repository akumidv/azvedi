"""Turn the relative links of a rendered page into the reader's addresses (R56.2)."""

from __future__ import annotations

import html
import posixpath
import re
import urllib.parse

from azvedi.checks import links as checked
from azvedi.reader import files, tree

# Only attributes inside real tags: the text of code is escaped, so a link written there is no tag.
_TAG = re.compile(r"<[a-zA-Z](?:[^<>\"']|\"[^\"]*\"|'[^']*')*>")
_ATTRIBUTE = re.compile(r"(?<![\w-])(href|src)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.IGNORECASE)
_ELSEWHERE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//|/|#|\?")


def rewrite(page: str, folder: str, project: tree.Project) -> str:
    """Rewrite the links of the HTML of a document that lies in `folder`, a path from the root.

    A link that leads to nothing the reader shows stays as written.
    """

    def attribute(match: re.Match[str]) -> str:
        name = match[1].lower()
        written = match[2] if match[2] is not None else match[3]
        address = _address(html.unescape(written), name, folder, project)
        return match[0] if address is None else f'{name}="{html.escape(address)}"'

    return _TAG.sub(lambda tag: _ATTRIBUTE.sub(attribute, tag[0]), page)


def _address(url: str, attribute: str, folder: str, project: tree.Project) -> str | None:
    """Return the reader's address of a relative link; None to leave it as written."""
    if not url or _ELSEWHERE.match(url):
        return None
    joined = posixpath.normpath(posixpath.join(folder, checked.location(url)))
    try:
        if joined == "." or files.resolve(joined, project.root).is_dir():
            joined = _page_of(joined, project)
        kind = files.served(joined, project.root, project.folders).kind
    except (files.RefusedError, OSError):
        return None
    quoted = urllib.parse.quote(joined)
    if attribute == "src" or kind in ("picture", "pdf"):
        return f"/raw/{quoted}"
    anchor = url.partition("#")[2]
    return f"/doc/{quoted}" + (f"#{anchor}" if anchor else "")


def _page_of(folder: str, project: tree.Project) -> str:
    """Return the page a link to a folder opens: its unit's article, else its README.md, else its first Markdown."""
    target = project.root if folder == "." else project.root / folder
    for unit in project.found:
        if unit.article.parent == target:
            return unit.article.relative_to(project.root).as_posix()
    pages = sorted(path for path in target.iterdir() if files.kind_of(path.name) == "markdown")
    if not pages:
        raise files.RefusedError
    page = next((path for path in pages if path.name == "README.md"), pages[0])
    return page.relative_to(project.root).as_posix()
