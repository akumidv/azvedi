"""What the articles rest on: their source keys, the evidence of their claims and what has no key.

Authority tiers of a web host need a table of hosts, which is the project's knowledge: none is given. The rungs
R0 to R5 of design §8 are recorded nowhere yet, so the evidence levels E1 to E6 are counted: as the plans
announce them and as the stamps accepted them.
"""

from __future__ import annotations

import collections
import dataclasses
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from azvedi.contract import markers, skeleton, study, units
from azvedi.review import records
from azvedi.sources import grammar, library, numbered

_URL = re.compile(r"https?://(?:[^\s<>()\[\]`\"']|\([^\s()]*\))+")
_CODE_SPAN = re.compile(r"`[^`]*`")
_ITEM = re.compile(r"\s*(?:[-*+]|\d{1,3}[.)])\s")
_NOTE = "not counted: authority tiers (the table of hosts is the project's) and the rungs R0-R5 (no record holds them)"


@dataclasses.dataclass(frozen=True)
class KeyUse:
    """One key in one article; `label` is the not-read word of its entry in the sources list."""

    unit: str
    key: str
    scheme: str
    citations: int
    malformed: bool
    label: str = ""


@dataclasses.dataclass(frozen=True)
class BareAddress:
    """A web address of an article that no source key stands for; `file` is the article from the project root."""

    unit: str
    file: str
    line: int
    address: str


@dataclasses.dataclass(frozen=True)
class Coverage:
    """What all the articles rest on."""

    articles: int
    keys: tuple[KeyUse, ...]
    bare: tuple[BareAddress, ...]
    planned: Mapping[str, int]
    accepted: Mapping[str, int]
    labelled: Mapping[str, int]  # entries of the sources lists by their not-read word


def collect(root: Path, contract: study.Contract) -> Coverage:
    """Read every unit's article, plan and stamp."""
    keys: list[KeyUse] = []
    bare: list[BareAddress] = []
    planned: collections.Counter[str] = collections.Counter()
    accepted: collections.Counter[str] = collections.Counter()
    labelled: collections.Counter[str] = collections.Counter()
    seen: set[Path] = set()
    for unit in units.discover(root, contract):
        if unit.article in seen:
            continue
        seen.add(unit.article)
        try:
            text = unit.article.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise ValueError(f"{unit.article} cannot be read: {error}") from error
        entries = numbered.entries(text, contract)
        labelled.update(entry.label for entry in entries if entry.label)
        keys += _keys(unit.id, text, entries)
        bare += _bare(unit.id, unit.article.relative_to(root).as_posix(), text, entries)
        if plan := skeleton.load(unit.data):
            planned.update(claim.planned_evidence for claim in plan.claims)
        if unit.data.is_file() and (review := records.load_review(unit.data)):
            accepted.update(row.evidence for row in review.evidence)
    return Coverage(len(seen), tuple(keys), tuple(bare), dict(planned), dict(accepted), dict(labelled))


def document(coverage: Coverage) -> dict[str, object]:
    """The report as one document."""
    used = {scheme: [use for use in coverage.keys if use.scheme == scheme] for scheme in grammar.SCHEMES}
    schemes = [
        {
            "scheme": scheme,
            "keys": len({use.key.casefold() for use in uses}),
            "citations": sum(use.citations for use in uses),
            "articles": len({use.unit for use in uses}),
        }
        for scheme, uses in used.items()
        if uses
    ]
    return {
        "schema": 1,
        "report": "sources",
        "articles": coverage.articles,
        "articles_with_keys": len({use.unit for use in coverage.keys}),
        "schemes": schemes,
        "planned_evidence": dict(sorted(coverage.planned.items())),
        "accepted_evidence": dict(sorted(coverage.accepted.items())),
        "malformed": [{"unit": use.unit, "key": use.key} for use in coverage.keys if use.malformed],
        "bare_addresses": [dataclasses.asdict(address) for address in coverage.bare],
        "not_read": dict(sorted(coverage.labelled.items())),
        "notes": [_NOTE],
    }


def text(report: Mapping[str, object]) -> list[str]:
    """The report as lines."""
    lines = [f"articles {report['articles']}, with source keys {report['articles_with_keys']}", "", "keys by scheme"]
    lines += [
        f"  {row['scheme']:<6} keys {row['keys']}, citations {row['citations']}, articles {row['articles']}"
        for row in report["schemes"]
    ]
    for title, name in (("planned", "planned_evidence"), ("accepted by a stamp", "accepted_evidence")):
        counted = ", ".join(f"{level} {count}" for level, count in report[name].items()) or "none"
        lines.append(f"evidence {title}: {counted}")
    marked = ", ".join(f"{label}: {count}" for label, count in report["not_read"].items()) or "none"
    lines.append(f"sources marked as not read: {marked}")
    lines.append(f"malformed keys: {len(report['malformed'])}")
    lines += [f"  {row['unit']}: {row['key']}" for row in report["malformed"]]
    lines.append(f"web addresses without a key: {len(report['bare_addresses'])}")
    lines += [f"  {row['file']}:{row['line']}: {row['address']}" for row in report["bare_addresses"]]
    return lines + [f"note  {note}" for note in report["notes"]]


def _keys(unit: str, text: str, entries: Sequence[numbered.Entry]) -> list[KeyUse]:
    cited = collections.Counter(key for _, key in library.citations(text))
    labels = {key: entry.label for entry in entries if entry.label for key in entry.keys}
    return [
        KeyUse(unit, key, grammar.scheme(key), count, grammar.malformed(key), labels.get(key, ""))
        for key, count in cited.items()
    ]


def _bare(unit: str, file: str, text: str, entries: Sequence[numbered.Entry]) -> list[BareAddress]:
    """The addresses no key stands for.

    A key stands for every address of its own sources entry or list item, and anywhere for the address it names.
    """
    named = {_plain(address) for key in library.cited(text) if (address := grammar.address(key))}
    named |= {_plain(url) for entry in entries if entry.keys for url in _addresses(entry.text)}
    return [
        BareAddress(unit, file, number, url)
        for block in _blocks(text)
        if not (_ITEM.match(block[0][1]) and any(grammar.BACKTICK.search(line) for _, line in block))
        for number, line in block
        for url in _addresses(line)
        if _plain(url) not in named
    ]


def _blocks(text: str) -> list[list[tuple[int, str]]]:
    """The lines outside code fences: a list item with its indented lines together, any other line alone."""
    blocks: list[list[tuple[int, str]]] = []
    in_item = False
    for number, line in markers.prose_lines(text):
        if in_item and line[:1].isspace() and line.strip() and not _ITEM.match(line):
            blocks[-1].append((number, line))
            continue
        in_item = bool(_ITEM.match(line))
        blocks.append([(number, line)])
    return blocks


def _addresses(line: str) -> list[str]:
    return [url.rstrip(".,;:!?*_") for url in _URL.findall(_CODE_SPAN.sub(" ", line))]


def _plain(url: str) -> str:
    """An address as it is compared: without the protocol, `www.`, a closing slash and letter case."""
    return url.casefold().partition("://")[2].removeprefix("www.").rstrip("/")
