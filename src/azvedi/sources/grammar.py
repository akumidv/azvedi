"""The one source-key grammar: the schemes a citation names and the form of each (design §8, spec R8)."""

from __future__ import annotations

import re

SCHEMES = ("doi", "arxiv", "ssrn", "git", "web", "lib", "wiki")

GRAMMAR: dict[str, re.Pattern[str]] = {
    "doi": re.compile(r"^10\.\d{4,9}/(?:[^\s()]*|(?:[^\s()]|\([^()\s]+\))+)$"),
    "arxiv": re.compile(r"^(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?$"),
    "ssrn": re.compile(r"^\d{6,8}$"),
    "git": re.compile(r"^[\w.-]+/[\w.-]+@[0-9a-f]{7,40}$"),
    "web": re.compile(r"^[\w.-]+\.[a-z]{2,}/[\w./%~-]+$", re.I),
    "lib": re.compile(r"^[\w.\-]+(@[\w\-]+)?$"),
    "wiki": re.compile(r"^\d{5,12}$"),
}

KEY = re.compile(r"(?:" + "|".join(SCHEMES) + r"):[^\s`]+")
BACKTICK = re.compile(r"`(" + KEY.pattern + r")`")


def scheme(key: str) -> str:
    """The scheme of a key; a key that names none keeps its whole text."""
    return key.partition(":")[0]


def named(key: str) -> bool:
    """Say whether the text is a key of a known scheme, whatever its form."""
    return scheme(key) in SCHEMES


def is_lib(key: str) -> bool:
    """Say whether a key names a book of the local library."""
    return scheme(key) == "lib"


def bare(key: str) -> str:
    """The value of a `lib:` key without its prefix; any other key keeps its text."""
    return key.removeprefix("lib:")


def malformed(key: str) -> bool:
    """Say whether a cited key is a broken one: its scheme's form does not match and it still means a source.

    A `git:` or `web:` text may be ordinary prose: it counts as a key only when it names a repository
    (`git:org/repo`, broken without a commit) or a page (a host with a dot and a path). `git:rebase` and a bare
    domain (`web:vectorbt.dev`) are no defects. An unknown scheme is no key.
    """
    scheme, _, value = key.partition(":")
    form = GRAMMAR.get(scheme)
    if form is None or form.match(value):
        return False
    if scheme == "git":
        return "/" in value
    return scheme != "web" or ("." in value and "/" in value)


def address(key: str) -> str | None:
    """Return the electronic address a key names, built from its scheme and id; None for a key with no page.

    A `lib:` or `wiki:` key names a book or a page that has no public address of its own; none is invented.
    """
    scheme, _, ident = key.partition(":")
    if scheme in ("lib", "wiki"):
        return None
    if scheme == "doi":
        return f"https://doi.org/{ident}"
    if scheme == "arxiv":
        return f"https://arxiv.org/abs/{ident}"
    if scheme == "ssrn":
        return f"https://ssrn.com/abstract={ident}"
    if scheme == "git":
        return f"https://github.com/{ident.partition('@')[0]}"
    return f"https://{ident}"
