"""The default ranker: BM25 over the words of the unit texts, with the standard library alone."""

from __future__ import annotations

import collections
import math
import re
import unicodedata
from collections.abc import Sequence

from azvedi.similarity import port

NAME = "bm25"
K1 = 1.2
B = 0.75
DIGITS = 3  # of a printed score; the order is that of the printed scores
_WORD = re.compile(r"[^\W_]+")
_YO = str.maketrans("\N{CYRILLIC SMALL LETTER IO}", "\N{CYRILLIC SMALL LETTER IE}")  # often written without dots


def words(text: str) -> list[str]:
    """Return the whole words of a text in the form they are compared in."""
    return _WORD.findall(unicodedata.normalize("NFC", text).casefold().translate(_YO))


def rank(question: port.Question, documents: Sequence[port.Document]) -> list[port.Proposal]:
    """Rank the documents that share a word with the question; its own unit is left out."""
    others = [document for document in documents if document.unit != question.unit]
    counts = {document.unit: collections.Counter(words(document.text)) for document in others}
    lengths = {unit: found.total() for unit, found in counts.items()}
    average = sum(lengths.values()) / len(lengths) if lengths else 0.0
    spread = collections.Counter(word for found in counts.values() for word in found)
    asked = sorted(set(words(question.text)) & spread.keys())  # sorted: the same sum in every run
    weights = {word: math.log(1 + (len(others) - spread[word] + 0.5) / (spread[word] + 0.5)) for word in asked}
    scored = []
    for unit, found in counts.items():
        if not any(word in found for word in asked):
            continue
        norm = K1 * (1 - B + B * lengths[unit] / average)
        score = sum(weights[word] * found[word] * (K1 + 1) / (found[word] + norm) for word in asked if word in found)
        scored.append((round(score, DIGITS), unit))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [port.Proposal(question.point, unit, score, number, NAME) for number, (score, unit) in enumerate(scored, 1)]
