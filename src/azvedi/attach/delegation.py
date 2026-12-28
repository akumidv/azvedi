"""The delegation decisions: who should do a call, from the parsed call alone; no input or output."""

from __future__ import annotations

import ast
import dataclasses
import difflib
import os
import re
import shlex
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

from azvedi.attach import paths
from azvedi.contract import study, units

PER_CALL = 10  # lines of one unit file the main session may change itself
SINCE_DELEGATION = 30  # lines of all unit files since the last delegation
READ_CAP = 100 * 1024  # bytes of one text read counted
MEDIA_BYTES = 8 * 1024  # one image or one PDF page
GREP_BYTES = 1024  # one grep or glob
PDF_PAGES = 10  # pages of a PDF counted when the read names none
HARNESS = "claude"  # the harness this hook is written for: its `[own]` table names the agents of the hook's texts
IMAGES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
_INTERPRETERS = ("python", "python3")
_SCRIPT_FLAGS = ("-e", "-f", "--expression")  # flags that give an in-place edit its script, not its first operand
_READERS = ("cat", "head", "tail")
_CP_ARGS = 3  # cp and mv are judged with three words: the command and two operands
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)(['\"]?)")
_READ_FLAGS = re.compile(r"-n(\+?\d+)?$")
_COUNT_FLAGS = re.compile(r"-(\d+)$")


@dataclasses.dataclass(frozen=True)
class Site:
    """The project a call comes from: its root, its contract, and the session's working folder."""

    root: Path
    contract: study.Contract
    cwd: Path


@dataclasses.dataclass(frozen=True)
class Counters:
    """The session's counters since the last delegation."""

    lines: int = 0
    read_kb: int = 0
    reminded: bool = False
    asked_kb: int = -1  # the read_kb of the last request to confirm; -1 when there was none


@dataclasses.dataclass(frozen=True)
class Decision:
    """What the hook answers: nothing, context for the call, a request to confirm, or a denial; with text."""

    action: str = "none"  # none | context | deny | ask
    text: str = ""


def decide(tool: str, tool_input: Mapping[str, object], site: Site, counters: Counters) -> tuple[Decision, Counters]:
    """Decide one call of the main session; return the decision and the counters to store."""
    decision, counters = _decide(site, tool, tool_input, counters)
    if site.contract.delegation.mode == "remind" and decision.action in ("deny", "ask"):
        decision = dataclasses.replace(decision, action="context")
    return decision, counters


def with_own(contract: study.Contract, own: Mapping[str, study.Levels]) -> study.Contract:
    """The contract whose `[delegation]` names give way to those of this harness in `[own]`."""
    levels = own.get(HARNESS, study.Levels())
    named = dataclasses.replace(
        contract.delegation,
        worker=levels.worker or contract.delegation.worker,
        author=levels.author or contract.delegation.author,
    )
    return dataclasses.replace(contract, delegation=named)


def session_text(contract: study.Contract) -> str:
    """Return the session-start text: the roles of the method page, condensed, with its path."""
    delegation = contract.delegation
    worker = f", agent or model: {delegation.worker}" if delegation.worker else ""
    author = f", agent or model: {delegation.author}" if delegation.author else ""
    text = (
        "You are the verifier level of this project's delegation ladder; the full page is "
        f"{paths.method_folder() / 'delegate.md'} — read it in full, and again after every compaction or restart. "
        "The tool level decides by commands; the worker level (an economical model"
        + worker
        + ") reads files, books and logs and quotes with places; the author level (a mid-level model"
        + author
        + ") writes units, their code and charts; you keep the outcome and structure of a unit, the briefs, accepting "
        "work, deciding on findings and the questions to the learner. Hand over reading and writing; an edit of up to "
        f"{PER_CALL} lines and one short lookup you may do yourself. Decide who does a step before starting it, "
        "write a self-contained brief naming the model or agent, and take back a short report."
    )
    return text[:1200]


def _decide(site: Site, tool: str, tool_input: Mapping[str, object], counters: Counters) -> tuple[Decision, Counters]:
    if tool in ("Agent", "Task"):
        return _delegated(tool_input, site.contract)
    if tool == "Read":
        return _reading(site.contract, counters, _read_bytes(tool_input, site.cwd))
    if tool in ("Grep", "Glob"):
        return _reading(site.contract, counters, GREP_BYTES)
    if tool in ("Edit", "MultiEdit", "Write", "NotebookEdit"):
        return _editing(site, tool, tool_input, counters)
    if tool == "Bash":
        return _shell(site, str(tool_input.get("command", "")), counters)
    return Decision(), counters


def _delegated(tool_input: Mapping[str, object], contract: study.Contract) -> tuple[Decision, Counters]:
    """A delegation resets the counters; an unnamed subagent runs on the main session's own model."""
    if not tool_input.get("model") and str(tool_input.get("subagent_type") or "") in ("", "general-purpose", "fork"):
        return Decision("context", _own_model_text(contract)), Counters()
    return Decision(), Counters()


def _own_model_text(contract: study.Contract) -> str:
    named = ", ".join(
        f"{level}: {name}"
        for level, name in (("worker", contract.delegation.worker), ("author", contract.delegation.author))
        if name
    )
    return (
        "This call will run on your own model; name the cheaper one"
        + (f" (the project names {named})" if named else "")
        + ". The learner can relax this in [delegation] of study.toml."
    )


def _editing(site: Site, tool: str, tool_input: Mapping[str, object], counters: Counters) -> tuple[Decision, Counters]:
    target = _resolve(site.cwd, tool_input.get("file_path") or tool_input.get("notebook_path"))
    if target is None or not units.unit_of(site.root, site.contract, target):
        return Decision(), counters
    changed = _changed_lines(tool, tool_input, target)
    if changed > PER_CALL:
        return _handover(site.contract, f"An edit of up to {PER_CALL} lines you may do yourself."), counters
    if counters.lines + changed > SINCE_DELEGATION:
        why = f"Unit edits have reached {counters.lines} of {SINCE_DELEGATION} lines since the last delegation."
        return _handover(site.contract, why), counters
    return Decision(), dataclasses.replace(counters, lines=counters.lines + changed)


def _handover(contract: study.Contract, why: str) -> Decision:
    name = contract.delegation.author
    who = f"agent or model: {name}" if name else "agent or model your project's rules choose"
    return Decision(
        "deny",
        f"Hand it to the author level ({who}) with a brief that names the file and what counts as done. {why} "
        "The learner can relax this in [delegation] of study.toml.",
    )


def _changed_lines(tool: str, tool_input: Mapping[str, object], target: Path) -> int:
    if tool == "NotebookEdit":
        return len(str(tool_input.get("new_source", "")).splitlines())
    if tool == "Write":
        new = str(tool_input.get("content", "")).splitlines()
        if not _is_file(target):
            return len(new)
        return _diff(target.read_text(encoding="utf-8", errors="replace").splitlines(), new)
    edits = [tool_input] if tool == "Edit" else list(tool_input.get("edits", []))
    text = target.read_text(encoding="utf-8", errors="replace") if _is_file(target) else ""
    total = 0
    for edit in edits:
        old = str(edit.get("old_string", ""))
        times = 1
        if edit.get("replace_all"):
            times = max(1, text.count(old))
        total += _diff(old.splitlines(), str(edit.get("new_string", "")).splitlines()) * times
    return total


def _diff(old: Sequence[str], new: Sequence[str]) -> int:
    """Return the lines that differ between two versions: the greater of what was removed and added."""
    removed = added = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new).get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return max(removed, added)


def _tokens(line: str) -> list[str]:
    """Split one line into words; a line that cannot be parsed raises ValueError."""
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def _heredocs(command: str) -> tuple[str, list[str]]:
    """Cut the heredoc bodies out of the command text; return the text without them and the bodies in order."""
    lines = command.split("\n")
    kept: list[str] = []
    bodies: list[str] = []
    number = 0
    while number < len(lines):
        line = lines[number]
        kept.append(line)
        openers = [one.group(2) for one in _HEREDOC.finditer(line)]
        if openers:
            body = []
            number += 1
            while number < len(lines) and lines[number].strip() != openers[0]:
                body.append(lines[number])
                number += 1
            bodies.append("\n".join(body))
        number += 1
    return "\n".join(kept), bodies


def _shell(site: Site, command: str, counters: Counters) -> tuple[Decision, Counters]:
    text, bodies = _heredocs(command)
    try:
        lines = [_tokens(one) for one in text.split("\n") if one.strip()]
    except ValueError:
        return Decision(), counters  # a command that cannot be parsed passes
    written, read = _writes_and_reads(_simple(lines), bodies, site)
    if written:
        return _handover(site.contract, "A command that writes a unit is the author level's work."), counters
    if read:
        return _reading(site.contract, counters, read)
    return Decision(), counters


def _simple(lines: Sequence[Sequence[str]]) -> list[list[list[str]]]:
    """Split the token lines into pipelines of simple commands; each simple command is one token list."""
    pipelines: list[list[list[str]]] = []
    pipeline: list[list[str]] = []
    for tokens in lines:
        current: list[str] = []
        for word in tokens:
            if word == "|":
                if current:
                    pipeline.append(current)
                current = []
            elif word in ("&&", "||", ";", "&"):
                if current:
                    pipeline.append(current)
                pipelines.append(pipeline)
                pipeline = []
                current = []
            else:
                current.append(word)
        if current:
            pipeline.append(current)
        pipelines.append(pipeline)
    return [one for one in pipelines if one]


def _writes_and_reads(
    pipelines: Sequence[Sequence[Sequence[str]]], bodies: Sequence[str], site: Site
) -> tuple[list[Path], int]:
    """Return the unit files the command writes and the bytes it returns to the session, following `cd`."""
    written: list[Path] = []
    directory = site.cwd
    body = 0
    total = 0
    for pipeline in pipelines:
        for tokens in pipeline:
            base = Path(tokens[0]).name
            if base == "cd" and len(tokens) > 1:
                directory = _resolve(directory, tokens[1]) or directory
                continue
            written += _redirect_targets(tokens, site, directory)
            if base == "tee":
                written += _in_unit(tokens[1:], site, directory)
            elif base in ("sed", "perl") and any(one.startswith("-i") for one in tokens[1:]):
                written += _in_unit(_script_operands(tokens), site, directory)
            elif base in ("cp", "mv") and len(tokens) >= _CP_ARGS:
                written += _in_unit(_operands(tokens)[-1:], site, directory)
            elif base in _INTERPRETERS:
                script, body = _inline_script(tokens, bodies, body)
                if script:
                    written += _inline_paths(script, site, directory)
        total += _pipeline_read(pipeline, directory)
    return written, total


def _inline_script(tokens: Sequence[str], bodies: Sequence[str], body: int) -> tuple[str, int]:
    """Return the inline script an interpreter command runs and the index of the next heredoc body."""
    if "<<" in tokens:
        return (bodies[body] if body < len(bodies) else ""), body + 1
    if "-c" in tokens:
        number = tokens.index("-c")
        return (tokens[number + 1] if number + 1 < len(tokens) else ""), body
    return "", body


def _pipeline_read(pipeline: Sequence[Sequence[str]], directory: Path) -> int:
    """Return the bytes one pipeline returns to the session: a filter or a file at the end lets less through."""
    if any(_stdout_to_file(tokens) for tokens in pipeline):
        return 0  # a reader whose output goes to a file returns nothing to the session
    readers = [tokens for tokens in pipeline if _is_reader(tokens)]
    if not readers:
        return 0
    if len(pipeline) == 1:
        return _reader_bytes(pipeline[0], directory)
    if pipeline[-1][0] in ("head", "tail"):
        budget, plus = _line_budget(pipeline[-1]), _plus_number(pipeline[-1])
        source = next((files for tokens in pipeline if (files := _reader_files(tokens, directory))), ())
        text = _text_of(source[0]) if source else ""
        lines = len(text.splitlines())
        if pipeline[-1][0] == "head":
            return _slice_bytes(text, 0, budget)
        start = plus - 1 if plus is not None else max(0, lines - budget)
        return _slice_bytes(text, start, None)
    return GREP_BYTES  # piped into grep, wc or another filter: one grep counts


def _is_reader(tokens: Sequence[str]) -> bool:
    base = Path(tokens[0]).name
    return base in _READERS or (base == "sed" and "-n" in tokens and "-i" not in tokens)


def _redirect_targets(tokens: Sequence[str], site: Site, directory: Path) -> list[Path]:
    """Return the unit files a simple command redirects into; `2>` and `2>&1` are not writes of a file."""
    found = []
    number = 0
    while number < len(tokens):
        word = tokens[number]
        if word in {"&>", ">", ">>"}:
            if number + 1 < len(tokens) and tokens[number + 1] != "&":
                found += _in_unit([tokens[number + 1]], site, directory)
        elif word == "2" and number + 1 < len(tokens) and tokens[number + 1] in (">", ">>"):
            number += 1
        number += 1
    return found


def _operands(tokens: Sequence[str]) -> list[str]:
    """Return the file operands of a command: the words that are not flags and not the flag's value."""
    return [one for one in tokens[1:] if not one.startswith("-")]


def _script_operands(tokens: Sequence[str]) -> list[str]:
    """Return the file operands of an in-place edit: its first operand is the script unless a flag gives it."""
    operands = _operands(tokens)
    if any(word in _SCRIPT_FLAGS or word.startswith(("-e", "-f")) for word in tokens[1:]):
        return operands  # the script came from a flag: every operand is a file
    return operands[1:]


def _in_unit(paths_text: Sequence[str], site: Site, directory: Path) -> list[Path]:
    targets = (_resolve(directory, one) for one in paths_text)
    return [target for target in targets if target and units.unit_of(site.root, site.contract, target)]


def _inline_paths(script: str, site: Site, directory: Path) -> list[Path]:
    """Return the unit files an inline interpreter script writes, read with ast; one it cannot parse writes none."""
    try:
        tree = ast.parse(script)
    except SyntaxError:
        return []
    targets = [one for one in (_written_target(node) for node in ast.walk(tree) if isinstance(node, ast.Call)) if one]
    if not targets:
        return []
    literals = [_literal_text(one) for one in targets]
    if all(literals):  # every write names its file by a literal: only those literals count
        candidates = literals
    else:  # the path is in a variable: count the literals that are as a whole the path of a file, with its suffix
        candidates = [
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and not any(char.isspace() for char in node.value)
            and PurePosixPath(node.value).suffix
        ]
    found = []
    for text in candidates:
        target = _resolve(directory, text)
        if target and units.unit_of(site.root, site.contract, target):
            found.append(target)
    return found


def _written_target(node: ast.Call) -> ast.expr | None:
    """Return the expression a write call names its file with: open(...) in a w/a mode, or .write_text/.write_bytes."""
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr in ("write_text", "write_bytes"):
        return func.value
    if isinstance(func, ast.Name) and func.id == "open" and node.args and _open_writes(node):
        return node.args[0]
    return None


def _open_writes(node: ast.Call) -> bool:
    """Tell whether an open call writes: its mode argument, not any w or a elsewhere, names a w or a mode."""
    mode = node.args[1] if len(node.args) > 1 else None
    for keyword in node.keywords:
        if keyword.arg == "mode":
            mode = keyword.value
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and bool({"w", "a"} & set(mode.value))


def _literal_text(expr: ast.expr) -> str | None:
    """Return the string an expression names by a literal, unwrapping Path(...); None when it is not one."""
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "Path":
        expr = expr.args[0] if expr.args else None
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value
    return None


def _stdout_to_file(tokens: Sequence[str]) -> bool:
    """Tell whether a simple command redirects its stdout into a file."""
    number = 0
    while number < len(tokens):
        word = tokens[number]
        if word in (">", ">>", "&>"):
            return True
        if word == "2" and number + 1 < len(tokens) and tokens[number + 1] in (">", ">>"):
            number += 1
        number += 1
    return False


def _reader_bytes(tokens: Sequence[str], directory: Path) -> int:
    """Return the bytes one reader command returns: cat the whole file, head/tail their lines, sed -n its range."""
    base = Path(tokens[0]).name
    if base == "sed":
        return _sed_bytes(tokens, directory)
    budget, files = _line_budget(tokens), _reader_files(tokens, directory)
    plus = _plus_number(tokens)
    total = 0
    for path in files:
        text = _text_of(path)
        if base == "cat":
            total += min(len(text), READ_CAP)
        elif base == "head":
            total += _slice_bytes(text, 0, budget)
        elif base == "tail" and text:
            lines = len(text.splitlines())
            total += _slice_bytes(text, plus - 1 if plus is not None else max(0, lines - budget), None)
    return total


def _sed_bytes(tokens: Sequence[str], directory: Path) -> int:
    """Return the bytes `sed -n` prints: its line range, or the whole file when its script is something else."""
    if "-i" in tokens or "-n" not in tokens:
        return 0
    number = tokens.index("-n") + 1
    script = tokens[number] if number < len(tokens) and not tokens[number].startswith("-") else ""
    files = [one for one in tokens[number + 1 :] if not one.startswith("-")]
    match = re.fullmatch(r"(\d+|\$),(\d+|\$)p|(\d+|\$)p", script)
    total = 0
    for name in files:
        path = _resolve(directory, name)
        text = _text_of(path) if path else ""
        if not match:
            total += min(len(text), READ_CAP)  # a script that is not a line range reads the whole file
            continue
        lines = text.splitlines()
        if match.group(3):
            start = _line_number(match.group(3), len(lines))
            total += _slice_bytes(text, start - 1, start)
        else:
            start = _line_number(match.group(1), len(lines))
            end = _line_number(match.group(2), len(lines))
            total += _slice_bytes(text, start - 1, end)
    return total


def _line_number(word: str, count: int) -> int:
    return count if word == "$" else int(word)


def _line_budget(tokens: Sequence[str]) -> int:
    """Return the number of lines head/tail prints: -n N, -N, -nN, or 10 by default."""
    number = 1
    while number < len(tokens):
        word = tokens[number]
        if word == "-n" and number + 1 < len(tokens) and tokens[number + 1].isdigit():
            return int(tokens[number + 1])
        if match := _READ_FLAGS.fullmatch(word):
            return int(match.group(1))
        if match := _COUNT_FLAGS.fullmatch(word):
            return int(match.group(1))
        number += 1
    return 10


def _reader_files(tokens: Sequence[str], directory: Path) -> list[Path]:
    """Return the files a reader command reads, resolved against the followed directory: its operands that exist."""
    files = [one for one in tokens[1:] if not one.startswith("-")]
    if Path(tokens[0]).name == "sed":
        files = files[1:]  # the first operand is the script
    return [path for path in (_resolve(directory, one) for one in files) if _is_file(path)]


def _plus_number(tokens: Sequence[str]) -> int | None:
    """Return the N of a `tail -n +N`: the lines from N to the end."""
    for word in tokens:
        if match := re.fullmatch(r"\+(\d+)", word):
            return int(match.group(1))
    return None


def _text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if _is_file(path) else ""


def _slice_bytes(text: str, start: int, end: int | None) -> int:
    """Return the bytes of lines start..end of the text (None: to the end), capped."""
    return min(sum(len(line) + 1 for line in text.splitlines()[start:end]), READ_CAP)


def _reading(contract: study.Contract, counters: Counters, nbytes: int) -> tuple[Decision, Counters]:
    """Count one reading; past the bounds, one reminder, then one request to confirm per further ask_kb."""
    delegation = contract.delegation
    read_kb = counters.read_kb + max(1, -(-nbytes // 1024))
    if read_kb > delegation.ask_kb and (counters.asked_kb < 0 or read_kb >= counters.asked_kb + delegation.ask_kb):
        name = delegation.worker or "your project's rules choose"
        return (
            Decision(
                "ask",
                f"You have read {read_kb} KB since the last delegation — confirm you need it, or hand the reading to "
                f"a worker (agent or model: {name}). The learner can relax this in [delegation] of study.toml.",
            ),
            dataclasses.replace(counters, read_kb=read_kb, asked_kb=read_kb),
        )
    if read_kb > delegation.remind_kb and not counters.reminded:
        name = delegation.worker or "your project's rules choose"
        return (
            Decision(
                "context",
                f"You have read {read_kb} KB since the last delegation. Ask a worker (agent or model: {name}) for the "
                "conclusion with quotes and places, and open only the lines a decision depends on. The learner can "
                "relax this in [delegation] of study.toml.",
            ),
            dataclasses.replace(counters, read_kb=read_kb, reminded=True),
        )
    return Decision(), dataclasses.replace(counters, read_kb=read_kb)


def _read_bytes(tool_input: Mapping[str, object], cwd: Path) -> int:
    """Return the bytes a Read will return: the file capped at 100 KB, its slice with a limit, media 8 KB a page."""
    target = _resolve(cwd, tool_input.get("file_path"))
    if not _is_file(target):
        return 0
    suffix = target.suffix.lower()
    if suffix in IMAGES:
        return MEDIA_BYTES
    if suffix == ".pdf":
        return MEDIA_BYTES * _pdf_pages(tool_input)  # never read the file: the payload's `pages` decides
    size = target.stat().st_size
    limit = tool_input.get("limit")
    if limit:
        lines = max(1, len(target.read_text(encoding="utf-8", errors="replace").splitlines()))
        size = size * min(int(limit), lines) // lines
    return min(size, READ_CAP)


def _pdf_pages(tool_input: Mapping[str, object]) -> int:
    """Return the pages a PDF read names: one number is one page, a range its span, 10 when it names none."""
    raw = str(tool_input.get("pages") or "")
    if not raw:
        return PDF_PAGES
    pages = 0
    for part in raw.split(","):
        bounds = [int(one) for one in re.findall(r"\d+", part)]
        pages += bounds[-1] - bounds[0] + 1 if len(bounds) > 1 else (1 if bounds else 0)
    return max(1, pages)


def _is_file(path: Path | None) -> bool:
    """Tell whether a path is an existing file; a path the system refuses is no file."""
    try:
        return bool(path) and path.is_file()
    except OSError:
        return False


def _resolve(cwd: Path, raw: object) -> Path | None:
    """Return a payload path resolved against the cwd, `~` and `$HOME` included; None when the system refuses it."""
    if not raw:
        return None
    text = str(raw)
    if text.startswith("~"):
        text = str(Path(text).expanduser())
    elif text.startswith("$HOME"):
        text = os.environ.get("HOME", "") + text[5:]
    try:
        path = Path(text)
        return (path if path.is_absolute() else cwd / path).resolve()
    except (OSError, ValueError):
        return None  # a path the system refuses (too long, a null character) is no path
