"""One kind of `azvedi work` done by an engine: its folder, its steps and the check of its quotes."""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable, Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import Any

from azvedi import adapter
from azvedi.contract import schema, study
from azvedi.sources import library

_WRAPPED = re.compile(r"(?<=\w)-[ \t]*\r?\n[ \t]*(?=\w)")  # a word hyphenated at a line end
_STEP = (
    "\n\n# The task\n\n{brief}\n\n# This step\n\n{step}\n\nWrite your answer in the language with code `{language}`.\n"
)
_WHOLE = "Files in your folder: {files}. Do the whole task now."
_FIRST = (
    "Do the first step only: write your own list. The plan is not in your folder yet. Files in your folder: {files}."
)
_SECOND = """The plan is in your folder now: {files}. Do the second step: compare it with your own list.

Write your answer in the language with code `{language}`."""
_SOURCE_BLOCK = """

End your reply with one JSON block of exactly this shape, and nothing after it:

```json
{"schema": 1,
 "row": [{"statement": "...", "key": "a key of sources/INDEX.md", "place": "page, section or equation",
          "quote": "the words as the file has them"}],
 "not_found": [{"statement": "...", "searched": "the words you searched for"}]}
```
"""
_RETRY = """The JSON block does not fit: {problem}

Reply with the corrected JSON block only. Change the form, not what you found."""


@dataclasses.dataclass(frozen=True)
class Task:
    """What an engine is given, all of it read and checked before any call.

    Files are `(project path, file)`; `second` is given only in the second step of `gap-check`; `texts` holds
    the text of each source key's copy.
    """

    kind: str
    brief: str
    files: tuple[tuple[str, Path], ...] = ()
    second: tuple[tuple[str, Path], ...] = ()
    texts: Mapping[str, str] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class Answer:
    """The output of the command and whether every quote in it was found in its copy."""

    text: str
    is_quoted: bool = True


def build(task: Task, folder: Path) -> None:
    """Make the folder an engine works in: the files under their project paths and `sources/` when there are any."""
    folder.mkdir()
    if task.texts:
        library.write_pack(task.texts, folder / "sources")
    _copy(task.files, folder)


def size_line(folder: Path, engine: study.Engine) -> str:
    """Say which engine runs, with which model and effort, and how large its folder is."""
    files = [path for path in folder.rglob("*") if path.is_file()]
    kilobytes = sum(path.stat().st_size for path in files) / 1024
    return (
        f"{engine.name}: model {engine.model}, effort {engine.effort or 'default'}; "
        f"work folder {len(files)} files, {kilobytes:.0f} KB"
    )


def answer(task: Task, session: adapter.Session, language: str, tell: Callable[[str], None]) -> Answer:
    """Run the steps of the kind in one session and return the output; the project is not touched."""
    page = resources.files("azvedi") / "method" / "briefs" / f"{task.kind}.md"
    instructions = page.read_text(encoding="utf-8")
    name = session.engine.name
    listed = ", ".join(path for path, _ in task.files) or "none"
    step = (_FIRST if task.kind == "gap-check" else _WHOLE).format(files=listed)
    if task.texts:
        step += " The sources are in `sources/`."
    prompt = instructions + _STEP.format(brief=task.brief, step=step, language=language)
    if task.kind == "source-search":
        prompt += _SOURCE_BLOCK
    tell(f"{name}: working")
    first = session.ask(prompt)
    if task.kind == "source-search":
        return _checked(session, first, task.texts, tell)
    if task.kind != "gap-check":
        return Answer(first.rstrip("\n") + "\n")
    folder = session.work / "copy"
    _copy(task.second, folder)
    tell(f"{name}: comparing with the plan")
    second = session.ask(_SECOND.format(files=", ".join(path for path, _ in task.second), language=language))
    return Answer(
        f"## First step: own list\n\n{first.strip()}\n\n## Second step: comparison with the plan\n\n{second.strip()}\n"
    )


def _copy(files: Sequence[tuple[str, Path]], folder: Path) -> None:
    for name, source in files:
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())


def _checked(session: adapter.Session, reply: str, texts: Mapping[str, str], tell: Callable[[str], None]) -> Answer:
    """Read the block of a source search, asking once more for a wrong form, and compare each quote with its copy."""
    try:
        record = _block(reply, texts)
    except ValueError as error:
        tell(f"{session.engine.name}: asking again for the block, {error}")
        try:
            record = _block(session.ask(_RETRY.format(problem=error)), texts)
        except ValueError as again:
            raise schema.RecordError(f"the answer of {session.engine.name} has a wrong form: {again}") from again
    haystacks = {key.casefold(): _readings(text) for key, text in texts.items()}
    rows = [(row, _is_quoted(row["quote"], haystacks[row["key"].casefold()])) for row in record["row"]]
    rows.sort(key=lambda pair: pair[1])
    return Answer(_table(rows, record["not_found"]), all(found for _, found in rows))


def _block(reply: str, texts: Mapping[str, str]) -> dict[str, Any]:
    """The validated block of a reply; an unknown key is a fault of its form."""
    try:
        record = schema.validated(json.loads(adapter.json_block(reply)), "source-search", "the answer")
    except schema.RecordError as error:
        raise ValueError(str(error)) from error
    known = {key.casefold() for key in texts}
    if unknown := [row["key"] for row in record["row"] if row["key"].casefold() not in known]:
        raise ValueError(f"unknown source key {', '.join(unknown)}; the keys are {', '.join(texts)}")
    return record


def _flat(text: str) -> str:
    return " ".join(text.split())


def _readings(text: str) -> tuple[str, ...]:
    """The text with white space collapsed: as it is, and with words hyphenated at a line end joined.

    The hyphen may belong to the word or only to the line break, so both joinings count.
    """
    return _flat(text), _flat(_WRAPPED.sub("", text)), _flat(_WRAPPED.sub("-", text))


def _is_quoted(quote: str, readings: Sequence[str]) -> bool:
    return any(words and any(words in text for text in readings) for words in _readings(quote))


def _cell(text: str) -> str:
    return _flat(text).replace("|", "\\|")


def _table(rows: Sequence[tuple[Mapping[str, str], bool]], not_found: Sequence[Mapping[str, str]]) -> str:
    lines = ["| quote in the copy | statement | key | place | quote |", "|---|---|---|---|---|"]
    for row, found in rows:
        mark = "yes" if found else "**NOT FOUND**"
        cells = [mark, *(_cell(row[name]) for name in ("statement", "key", "place", "quote"))]
        lines.append(f"| {' | '.join(cells)} |")
    if not_found:
        lines += ["", "Not found:", "", "| statement | searched for |", "|---|---|"]
        lines += [f"| {_cell(row['statement'])} | {_cell(row['searched'])} |" for row in not_found]
    return "\n".join(lines) + "\n"
