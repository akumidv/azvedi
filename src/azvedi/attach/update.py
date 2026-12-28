"""Move a project to another release of azvedi, then realign it (ADR 0005 D12, spec R19).

Every import stands at the top: `uv add` replaces the installed package under the running process, so nothing
may be imported after it.
"""

from __future__ import annotations

import dataclasses
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import azvedi
from azvedi.contract import study

DEFAULT_URL = "https://github.com/akumidv/azvedi"
_NAME = "azvedi"
_GIT_SECONDS = 60
_TAIL_LINES = 15
_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
_VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)(.*)")
_REQUIREMENT = re.compile(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?(.*)", re.DOTALL)


class _UpdateError(Exception):
    """A refusal, or a step that failed before the realign; the project's files are as they were."""


@dataclasses.dataclass(frozen=True)
class _Declaration:
    """One requirement that names azvedi: the `uv add` options of its table, its extras and its marker."""

    table: tuple[str, ...]
    extras: str
    rest: str

    def requirement(self, url: str, ref: str) -> str:
        """Return the requirement that pins this declaration to a ref."""
        # After a URL a marker needs a space before its `;`: without one the `;` belongs to the URL.
        marker = re.search(r"\s;(.*)" if self.rest.lstrip().startswith("@") else r";(.*)", self.rest, re.DOTALL)
        suffix = f" ; {marker[1].strip()}" if marker else ""
        return f"{_NAME}{self.extras} @ git+{url}@{ref}{suffix}"


@dataclasses.dataclass(frozen=True)
class _Manifest:
    """What `pyproject.toml` says about azvedi."""

    declarations: tuple[_Declaration, ...]
    source: object
    uv: bool

    @property
    def local(self) -> bool:
        """Whether azvedi comes from a folder on this machine."""
        sources = self.source if isinstance(self.source, list) else [self.source]
        from_source = any(isinstance(row, Mapping) and ("path" in row or "workspace" in row) for row in sources)
        return from_source or any("file:" in row.rest and "git+" not in row.rest for row in self.declarations)


def update(root: Path, ref: str | None, url: str) -> int:
    """Move the project at `root` to `ref`, or to the newest release, and realign it; return the exit code."""
    try:
        moved = _move(root, ref, url)
    except _UpdateError as error:
        print(f"azvedi update: {error}", file=sys.stderr)
        return 2
    code = _realign(root)
    _closing(moved)
    return code


def _say(line: str) -> None:
    print(line, flush=True)


def _move(root: Path, ref: str | None, url: str) -> str:
    """Move the pin when there is somewhere to move; return what moved, empty when the pin stayed."""
    for flag, value in (("--ref", ref), ("--repo", url)):
        if value is not None and (value.startswith("-") or not value or value.split() != [value]):
            raise _UpdateError(f"{flag} {value!r} is refused: it is empty, has a space or begins with `-`")
    if not (root / study.FILE_NAME).is_file():
        raise _UpdateError(f"no {study.FILE_NAME} in {root}: run `azvedi init` first")
    manifest = _manifest(root)
    if ref is None and manifest.local:
        _say(
            "azvedi comes from a local folder here, so the pin is not moved; "
            "`azvedi update --ref vX.Y.Z` moves the project to a release"
        )
        return ""
    current = _current(root)
    target = ref or _newest(url, root)
    old, new = _order(current), _order(target)
    older = old is not None and new is not None and new < old
    if ref is None and old is not None and new is not None and new <= old:
        _say(f"at {current}, the newest release is {target}: the pin is not moved")
        return ""
    command = _command(manifest, url, target)
    moved = f"{'a local folder' if manifest.local else current} -> {target}"
    _say(f"{'rollback' if older else 'moving the pin'}: {moved}")
    _add(command, root)
    return f"rollback {moved}" if older else moved


def _manifest(root: Path) -> _Manifest:
    path = root / "pyproject.toml"
    try:
        raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise _UpdateError(f"{path} cannot be read: {error}") from error
    project = raw.get("project", {})
    tables: list[tuple[tuple[str, ...], Sequence[object]]] = [((), project.get("dependencies", ()))]
    tables += [(("--optional", name), rows) for name, rows in project.get("optional-dependencies", {}).items()]
    tables += [(("--group", name), rows) for name, rows in raw.get("dependency-groups", {}).items()]
    declarations = []
    for table, rows in tables:
        for row in rows:
            found = _REQUIREMENT.fullmatch(row) if isinstance(row, str) else None
            if found and _normalized(found[1]) == _NAME:
                declarations.append(_Declaration(table, found[2] or "", found[3]))
    uv = raw.get("tool", {}).get("uv")
    sources = (uv or {}).get("sources", {})
    source = next((value for name, value in sources.items() if _normalized(name) == _NAME), None)
    return _Manifest(tuple(declarations), source, uv is not None or (root / "uv.lock").is_file())


def _normalized(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _order(version: str) -> tuple[int, int, int, int] | None:
    """Return the key that orders versions as numbers, a pre-release before its release; None for another ref."""
    found = _VERSION.fullmatch(version)
    if not found:
        return None
    final = not found[4] or found[4].startswith(("+", ".post"))
    return int(found[1]), int(found[2]), int(found[3]), int(final)


def _newest(url: str, root: Path) -> str:
    """Return the newest final release tag the repository names."""
    command = ["git", "ls-remote", "--tags", "--refs", url]
    try:
        done = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=_GIT_SECONDS,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise _UpdateError(f"`git ls-remote` of {url} took more than {_GIT_SECONDS} s") from error
    except OSError as error:
        raise _UpdateError(f"cannot run `git`: {error.strerror}") from error
    if done.returncode:
        raise _UpdateError(f"cannot read the releases of {url}:\n{_tail(done.stderr)}")
    tags = [line.partition("refs/tags/")[2] for line in done.stdout.splitlines()]
    releases = [tag for tag in tags if _TAG.fullmatch(tag)]
    if not releases:
        raise _UpdateError(f"no release tag vX.Y.Z at {url}")
    return max(releases, key=lambda tag: _order(tag) or (0, 0, 0, 0))


def _tail(text: str) -> str:
    return "\n".join(text.strip().splitlines()[-_TAIL_LINES:])


def _program(root: Path) -> list[str] | None:
    """Return the command of the project's own azvedi, or None when its environment holds none."""
    name = "Scripts/azvedi.exe" if os.name == "nt" else "bin/azvedi"
    path = root / ".venv" / name
    return [str(path)] if path.is_file() else None


def _current(root: Path) -> str:
    """Return the version the project has installed; the running one when its environment does not say."""
    program = _program(root)
    if program:
        try:
            done = subprocess.run([*program, "--version"], cwd=root, capture_output=True, text=True, check=False)
        except OSError:
            return azvedi.__version__
        if done.returncode == 0 and done.stdout.split():
            return done.stdout.split()[-1]
    return azvedi.__version__


def _command(manifest: _Manifest, url: str, ref: str) -> list[str]:
    """Return the `uv add` that moves the one declaration, or refuse with what to do by hand."""
    uv = shutil.which("uv")
    declarations = manifest.declarations
    problem = ""
    if not declarations:
        problem = "pyproject.toml declares no azvedi"
    elif len(declarations) > 1 or isinstance(manifest.source, list):
        problem = "pyproject.toml declares azvedi, or its source, more than once"
    elif not manifest.uv:
        problem = "only uv is supported, and there is no uv.lock or [tool.uv] here"
    elif not uv:
        problem = "`uv` is not found"
    if problem:
        first = declarations[0] if declarations else _Declaration((), "", "")
        raise _UpdateError(
            f"{problem}; nothing was changed. Pin azvedi by hand, once:\n"
            f'  "{first.requirement(url, ref)}"\n'
            "without an `azvedi` entry in [tool.uv.sources], then run:\n"
            "  install the dependencies with your manager (uv: `uv sync`)\n"
            "  azvedi init\n  azvedi sync --check\n  azvedi verify"
        )
    (declaration,) = declarations
    # Without `--raw` uv writes the URL into [tool.uv.sources] and replaces what stood there; with it an old
    # entry stays and still wins (measured, uv 0.13.12).
    return [str(uv), "add", *declaration.table, declaration.requirement(url, ref)]


def _add(command: list[str], root: Path) -> None:
    """Run `uv add`; on a failure put `pyproject.toml` and `uv.lock` back byte for byte."""
    kept = {path: path.read_bytes() if path.is_file() else None for path in (root / "pyproject.toml", root / "uv.lock")}
    _say(shlex.join(command))
    done = None
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, errors="replace", check=False)
    except OSError as error:
        raise _UpdateError(f"cannot run `uv`: {error.strerror}") from error
    finally:
        if done is None or done.returncode:
            for path, data in kept.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(data)
    output = done.stdout + done.stderr
    if done.returncode:
        raise _UpdateError(
            f"`uv add` failed ({done.returncode}):\n{_tail(output)}\n"
            "pyproject.toml and uv.lock are as they were; the environment may need `uv sync`"
        )
    _say(output.rstrip())


def _realign(root: Path) -> int:
    """Run `init`, `sync --check` and `verify` with the project's azvedi; stop at the first that fails."""
    program = _program(root) or [sys.executable, "-P", "-m", _NAME]
    for words in (("init",), ("sync", "--check"), ("verify",)):
        _say(f"azvedi {' '.join(words)}")
        command = [*program, *words, "--root", str(root)]
        try:
            done = subprocess.run(command, cwd=root, stderr=subprocess.PIPE, text=True, errors="replace", check=False)
        except OSError as error:
            print(f"azvedi update: cannot run {program[0]}: {error.strerror}", file=sys.stderr)
            return 2
        other = re.search(r"^\s*schema = (.+): expected (.+)$", done.stderr, re.MULTILINE)
        if done.returncode and other and f"does not match {Path(study.FILE_NAME).stem}.schema.json" in done.stderr:
            print(
                f"azvedi update: {study.FILE_NAME} has schema = {other[1]}, this release reads schema {other[2]}; "
                "change the file by hand as the changelog says",
                file=sys.stderr,
            )
            return 1
        sys.stderr.write(done.stderr)
        sys.stderr.flush()
        if done.returncode:
            return done.returncode
    return 0


def _closing(moved: str) -> None:
    """Say what moved and what is left to the owner."""
    _say(f"\nazvedi update: {f'moved {moved}' if moved else 'the pin did not move'}")
    _say(
        "look at and commit what changed: pyproject.toml, uv.lock, .azvedi.toml, AGENTS.md, the skill stubs\n"
        "nothing was committed"
    )
