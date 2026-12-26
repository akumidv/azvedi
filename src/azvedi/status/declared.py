"""The status an article declares. Derived states need the digest, which a later step adds."""

from __future__ import annotations

import re
import unicodedata

from azvedi.contract import markers, study

UNMARKED = "unmarked"
MALFORMED = "malformed"


def status_lines(text: str, contract: study.Contract) -> list[markers.Part]:
    """List the article's status lines outside code fences."""
    aliases = {"status": contract.markers.get("status", ())}
    return markers.parts(text, aliases)


def declared(text: str, contract: study.Contract) -> str:
    """Return `draft`, `verified`, `unmarked` or `malformed`."""
    lines = status_lines(text, contract)
    if not lines:
        return UNMARKED
    if len(lines) > 1:
        return MALFORMED
    for status, word in contract.status_words.items():
        folded = unicodedata.normalize("NFC", word).casefold()
        if re.match(re.escape(folded) + r"(?!\w)", lines[0].text):
            return status
    return MALFORMED
