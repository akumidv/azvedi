"""The managed block of a consumer's `AGENTS.md`, what to open for which work, and the entry file that leads to it."""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path, PurePosixPath

from azvedi.contract import markers, study
from azvedi.library import catalogue

NAME = "AGENTS.md"
ENTRY = "CLAUDE.md"
ENTRY_PROVIDER = "claude"
ENTRY_TEXT = f"@{NAME}\n"
_IMPORTS = (f"@{NAME}", f"@./{NAME}")
MISSING, CHANGED, CLEAN, BROKEN = "missing", "changed", "unchanged", "broken"
_HEADING = "# Instructions for AI agents"
_BOM = "\ufeff"
_CODE_INDENT = 4  # a line indented this deep is an indented code block
_HEAD = """{begin}
<!-- Written by `azvedi sync`; do not edit between the marks. The project's files come from [attach.rules] in \
{toml}. -->
## Study material: what to open

The pages of the method are in the folder that `{run} path method` prints. Before the work open the files of your row. \
A brief names them.

| Work | Open |
|---|---|"""


@dataclasses.dataclass(frozen=True)
class Block:
    """The block as the project holds it now and as it should be.

    `block` is the expected block with LF line endings; `text` is the content `AGENTS.md` gets when the block is
    written (appended when it was missing), empty when nothing may be written; `reason` says why.
    """

    state: str
    block: str
    text: str = ""
    reason: str = ""


def render(contract: study.Contract) -> str:
    """Return the block the contract gives, marks included, with LF line endings."""
    run, rules = contract.attach_run, contract.attach_rules
    begin, end = study.BLOCK_MARKS
    rows = [] if not rules.every else [("any work on the material", "", rules.every)]
    rows += [
        ("planning or writing a unit, its code or charts", "`content.md`, `author.md`", rules.author),
        (
            "finding, opening or checking a source",
            "`author.md` step 3, `library.md`, the skill `azvedi-sources`",
            rules.sources,
        ),
        (
            "the session that talks to the learner: briefs, acceptance, findings",
            "`delegate.md`, `revise.md`, `section.md`, `questions.md`",
            rules.session,
        ),
        ("reviewing a unit", f"nothing more: `{run} review` gives the reviewer its files", ()),
        ("exact edits, commands and checks", "only what the brief names", ()),
    ]
    lines = _HEAD.format(begin=begin, toml=study.FILE_NAME, run=run).split("\n")
    for work, method, files in rows:
        links = [f"[{PurePosixPath(path).name}]({_target(path)})" for path in files]
        lines.append(f"| {work} | {', '.join(filter(None, [method, *links]))} |")
    return "\n".join([*lines, end])


def _target(path: str) -> str:
    """The path as a Markdown link target: in angle brackets when a space or a parenthesis would end it."""
    return f"<{path}>" if any(char in path for char in " ()") else path


def plan(root: Path, contract: study.Contract) -> Block:
    """Compare the block of `AGENTS.md` with what the contract gives; write nothing."""
    path, block = root / NAME, render(contract)
    if not path.resolve().is_relative_to(root.resolve()):
        return Block(BROKEN, block, reason=f"{NAME} is a symlink that leaves the project")
    if not path.exists():
        return Block(MISSING, block, f"{_HEADING}\n\n{block}\n")
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return Block(BROKEN, block, reason=f"{NAME} is not UTF-8")
    try:
        span = _span(text)
    except ValueError as error:
        return Block(BROKEN, block, reason=str(error))
    if span is None:
        return _appended(text, block)
    start, end = span
    line_end = text.find("\n", start)
    eol = "\r\n" if text[:line_end].endswith("\r") else "\n"
    written = block.replace("\n", eol)
    state = CLEAN if text[start:end] == written else CHANGED
    return Block(state, block, text[:start] + written + text[end:])


def refuse(block: Block, *, attaching: bool) -> None:
    """Raise when the block cannot be written; `attaching`: a missing block is to be appended."""
    if block.state == BROKEN or (attaching and block.state == MISSING and block.reason):
        raise ValueError(f"{block.reason}; nothing was written")


def write(block: Block, root: Path) -> None:
    """Write `AGENTS.md` with the block in it."""
    catalogue.write_atomic(block.text, root / NAME)


def needs_entry(root: Path, contract: study.Contract) -> bool:
    """Say whether `init` writes a `CLAUDE.md`: the provider wants one and nothing stands there, not even a link."""
    entry = root / ENTRY
    if ENTRY_PROVIDER not in contract.providers or os.path.lexists(entry):
        return False
    return (root / NAME).resolve() != entry.resolve()


def write_entry(root: Path) -> None:
    """Write the `CLAUDE.md` of one import line."""
    catalogue.write_atomic(ENTRY_TEXT, root / ENTRY)


def entry_problem(root: Path, contract: study.Contract) -> str:
    """Say what keeps the agent of `claude` from `AGENTS.md`; empty when nothing does."""
    if ENTRY_PROVIDER not in contract.providers:
        return ""
    entry, agents = root / ENTRY, root / NAME
    if not entry.is_file():
        return f"missing {ENTRY}: run `azvedi init`, or write one with the line @{NAME}"
    if agents.exists() and entry.samefile(agents):
        return ""
    text = entry.read_text(encoding="utf-8", errors="replace").removeprefix(_BOM)
    if any(line.strip() in _IMPORTS for _, line in markers.prose_lines(text)):
        return ""
    return f"{ENTRY} does not import {NAME}: add the line @{NAME}"


def _appended(text: str, block: str) -> Block:
    """The missing block appended after an empty line, in the file's own line ending."""
    first = text.find("\n")
    eol = "\r\n" if first > 0 and text[first - 1] == "\r" else "\n"
    gap = "" if not text.removeprefix(_BOM) else eol if text.endswith("\n") else eol + eol
    after = f"{text}{gap}{block.replace(chr(10), eol)}{eol}"
    try:
        found = _span(after)
    except ValueError:
        found = None
    if found is None:
        reason = f"{NAME} ends inside a code fence, so a block appended to it would not count; close the fence"
        return Block(MISSING, block, reason=reason)
    return Block(MISSING, block, after)


def _span(text: str) -> tuple[int, int] | None:
    """The offsets from the begin mark to the end of the end mark; None without marks; raise when they are broken.

    A mark counts when it is alone on its line, outside code fences.
    """
    body = text.removeprefix(_BOM)
    lines = body.split("\n")
    offsets = [len(text) - len(body)]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    found: dict[str, list[tuple[int, int]]] = {mark: [] for mark in study.BLOCK_MARKS}
    for number, line in markers.prose_lines(body):
        mark = line.strip()
        if mark in found and len(line) - len(line.lstrip()) < _CODE_INDENT:
            found[mark].append((number, offsets[number - 1] + line.index(mark)))
    begins, ends = found.values()
    if not begins and not ends:
        return None
    if len(begins) != 1 or len(ends) != 1 or begins[0][0] > ends[0][0]:
        where = "; ".join(
            f"`{mark}` at line {', '.join(str(number) for number, _ in hits) or '(none)'}"
            for mark, hits in found.items()
        )
        raise ValueError(f"{NAME}: the azvedi marks are broken: {where}; leave one pair, begin before end")
    return begins[0][1], ends[0][1] + len(study.BLOCK_MARKS[1])
