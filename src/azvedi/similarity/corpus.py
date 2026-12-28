"""The text of an article as similarity compares it: its prose, without what a tool wrote, code and link targets."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from azvedi.contract import markers, study, units
from azvedi.similarity import port
from azvedi.status import canonical

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_DEFINITION = re.compile(r"^ {0,3}\[[^\]^][^\]]*\]:.*$", re.MULTILINE)  # a footnote `[^1]:` holds prose and stays
_TARGET = re.compile(r"\]\((?:[^()\n]|\([^()\n]*\))*\)")
_ADDRESS = re.compile(r"<?\bhttps?://[^\s<>()\[\]]+>?")


def read(path: Path, contract: study.Contract) -> str:
    """Return the compared text of an article or a draft."""
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ValueError(f"{path}: {error.strerror}") from error
    text = canonical.text_of(raw)
    if text is None:
        raise ValueError(f"{path} is not a UTF-8 text")
    return prose(text, contract.markers.get("status", ()))


def prose(text: str, status_aliases: Sequence[str]) -> str:
    """Return the words a reader reads: no status line, generated block, code block, comment or link target."""
    text = canonical.without_generated(canonical.without_status_line(text, status_aliases))
    lines = markers.prose_lines(canonical.markdown(text))
    kept = _COMMENT.sub(" ", "\n".join(line for _, line in lines))
    return _ADDRESS.sub(" ", _TARGET.sub("]", _DEFINITION.sub("", kept)))


def units_of(found: Sequence[units.Unit], contract: study.Contract) -> list[port.Document]:
    """Read the article of every unit of kind `unit`; sections and themes are no candidates."""
    return [port.Document(unit.id, read(unit.article, contract)) for unit in found if unit.kind == "unit"]
