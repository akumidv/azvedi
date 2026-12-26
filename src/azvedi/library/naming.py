"""Titles, keys, years and ISBNs of proposed works."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection, Sequence

KEY_LIMIT = 60
SHORTEST_TITLE = 4
CYRILLIC = str.maketrans(
    dict(
        zip(
            "абвгдежзийклмнопрстуфхцчшщъыьэюяёіїєґ",
            (
                "a",
                "b",
                "v",
                "g",
                "d",
                "e",
                "zh",
                "z",
                "i",
                "y",
                "k",
                "l",
                "m",
                "n",
                "o",
                "p",
                "r",
                "s",
                "t",
                "u",
                "f",
                "h",
                "ts",
                "ch",
                "sh",
                "sch",
                "",
                "y",
                "",
                "e",
                "yu",
                "ya",
                "e",
                "i",
                "yi",
                "ye",
                "g",
            ),
            strict=True,
        )
    )
)
_FILE_NAME_LIKE = re.compile(r"\.(pdf|docx?|dvi|tex|indd|qxd|qxp|epub|pptx?|rtf|odt|fm|p65|ps)$", re.IGNORECASE)
_NAME_SUFFIXES = frozenset({"jr", "sr", "phd", "ii", "iii", "iv"})
_INITIALS = re.compile(r"(\w\.[\s-]?)+\w?|\w")
_YEAR = re.compile(r"(?<!\d)(?:19|20)\d\d(?!\d)")


def slug(value: str) -> str:
    """Return the value as lower-case ASCII words joined by `-`."""
    # Cyrillic goes first: NFKD would split the breve off a composed short i and lose the letter.
    text = unicodedata.normalize("NFC", value).casefold().translate(CYRILLIC)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char) and char not in "'\u2019")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def surname(author: str) -> str:
    """Return the family name from `John C. Hull`, `Hull, John C.` or `Иванов И.И.`."""
    words = author.partition(",")[0].split()
    full = [w for w in words if not _INITIALS.fullmatch(w) and w.casefold().strip(".") not in _NAME_SUFFIXES]
    return (full or words or [""])[-1]


def key(title: str, authors: Sequence[str], year: int | None, taken: Collection[str]) -> str:
    """Return a new key `<surname>-<title>-<year>`, at most 60 characters and not in `taken`."""
    head = "-".join(part for part in (slug(surname(authors[0])) if authors else "", slug(title)) if part)
    tail = str(year) if year else ""
    number = 1
    while True:
        suffix = "-".join(part for part in (tail, str(number) if number > 1 else "") if part)
        room = KEY_LIMIT - len(suffix) - 1 if suffix else KEY_LIMIT
        candidate = "-".join(part for part in (_cut(head or "work", room), suffix) if part)
        if candidate not in taken:
            return candidate
        number += 1


def _cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit + 1]
    return (cut.rsplit("-", 1)[0] if "-" in cut else text[:limit]).strip("-")


def title(metadata: str, stem: str) -> str:
    """Return the title of the metadata, or the cleaned file name when that title is empty or junk."""
    value = " ".join(metadata.split())
    folded = value.casefold()
    junk = (
        len(value) < SHORTEST_TITLE
        or folded.startswith(("untitled", "microsoft word -", "microsoft powerpoint -"))
        or bool(_FILE_NAME_LIKE.search(value))
        or ("_" in value and " " not in value)
    )
    return clean_name(stem) if junk else value


def clean_name(stem: str) -> str:
    """Return a file name as words: no leading date stamp, no underscores."""
    value = unicodedata.normalize("NFC", stem).replace("_", " ")
    value = re.sub(r"^\s*\d{6,8}[\s.-]*", "", value)
    return " ".join(value.split()).strip(" -.") or stem


def year_in_name(stem: str, latest: int) -> int | None:
    """Return the last plausible year written in a file name."""
    years = [int(match) for match in _YEAR.findall(stem) if int(match) <= latest]
    return years[-1] if years else None


def isbn13(value: str) -> str:
    """Return an ISBN-10 or ISBN-13 as 13 digits, or an empty string when it is not a valid ISBN."""
    text = re.sub(r"[\s\-\u2013]|^(urn:)?isbn:?", "", value.strip(), flags=re.IGNORECASE).upper()
    if re.fullmatch(r"\d{9}[\dX]", text):
        total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(text))
        if total % 11:
            return ""
        body = "978" + text[:9]
        return body + str(-_weighted(body) % 10)
    if re.fullmatch(r"97[89]\d{10}", text) and not _weighted(text) % 10:
        return text
    return ""


def _weighted(digits: str) -> int:
    return sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(digits))
