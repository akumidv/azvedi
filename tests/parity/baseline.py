"""Capture and verify a parity baseline: the outputs of the reference's own commands on a frozen tree.

Two baselines share this format: the synthetic one next to this file, and the exact one, which stays in the
reference project (D-PILOT). Capture, from this repository:

    python tests/parity/baseline.py capture --reference REF --out REF/tests/parity/baseline
    python tests/parity/baseline.py capture --reference REF --tree tests/parity/fixture/tree \
        --out tests/parity/fixture/baseline
"""

from __future__ import annotations

import argparse
import concurrent.futures
import dataclasses
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

COMMANDS: Mapping[str, tuple[str, ...]] = {
    "status": ("_tools/review/content_review.py", "status"),
    "roadmap-dump": ("_prep/roadmap.py", "--dump"),
    "roadmap-check": ("_prep/roadmap.py", "--check"),
    "sources-check": ("_tools/review/check_sources.py", "--check", "--json"),
    "links": ("_tools/review/check_rule_links.py", "--all"),
}
TOOL_FILES = (
    "_tools/review/content_review.py",
    "_tools/review/rules_map.py",
    "_tools/review/check_sources.py",
    "_tools/review/check_rule_links.py",
    "_prep/roadmap.py",
)
MANIFEST = "manifest.json"
UNITS = "units.json"
INPUT_ID = re.compile(r"git:[0-9a-f]{40}|sha256:[0-9a-f]{64}")
STATUS_COLUMNS = ("unit", "kind", "declared", "derived", "rev", "stamp")
UNMARKED = "не размечено"  # the reference counts these units in its summary but leaves them out of the table
LEGACY_REV = re.compile(r"[0-9a-f]{8}")
TIMEOUT_SECONDS = 60


class BaselineError(Exception):
    """The baseline cannot be captured from this tree."""


@dataclasses.dataclass(frozen=True)
class CommandResult:
    """One command's captured result."""

    name: str
    argv: tuple[str, ...]
    exit_code: int
    stdout: str


def tree_id(tree: Path) -> str:
    """Return the content id of a synthetic tree."""
    digest = hashlib.sha256()
    for path in sorted(p for p in tree.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(path.relative_to(tree).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return f"sha256:{digest.hexdigest()}"


def commit_id(reference: Path, out: Path) -> str:
    """Return the commit id of a clean checkout, ignoring the baseline folder itself."""
    exclude = [f":(exclude){out.relative_to(reference)}"] if out.is_relative_to(reference) else []
    dirty = _git(reference, "status", "--porcelain", "--", ".", *exclude)
    if dirty:
        raise BaselineError(f"{reference} has uncommitted changes; commit or remove them first:\n{dirty}")
    return f"git:{_git(reference, 'rev-parse', 'HEAD')}"


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def run_command(root: Path, name: str) -> CommandResult:
    """Run one baseline command inside `root`; a finding exit code (1) is a result, anything else an error."""
    argv = COMMANDS[name]
    done = subprocess.run(
        [sys.executable, "-B", *argv], cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False
    )
    if done.returncode not in (0, 1) or done.stderr:
        raise BaselineError(f"{name} failed with exit code {done.returncode}: {done.stderr.strip()}")
    if str(root) in done.stdout:
        raise BaselineError(f"{name} prints the machine path {root}; the baseline would not be reproducible")
    return CommandResult(name, argv, done.returncode, done.stdout)


def parse_units(status_output: str) -> list[dict[str, str]]:
    """Read unit path, kind and legacy rev from the rows of the reference's `status` table."""
    units = []
    for line in status_output.splitlines():
        cells = re.split(r"\s{2,}", line.strip())
        if len(cells) == len(STATUS_COLUMNS):
            row = dict(zip(STATUS_COLUMNS, cells, strict=True))
            if LEGACY_REV.fullmatch(row["rev"]):
                units.append({name: row[name] for name in ("unit", "kind", "derived", "rev")})
    return units


def write_baseline(root: Path, out: Path, inputs: str) -> None:
    """Run every command in `root` and store the outputs, the units and the manifest in `out`."""
    with concurrent.futures.ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda name: run_command(root, name), COMMANDS))
    out.mkdir(parents=True, exist_ok=True)
    commands = {}
    for result in results:
        (out / f"{result.name}.txt").write_text(result.stdout, encoding="utf-8")
        commands[result.name] = {
            "argv": list(result.argv),
            "exit_code": result.exit_code,
            "sha256": hashlib.sha256(result.stdout.encode()).hexdigest(),
        }
    status = next(result.stdout for result in results if result.name == "status")
    _write_json(out / UNITS, parse_units(status))
    _write_json(out / MANIFEST, {"inputs": inputs, "commands": commands})


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def problems(baseline: Path) -> list[str]:
    """List what makes a stored baseline incomplete or altered; an empty list means it is complete."""
    if not (baseline / MANIFEST).is_file():
        return [f"{baseline}: no {MANIFEST}"]
    manifest = json.loads((baseline / MANIFEST).read_text(encoding="utf-8"))
    found = []
    if not INPUT_ID.fullmatch(manifest.get("inputs", "")):
        found.append(f"inputs do not pin a commit or a tree: {manifest.get('inputs')!r}")
    for name in COMMANDS:
        record, output = manifest.get("commands", {}).get(name), baseline / f"{name}.txt"
        if record is None or not output.is_file():
            found.append(f"{name}: not captured")
        elif hashlib.sha256(output.read_bytes()).hexdigest() != record["sha256"]:
            found.append(f"{name}: the stored output differs from its recorded sha256")
    if not found:
        units = json.loads((baseline / UNITS).read_text(encoding="utf-8")) if (baseline / UNITS).is_file() else []
        status = (baseline / "status.txt").read_text(encoding="utf-8")
        counts = re.findall(r"([^,]+) (\d+)", status.rpartition("summary:")[2])
        counted = sum(int(number) for state, number in counts if state.strip() != UNMARKED)
        if not units or units != parse_units(status) or len(units) != counted:
            found.append(f"{UNITS}: {len(units)} units stored, the status summary counts {counted}")
    return found


def capture(reference: Path, out: Path, tree: Path | None) -> None:
    """Capture the reference itself, or its tools applied to a synthetic `tree`."""
    if tree is None:
        write_baseline(reference, out, commit_id(reference, out))
        return
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "tree"
        shutil.copytree(tree, root, ignore=shutil.ignore_patterns("__pycache__"))
        for name in TOOL_FILES:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(reference / name, root / name)
        write_baseline(root, out, tree_id(tree))


def main() -> int:
    """Run the command line."""
    parser = argparse.ArgumentParser(description="Capture or verify a parity baseline.")
    commands = parser.add_subparsers(dest="command", required=True)
    capturing = commands.add_parser("capture", help="run the reference's commands and store their outputs")
    capturing.add_argument("--reference", type=Path, required=True)
    capturing.add_argument("--out", type=Path, required=True)
    capturing.add_argument("--tree", type=Path, help="synthetic tree to run the reference's tools on")
    verifying = commands.add_parser("verify", help="check that a stored baseline is complete and unaltered")
    verifying.add_argument("baseline", type=Path)
    args = parser.parse_args()
    if args.command == "capture":
        capture(args.reference.resolve(), args.out.resolve(), args.tree.resolve() if args.tree else None)
        return 0
    found = problems(args.baseline)
    print("\n".join(found) or "complete")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
