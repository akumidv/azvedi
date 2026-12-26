"""Checks of the source keys an article cites: malformed forms, and the `lib:` keys against this machine's catalogue."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from azvedi.checks.finding import Finding
from azvedi.library import keys
from azvedi.sources import grammar, library


def findings(
    articles: Mapping[str, Path], environ: Mapping[str, str], counts: dict[str, int] | None = None
) -> list[Finding]:
    """Report malformed keys, unknown keys and proposed works; `articles` maps the name shown to the file.

    `lib:` keys keep their own rules: the catalogue decides on them, below. Without a library on this machine
    they cannot be checked: one note says how many were left out.
    """
    cited, found = _scan(articles)
    if counts is not None:
        counts["keys"] += len({key for _, _, key in cited})
    if not cited:
        return found
    shelf = keys.shelf(environ)
    if shelf is None:
        count = len({key for _, _, key in cited})
        found.append(Finding("library", 0, f"{count} `lib:` key(s) skipped: no library on this machine", is_note=True))
    else:
        found += _looked_up(cited, shelf)
    return found


def _scan(articles: Mapping[str, Path]) -> tuple[list[tuple[str, int, str]], list[Finding]]:
    """Split the cited keys into `lib:` ones, for the catalogue, and the malformed ones of the other schemes."""
    cited = []
    found = []
    for name, article in articles.items():
        for number, key in library.citations(article.read_text(encoding="utf-8")):
            if grammar.is_lib(key):
                cited.append((name, number, key))
            elif grammar.malformed(key):
                scheme = grammar.scheme(key)
                found.append(Finding(name, number, f"the source key `{key}` does not match the {scheme}: form"))
    return cited, found


def _looked_up(cited: list[tuple[str, int, str]], shelf: keys.Shelf) -> list[Finding]:
    """Look every `lib:` key up in the catalogue; a missing key fails and a proposed work is a note."""
    found = []
    for name, number, key in cited:
        match = keys.lookup(shelf.listed, key)
        if match is None:
            found.append(Finding(name, number, f"the library catalogue has no key `{key}`"))
        elif match.work.state == "proposed":
            note = f"`{key}` cites a work that is still proposed: its key may change"
            found.append(Finding(name, number, note, is_note=True))
    return found
