"""Markdown and source code as HTML."""

from __future__ import annotations

import dataclasses
import html
from collections.abc import Callable
from typing import Any

import markdown
from pygments import highlight as pygments_highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_for_filename
from pygments.util import ClassNotFound

from azvedi.checks import links as checked

_EXTENSIONS = (
    "attr_list",
    "def_list",
    "footnotes",
    "md_in_html",
    "sane_lists",
    "tables",
    "toc",
    "pymdownx.betterem",
    "pymdownx.highlight",
    "pymdownx.superfences",
    "pymdownx.tasklist",
    "pymdownx.tilde",
)
_STYLES = (("light", "friendly"), ("dark", "monokai"))


@dataclasses.dataclass(frozen=True)
class Page:
    """A rendered Markdown text and its table of contents; `contents` is empty when there is no heading."""

    body: str
    contents: str


def page(text: str) -> Page:
    """Render a Markdown text; heading anchors follow the rule `azvedi check` holds links to."""
    converter = markdown.Markdown(extensions=list(_EXTENSIONS), extension_configs=_settings(_anchors()))
    body = converter.convert(text)
    return Page(body, converter.toc if converter.toc_tokens else "")


def code(text: str, filename: str) -> str:
    """Highlight source code by its file name, with line numbers."""
    try:
        lexer = get_lexer_for_filename(filename, stripnl=False)
    except ClassNotFound:
        lexer = TextLexer(stripnl=False)
    return pygments_highlight(text, lexer, HtmlFormatter(cssclass="highlight", linenos="table"))


def stylesheet() -> str:
    """Return the colours of highlighted code for the light and the dark theme."""
    return "\n".join(
        f"@media (prefers-color-scheme: {scheme}) {{\n{HtmlFormatter(style=style).get_style_defs('.highlight')}\n}}"
        for scheme, style in _STYLES
    )


def _anchors() -> Callable[[str, str], str]:
    """Return a slug function for one document: GitHub numbers a repeated anchor `-1`, `-2`."""
    taken: set[str] = set()

    def slug(heading: str, _separator: str) -> str:
        base = found = checked.heading_slug(heading)
        number = 0
        while found in taken:
            number += 1
            found = f"{base}-{number}"
        taken.add(found)
        return found

    return slug


def _diagram(source: str, *_: object, **__: object) -> str:
    """Keep a `mermaid` block as its source, which the browser draws; the other arguments are superfences'."""
    return f'<div class="mermaid">{html.escape(source)}</div>'


def _settings(slug: Callable[[str, str], str]) -> dict[str, dict[str, Any]]:
    return {
        "toc": {"permalink": True, "slugify": slug},
        "pymdownx.highlight": {"css_class": "highlight", "guess_lang": False},
        "pymdownx.tasklist": {"custom_checkbox": False},
        "pymdownx.superfences": {"custom_fences": [{"name": "mermaid", "class": "mermaid", "format": _diagram}]},
    }
