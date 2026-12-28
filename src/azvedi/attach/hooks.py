"""The delegation hook: the settings of the harness, the counters of a session, and the one command that decides."""

from __future__ import annotations

import dataclasses
import json
import os
import re
import stat
import sys
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path

from azvedi import work
from azvedi.attach import delegation
from azvedi.contract import study
from azvedi.library import catalogue

SETTINGS: Mapping[str, str] = {"claude": ".claude/settings.json"}
MATCHER = "Edit|Write|MultiEdit|NotebookEdit|Bash|Read|Grep|Glob|Agent|Task"
SUFFIX = " hook delegation"
COUNTER_DAYS = 14
COUNTER_MODE = 0o700  # the counters folder is ours alone, whatever the umask
COUNTER_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
CLEAN, MISSING, CHANGED = "clean", "missing", "changed"


@dataclasses.dataclass(frozen=True)
class Settings:
    """The settings file of one provider: its path, what it needs, and the text to write when it differs."""

    path: str
    state: str
    text: str = ""


def plan(root: Path, contract: study.Contract) -> list[Settings]:
    """Compare the settings files the providers need with what the project holds; write nothing."""
    found = []
    for provider in dict.fromkeys(contract.providers):
        relative = SETTINGS.get(provider)
        if relative is not None:
            found.append(_state_of(root / relative, relative, _desired(root / relative, contract)))
    return found


def write(settings: list[Settings], root: Path) -> None:
    """Write the settings files that differ; print one line for each, like a stub."""
    for one in settings:
        if one.state in (MISSING, CHANGED):
            catalogue.write_atomic(one.text, root / one.path)
            print(f"written {one.path}")


def check(settings: list[Settings]) -> list[str]:
    """Return the lines of the drift `sync --check` reports."""
    return [f"{one.state:<7} {one.path}" for one in settings if one.state not in (CLEAN,)]


def delegation_hook() -> int:
    """Answer one hook call: one JSON document or nothing on stdout, always exit 0; failures say so once on stderr."""
    try:
        answer = _decide(json.load(sys.stdin))
    except Exception as error:  # noqa: BLE001 — a hook failure never holds the call
        print(f"azvedi hook delegation: {type(error).__name__}: {error}", file=sys.stderr)
        return 0
    if answer:
        print(json.dumps(answer, ensure_ascii=False))
    return 0


def _decide(payload: Mapping[str, object]) -> dict[str, object] | None:
    """Return the JSON answer to one payload; None when the call passes untouched."""
    root = _root(Path(str(payload.get("cwd", "."))))
    if root is None:
        return None
    contract = study.load(root / study.FILE_NAME)
    if contract.delegation.mode == "off" or payload.get("agent_id"):  # off, or a subagent's call: nothing, no count
        return None
    contract = delegation.with_own(contract, work.own_levels(contract, os.environ))
    event = str(payload.get("hook_event_name", ""))
    if event == "SessionStart":
        _sweep()
        return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": delegation.session_text(contract)}}
    session = str(payload.get("session_id", ""))
    counters = _load(session)
    decision, counters = delegation.decide(
        str(payload.get("tool_name", "")),
        payload.get("tool_input") or {},
        delegation.Site(root, contract, Path(str(payload.get("cwd", "."))).resolve()),
        counters,
    )
    _save(session, counters)
    if decision.action == "none":
        return None
    output: dict[str, object] = {"hookEventName": event}
    if decision.action == "context":
        output["additionalContext"] = decision.text
    else:
        output["permissionDecision"] = decision.action
        output["permissionDecisionReason"] = decision.text
    return {"hookSpecificOutput": output}


def _root(cwd: Path) -> Path | None:
    """Return the project root: the nearest ancestor of the payload's cwd holding a contract."""
    for folder in (cwd, *cwd.parents):
        if (folder / study.FILE_NAME).is_file():
            return folder
    project = os.environ.get("CLAUDE_PROJECT_DIR", "")
    return Path(project) if project and (Path(project) / study.FILE_NAME).is_file() else None


def _counter_folder() -> Path:
    return Path(tempfile.gettempdir()) / f"azvedi-{os.getuid()}" / "delegation"


def _usable(folder: Path) -> bool:
    """Tell whether the counters folder is ours alone: no symlink, both folders mode 0700 and owned."""
    for level in (folder, folder.parent):
        try:
            info = level.lstat()
        except OSError:
            return False
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            return False
        if stat.S_IMODE(info.st_mode) != COUNTER_MODE or info.st_uid != os.getuid():
            return False
    return True


