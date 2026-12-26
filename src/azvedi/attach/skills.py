"""Registering the package's skills with a consumer's agent providers as stubs that point to one source."""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

from azvedi.attach import paths
from azvedi.library import catalogue

PROVIDERS: Mapping[str, str] = {"claude": ".claude/skills", "agents": ".agents/skills", "qwen": ".qwen/skills"}
FILE = "SKILL.md"
PREFIX = "azvedi-"
MARK = "<!-- Written by `azvedi sync`; do not edit: the next run replaces this file. -->"
MISSING, CHANGED, FOREIGN, STALE, CLEAN = "missing", "changed", "foreign", "stale", "unchanged"
_END = "\n---\n"  # closes the frontmatter
_POINTER = """
# {name}

Source skill: `skills/{name}/SKILL.md` in the folder printed by `azvedi path`.

Run it the way this project runs azvedi (in a uv project `uv run azvedi path`). Read and follow the source SKILL.md.
Do not copy its contents here.
"""


@dataclasses.dataclass(frozen=True)
class Target:
    """One stub: its path from the project root, the text it must hold (none when stale) and what is there now."""

    name: str
    text: str
    state: str


def plan(root: Path, providers: Sequence[str]) -> list[Target]:
    """Compare the stubs the providers should have with what the project holds; write nothing."""
    shipped = _stubs()
    targets = []
    for provider in dict.fromkeys(providers):
        for name, text in shipped:
            path = PurePosixPath(PROVIDERS[provider]) / name / FILE
            targets.append(Target(path.as_posix(), text, _state(root, path, text)))
    return targets + _stale(root, targets)


def refuse_foreign(targets: Sequence[Target]) -> None:
    """Raise when a stub's path holds a file that `azvedi sync` did not write."""
    foreign = [target.name for target in targets if target.state == FOREIGN]
    if foreign:
        raise ValueError(
            f"not written by `azvedi sync`, so nothing was written: {', '.join(foreign)}; move or remove them"
        )


def write(targets: Sequence[Target], root: Path) -> list[Target]:
    """Write and remove stubs until they match and return what changed; do nothing when one is foreign."""
    refuse_foreign(targets)
    changed = [target for target in targets if target.state != CLEAN]
    for target in changed:
        path = root / target.name
        if target.state != STALE:
            catalogue.write_atomic(target.text, path)
            continue
        path.unlink()
        if not any(path.parent.iterdir()):
            path.parent.rmdir()
    return changed


def _stubs() -> list[tuple[str, str]]:
    """Return the name and the stub of each skill: its frontmatter, the mark and a pointer to the source."""
    found = []
    for source in sorted((paths.source_folder() / "skills").glob(f"*/{FILE}")):
        name = source.parent.name
        head, end, _ = source.read_text(encoding="utf-8").partition(_END)
        found.append((name, f"{head}{end}{MARK}\n{_POINTER.format(name=name)}"))
    return found


def _stale(root: Path, targets: Sequence[Target]) -> list[Target]:
    """List the marked stubs no target stands for: of a skill not shipped, or of a provider not declared."""
    seen = {(root / target.name).resolve() for target in targets}
    stale = []
    for folder in PROVIDERS.values():
        for path in sorted((root / folder).glob(f"{PREFIX}*/{FILE}")):
            real = path.resolve()
            if real in seen or path.parent.is_symlink() or not _is_marked(path):
                continue
            seen.add(real)
            stale.append(Target(path.relative_to(root).as_posix(), "", STALE))
    return stale


def _is_marked(path: Path) -> bool:
    """Say whether the file is a stub of ours: the mark is the line right after its frontmatter."""
    if not path.is_file():
        return False
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False
    return text.partition(_END)[2].split("\n", 1)[0] == MARK


def _state(root: Path, path: PurePosixPath, text: str) -> str:
    target = root / path
    if any((root / parent).exists() and not (root / parent).is_dir() for parent in path.parents):
        return FOREIGN
    if not target.exists():
        return MISSING
    if not _is_marked(target):
        return FOREIGN
    return CLEAN if target.read_text(encoding="utf-8") == text else CHANGED
