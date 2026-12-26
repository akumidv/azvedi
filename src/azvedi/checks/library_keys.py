"""Checks of the `lib:` keys an article cites, against this machine's catalogue."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.library import keys
from azvedi.sources import library


def findings(
    articles: Mapping[str, Path], environ: Mapping[str, str], counts: dict[str, int] | None = None
) -> list[Finding]:
    """Report unknown keys and proposed works; `articles` maps the name shown to the file.

    Without a library on this machine the keys cannot be checked: one note says how many were left out.
    """
    cited = [
        (name, number, key)
        for name, article in articles.items()
        for number, key in library.citations(article.read_text(encoding="utf-8"))
        if key.startswith("lib:")
    ]
    if counts is not None:
        counts["keys"] += len({key for _, _, key in cited})
    if not cited:
        return []
    shelf = keys.shelf(environ)
    if shelf is None:
        count = len({key for _, _, key in cited})
        return [Finding("library", 0, f"{count} `lib:` key(s) skipped: no library on this machine", is_note=True)]
    found = []
    for name, number, key in cited:
        match = keys.lookup(shelf.listed, key)
        if match is None:
            found.append(Finding(name, number, f"the library catalogue has no key `{key}`"))
        elif match.work.state == "proposed":
            note = f"`{key}` cites a work that is still proposed: its key may change"
            found.append(Finding(name, number, note, is_note=True))
    return found