def _load(session: str) -> delegation.Counters:
    """Read the session's counters; no state when the folder is not ours alone or the id is not a plain name."""
    folder = _counter_folder()
    if not COUNTER_ID.fullmatch(session) or not _usable(folder) or not (folder / f"{session}.json").is_file():
        return delegation.Counters()
    try:
        raw = json.loads((folder / f"{session}.json").read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return delegation.Counters()
    return delegation.Counters(
        lines=int(raw.get("lines", 0)),
        read_kb=int(raw.get("read_kb", 0)),
        reminded=bool(raw.get("reminded", False)),
        asked_kb=int(raw.get("asked_kb", -1)),
    )


def _save(session: str, counters: delegation.Counters) -> None:
    """Write the session's counters atomically; never when the folder is not ours alone."""
    if not COUNTER_ID.fullmatch(session):
        return
    folder = _counter_folder()
    try:
        if folder.is_symlink() or folder.parent.is_symlink():
            return  # a symlink in place of either folder: no state, and nothing written through it
        folder.mkdir(parents=True, mode=COUNTER_MODE, exist_ok=True)
        for level in (folder, folder.parent):
            level.chmod(COUNTER_MODE)  # however the umask made them
        if not _usable(folder):
            return
        temporary = folder / f"{session}.tmp"
        temporary.write_text(json.dumps(dataclasses.asdict(counters), ensure_ascii=False), encoding="utf-8")
        temporary.replace(folder / f"{session}.json")
    except OSError:
        pass  # a counters folder we cannot use holds no state


def _sweep() -> None:
    """Remove counter files of this name form older than the days, at a session start only."""
    folder = _counter_folder()
    if not folder.is_dir():
        return
    limit = time.time() - COUNTER_DAYS * 86400
    for path in folder.glob("*.json"):
        if COUNTER_ID.fullmatch(path.stem) and path.stat().st_mtime < limit:
            path.unlink(missing_ok=True)


def _desired(path: Path, contract: study.Contract) -> str | None:
    """Return the text the settings file should hold; None when it should be left alone."""
    command = f"{contract.attach_command}{SUFFIX}"
    document: dict[str, object] = {}
    if path.is_file():
        document = _read(path)
    hooks = document.get("hooks")
    hooks = dict(hooks) if isinstance(hooks, dict) else {}
    if contract.delegation.mode == "off":
        if not path.is_file() or not any(_own(one) for value in hooks.values() for one in _entries(value)):
            return None  # nothing of ours: the file is not created nor touched
        kept = {name: kept for name, value in hooks.items() if (kept := _rest(value))}
        foreign = {key: value for key, value in document.items() if key != "hooks"}
        return _text({**foreign, **({"hooks": kept} if kept else {})})
    entry = {"type": "command", "command": command}
    pre = _rest(hooks.get("PreToolUse"))
    start = _rest(hooks.get("SessionStart"))
    hooks["PreToolUse"] = [*pre, {"matcher": MATCHER, "hooks": [entry]}]
    hooks["SessionStart"] = [*start, {"hooks": [entry]}]
    return _text({**{key: value for key, value in document.items() if key != "hooks"}, "hooks": hooks})


def _read(path: Path) -> dict[str, object]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ValueError(f"{path} is not valid JSON") from None
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} is not a JSON object")
    return loaded


def _text(document: dict[str, object]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _entries(value: object) -> list:
    return value if isinstance(value, list) else []


def _own(entry: object) -> bool:
    """Tell whether a settings entry is ours: one of its commands ends with ` hook delegation`."""
    return isinstance(entry, dict) and any(_our_command(one) for one in _entries(entry.get("hooks")))


def _rest(value: object) -> list:
    """Return the entries with our commands removed; an entry stays when a foreign command is left in it."""
    kept = []
    for one in _entries(value):
        if not isinstance(one, dict):
            kept.append(one)
            continue
        remaining = [hook for hook in _entries(one.get("hooks")) if not _our_command(hook)]
        if len(remaining) == len(_entries(one.get("hooks"))):
            kept.append(one)
        elif remaining:
            kept.append({**one, "hooks": remaining})
    return kept


def _our_command(hook: object) -> bool:
    """Tell whether one hook of an entry is ours: its command ends with ` hook delegation`."""
    return isinstance(hook, dict) and str(hook.get("command", "")).endswith(SUFFIX)


def _state_of(path: Path, relative: str, desired: str | None) -> Settings:
    """Return the state of one settings file: what it holds now against what it should hold."""
    if path.is_symlink():
        raise ValueError(f"{path} is a symlink; azvedi will not write through it")
    if not path.is_file():
        return Settings(relative, CLEAN) if desired is None else Settings(relative, MISSING, desired)
    current = _read(path)
    if desired is None:
        return Settings(relative, CLEAN)
    return Settings(relative, CLEAN if json.loads(desired) == current else CHANGED, desired)
