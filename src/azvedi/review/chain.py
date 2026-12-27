"""The base of a change review and the chain of runs behind it (D-CHANGE-BASE, D04, D06).

The base is the latest run of the unit that could be in a chain, or the stamp when it is later than every such run;
its text comes from the run's snapshot, or, for a stamp whose run folder is gone, from git. The chain is walked down
before any model call: a broken link, a changed digest setting, an unbounded impact or an unchanged text refuse the
change review and name `full`.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import re
import subprocess
import tarfile
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from azvedi.contract import schema, study, units
from azvedi.review import changes, records
from azvedi.status import derived, digest

if TYPE_CHECKING:
    from azvedi.review import driver

_CHAIN_MODES = ("full", "change")


def slug(unit_id: str) -> str:
    """Return the unit's theme and the numbers of its folders, as the name of its runs starts."""
    parts = [part for part in unit_id.split("/") if part not in ("questions", "units")]
    short = [match[1] if index and (match := re.match(r"(\d+)_", part)) else part for index, part in enumerate(parts)]
    return re.sub(r"[^A-Za-z0-9_-]+", "-", "_".join(short)).strip("-_") or "unit"


def order(name: str, current: str) -> tuple[bool, int, str]:
    """Sort runs of one unit: the counter orders them, and another slug is from before a rename."""
    slug_name, _, number = name.rpartition("-")
    return (slug_name == current, int(number) if number.isdecimal() else 0, name)


def unit_of(record: Path, contract: study.Contract) -> str:
    """Return the unit a run record names; empty for a record that cannot be read, which counts for no unit."""
    return _head(record, contract)[0]


def _head(record: Path, contract: study.Contract) -> tuple[str, str]:
    """The unit and the mode a run record names; both empty for a record that cannot be read.

    The mode is empty for a worker-level reviewer too: its run gives no stamp and starts no rounds anew.
    """
    try:
        raw = tomllib.loads(record.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", ""
    name = raw.get("unit")
    reviewer = raw.get("reviewer")
    is_worker = isinstance(reviewer, dict) and reviewer.get("level") == "worker"
    mode = "" if is_worker else str(raw.get("mode", ""))
    return (units.resolve(name, contract.aliases) if isinstance(name, str) else ""), mode


class Rounds(NamedTuple):
    """The runs of a unit that count as rounds, against all of its runs since the stamp."""

    number: int  # from the last full run on, that one included; all of them when none is full
    since_stamp: int
    has_full: bool


def rounds(unit_id: str, root: Path, contract: study.Contract, *, stamped: str, upto: str = "") -> Rounds:
    """Count the unit's runs after the `stamped` one, and no later than `upto` when it is given (R49.1)."""
    current = slug(unit_id)
    found = []
    for record in (root / contract.runs).glob(f"*/{records.RUN}"):
        name, mode = _head(record, contract)
        position = order(record.parent.name, current)
        if name != unit_id or (stamped and position <= order(stamped, current)):
            continue
        if not upto or position <= order(upto, current):
            found.append((position, mode))
    full = [index for index, (_, mode) in enumerate(sorted(found)) if mode == "full"]
    return Rounds(len(found) - (full[-1] if full else 0), len(found), bool(full))


@dataclasses.dataclass(frozen=True)
class ChainRun:
    """One run of the chain, as the gate reads it."""

    folder: Path
    run: records.Run
    result: records.Result


@dataclasses.dataclass(frozen=True)
class Chain:
    """The runs from the one being stamped down to the start, topmost first; `broken` stops the walk.

    `stamp` is the stamp the chain starts with; None when it starts with a run, whatever the data file holds.
    """

    runs: tuple[ChainRun, ...]
    stamp: records.ReviewFile | None
    broken: str = ""


def build(root: Path, contract: study.Contract, unit: units.Unit, top: Path) -> Chain:
    """Walk the chain down from `top` through the `[base]` links; a link no run backs breaks it."""
    stamp = records.review_of(unit)
    runs: list[ChainRun] = []
    folder, seen = top, set()
    while True:
        try:
            run, result = records.load_run(folder), records.load_result(folder)
        except schema.RecordError:
            return Chain(tuple(runs), None, f"run {runs[-1].run.id if runs else top.name} is not readable")
        runs.append(ChainRun(folder, run, result))
        if run.mode != "change":
            return Chain(tuple(runs), None)
        below, broken = _link(root, contract, run, stamp, seen)
        if broken:
            return Chain(tuple(runs), None, broken)
        if below is None:
            return Chain(tuple(runs), stamp)
        folder = below


def _link(
    root: Path, contract: study.Contract, run: records.Run, stamp: records.ReviewFile | None, seen: set[Path]
) -> tuple[Path | None, str]:
    """The run below a change run's `[base]`; `broken` says why the link breaks, `(None, "")` the stamp starts it."""
    if stamp is not None and (stamp.run, stamp.digest) == (run.base_run, run.base_digest):
        return None, ""  # what the stamp accepted is not judged again, and its runs may be gone
    below = derived.run_folder(root, contract, run.base_run)
    if below in seen:
        return None, f"run {run.id} links its base twice"
    seen.add(below)
    try:
        if records.load_run(below).digest == run.base_digest:
            return below, ""
    except schema.RecordError:
        pass
    return None, f"the base digest {run.base_digest[:12]} of run {run.id} was reviewed by no earlier run of the unit"


def candidates(root: Path, contract: study.Contract, unit: units.Unit) -> list[tuple[Path, records.Run]]:
    """The runs of the unit that could be in a chain, newest first.

    A candidate is verifier level, mode full or change, and readable. One without a whole snapshot stays in the list:
    going on to an older run would pass over its findings in silence.
    """
    current = slug(unit.id)
    found = []
    for record in (root / contract.runs).glob(f"*/{records.RUN}"):
        if unit_of(record, contract) != unit.id:
            continue
        folder = record.parent
        try:
            run = records.load_run(folder)
        except schema.RecordError:
            continue
        if run.reviewer_level != "verifier" or run.mode not in _CHAIN_MODES:
            continue
        try:
            records.load_result(folder)
        except schema.RecordError:
            continue
        found.append((folder, run))
    found.sort(key=lambda item: order(item[1].id, current), reverse=True)
    return found


def has_base(root: Path, contract: study.Contract, unit: units.Unit) -> bool:
    """Whether a change review of the unit would find a base at all; one hint line, no refusal."""
    return bool(candidates(root, contract, unit)) or records.review_of(unit) is not None


def _snapshot_whole(folder: Path, run: records.Run) -> bool:
    """A snapshot whose hash differs, or is absent, is no base."""
    if not run.snapshot:
        return False
    path = folder / records.SNAPSHOT
    return path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == run.snapshot


@dataclasses.dataclass(frozen=True)
class Picked:
    """The base of a change run: the run it continues, or the stamp when the stamp is later than every run."""

    folder: Path
    run: records.Run | None
    stamp: records.ReviewFile | None
    is_stamp: bool

    @property
    def id(self) -> str:
        """The run the base names: the base run's own, or the stamp's."""
        return self.stamp.run if self.is_stamp else self.run.id

    @property
    def digest(self) -> str:
        """The digest the base reviewed."""
        return self.stamp.digest if self.is_stamp else self.run.digest

    @property
    def basis(self) -> str:
        """The digest settings the base rests on: the stamp's, which `restamp --basis` may have moved."""
        return self.stamp.basis.id if self.is_stamp else self.run.basis


@dataclasses.dataclass(frozen=True)
class Start:
    """What a change run starts from, computed before any model call."""

    base_run: str
    base_digest: str
    hunks: tuple[records.Hunk, ...]
    impact: changes.Impact
    previous: tuple[records.PreviousRow, ...]
    self_check: bool  # the reviewer solves the self-check again; R24.16 lets a change leave it alone
    served: tuple[str, ...]  # the source keys the pack serves; empty means all of them (R24.17)


def start(material: driver.Material) -> Start:
    """Refuse with the mode needed, or return what the change run reviews: hunks, impact and earlier findings."""
    root, contract, unit = material.root, material.contract, material.unit
    files, copies, current, plan = material.files, material.copies, material.digest, material.plan
    rests_on = digest.basis(unit.kind, contract)
    picked = _pick(root, contract, unit, candidates(root, contract, unit), records.review_of(unit))
    if picked is None:
        raise ValueError(
            f"{unit.id} has no base for a change review: no earlier run of it and no stamp; "
            "run `azvedi review --mode full`"
        )
    if picked.basis != rests_on.id:
        raise ValueError(f"the digest settings changed since the base {picked.id}; run `azvedi review --mode full`")
    if current == picked.digest:
        raise ValueError(f"the text is the one the base {picked.id} reviewed ({picked.digest[:12]}); nothing changed")
    text = _base_text(root, contract, picked, unit)
    if text is None:
        raise ValueError(f"no base text is left of {picked.id}; run `azvedi review --mode full`")
    below: tuple[ChainRun, ...] = ()
    if not picked.is_stamp:
        walk = build(root, contract, unit, picked.folder)
        if walk.broken:
            raise ValueError(f"the chain is broken: {walk.broken}; run `azvedi review --mode full`")
        below = walk.runs
        if walk.runs[0].run.mode == "change" and walk.runs[0].result.impact_bounded is False:
            raise ValueError(
                f"the base run {walk.runs[0].run.id} answered impact_bounded = false; run `azvedi review --mode full`"
            )
    now = changes.current_sides(files, unit, rests_on)
    # `restamp --basis` may have left out a file the snapshot holds; a file deleted from the unit stays, as a hunk.
    text = {name: side for name, side in text.items() if not digest.leaves_out(name, rests_on.exclude)}
    if changes.same_plan(text, now, unit.data.name):
        now[unit.data.name] = text[unit.data.name]
    hunks = changes.hunks(text, now)
    scope = changes.Scope(
        contract,
        plan,
        {key: copy.sha256 for key, copy in copies.items()},
        _base_sha(picked),
        _base_keys(picked, below),
        unit.article.name,
        unit.data.name,
    )
    impact = changes.impact(text, now, scope)
    headings, claims = changes.self_check_parts(now.get(unit.article.name, changes.Side()), contract)
    self_check = not changes.self_check_untouched(hunks, impact.claims, material.answers, headings, claims)
    served = changes.served_keys(scope, hunks, impact, now)
    return Start(picked.id, picked.digest, hunks, impact, earlier(unit, below), self_check, served)


def _pick(
    root: Path,
    contract: study.Contract,
    unit: units.Unit,
    found: Sequence[tuple[Path, records.Run]],
    stamp: records.ReviewFile | None,
) -> Picked | None:
    """The base: the latest eligible run, or the stamp when it is as late as every such run.

    Equal means the stamp names that run: after `restamp --basis` the stamp holds the new digest settings, so it,
    not the run folder, is the base the chain continues from.
    """
    current = slug(unit.id)
    if stamp is not None and (not found or order(stamp.run, current) >= order(found[0][1].id, current)):
        folder = derived.run_folder(root, contract, stamp.run)
        run = None
        if folder.is_dir():
            try:
                candidate = records.load_run(folder)
                run = candidate if candidate.digest == stamp.digest else None
            except schema.RecordError:
                run = None
        return Picked(folder, run, stamp, is_stamp=True)
    if found:
        folder, run = found[0]
        return Picked(folder, run, None, is_stamp=False)
    return None


def _base_text(
    root: Path, contract: study.Contract, picked: Picked, unit: units.Unit
) -> Mapping[str, changes.Side] | None:
    """The base text: from the run folder when it stands; for a stamp, also from git, reads only."""
    if picked.folder.is_dir():
        try:
            run = records.load_run(picked.folder)
            if run.digest == picked.digest and _snapshot_whole(picked.folder, run):
                return changes.sides_of_snapshot((picked.folder / records.SNAPSHOT).read_text(encoding="utf-8"))
        except (schema.RecordError, OSError, ValueError):
            pass
    if picked.stamp is not None:
        return _from_git(root, contract, unit, picked.digest)
    return None


def _from_git(root: Path, contract: study.Contract, unit: units.Unit, want: str) -> Mapping[str, changes.Side] | None:
    """Find the committed text of the unit folder whose digest is `want`: git log and git archive, nothing else."""
    folder = unit.article.parent.relative_to(root).as_posix()
    try:
        log = subprocess.run(
            ["git", "-C", str(root), "log", "--format=%H", "-n", "100", "--", folder],
            capture_output=True,
            text=True,
            check=False,
        )
        commits = log.stdout.split() if not log.returncode else []
    except OSError:
        return None
    for commit in commits:
        with tempfile.TemporaryDirectory(prefix="azvedi-base-") as tmp:
            if _unpack(root, commit, folder, Path(tmp)) and (text := _text_of(Path(tmp), contract, unit.id, want)):
                return text
    return None


def _unpack(root: Path, commit: str, folder: str, target: Path) -> bool:
    """Write the folder as the commit holds it into `target`; False when git or the archive fails."""
    try:
        archive = subprocess.run(
            ["git", "-C", str(root), "archive", "--format=tar", commit, "--", folder], capture_output=True, check=False
        )
        if archive.returncode:
            return False
        with tarfile.open(fileobj=io.BytesIO(archive.stdout), mode="r:") as tar:
            tar.extractall(target, filter="data")
    except (OSError, tarfile.TarError):
        return False
    return True


def _text_of(root: Path, contract: study.Contract, unit_id: str, want: str) -> Mapping[str, changes.Side] | None:
    """The unit's normalised text under `root` when its digest is `want`."""
    found = units.discover(root, contract)
    unit = next((unit for unit in found if unit.id == unit_id), None)
    if unit is None:
        return None
    rests_on = digest.basis(unit.kind, contract)
    if digest.digest(unit, found, rests_on) != want:
        return None
    return changes.current_sides(digest.covered(unit, found, rests_on), unit, rests_on)


def _base_keys(picked: Picked, below: Sequence[ChainRun]) -> dict[str, set[str]]:
    """The source keys the evidence of each claim rests on so far; `sources` in the plan is optional."""
    keys: dict[str, set[str]] = {}
    rows = [row for entry in below for row in entry.result.sources]
    for row in (*rows, *(picked.stamp.evidence if picked.stamp else ())):
        if row.key:
            keys.setdefault(row.claim, set()).add(row.key)
    return keys


def _base_sha(picked: Picked) -> dict[str, str]:
    """The source sha256 the base holds: the spans the base run served, or the stamp's evidence rows."""
    if picked.run is not None:
        return {key: sha for (key, _), sha in picked.run.span_sha.items()}
    if picked.stamp is not None:
        return {row.key: row.sha256 for row in picked.stamp.evidence if row.key and row.sha256}
    return {}


def earlier(unit: units.Unit, below: Sequence[ChainRun]) -> tuple[records.PreviousRow, ...]:
    """Every unsettled finding of the chain below and every kept remark of the data file, as P1, P2, ...

    The same place and text counts once, with its last decision and reason, verbatim; oldest run first.
    """
    data = records.review_of(unit)
    entries: list[tuple[str, records.FindingNote]] = []
    taken: set[tuple[str, str]] = set()
    for position, entry in enumerate(reversed(below)):  # oldest run first
        index = len(below) - 1 - position
        for finding in entry.result.findings:
            key = (finding.place, finding.text)
            if key in taken or settled(below, index, finding):
                continue
            taken.add(key)
            entries.append((entry.run.id, _note(finding, latest(entry, below[:index], finding))))
    if data is not None:
        for remarks, decision in ((data.rejected, "rejected"), (data.deferred, "deferred")):
            for remark in remarks:
                key = (remark.place, remark.text)
                if key in taken or _answered(below, *key):
                    continue
                taken.add(key)
                entries.append(
                    (
                        "",
                        records.FindingNote(
                            severity=remark.severity,
                            place=remark.place,
                            text=remark.text,
                            blocking=False,
                            decision=decision,
                            reason=remark.reason,
                        ),
                    )
                )
    return tuple(records.PreviousRow(f"P{number}", run, note) for number, (run, note) in enumerate(entries, 1))


def _note(finding: records.ReviewFinding, disposition: records.Disposition | None) -> records.FindingNote:
    return records.FindingNote(
        finding.severity,
        finding.blocking,
        finding.place,
        finding.text,
        disposition.decision if disposition else "",
        disposition.reason if disposition else "",
        finding.quote,
        finding.rule,
    )


def settled(below: Sequence[ChainRun], index: int, finding: records.ReviewFinding) -> bool:
    """The last answer on a finding, from the runs above it within `below`: settled when resolved or obsolete."""
    for higher in below[:index]:
        answer = _answer(higher, finding.place, finding.text)
        if answer is not None:
            return answer.outcome in ("resolved", "obsolete")
    return False


def _answered(below: Sequence[ChainRun], place: str, text: str) -> bool:
    """Whether a run of the chain below answered the remark of one place and text resolved or obsolete."""
    for entry in below:
        answer = _answer(entry, place, text)
        if answer is not None and answer.outcome in ("resolved", "obsolete"):
            return True
    return False


def latest(entry: ChainRun, above: Sequence[ChainRun], finding: records.ReviewFinding) -> records.Disposition | None:
    """The latest disposition of a finding: its own run's, or a new decision on its P-id from a run above."""
    for higher in above:
        for row in higher.run.previous:
            if row.finding and (row.finding.place, row.finding.text) == (finding.place, finding.text):
                disposition = higher.result.dispositions.get(row.id)
                if disposition is not None:
                    return disposition
    return entry.result.dispositions.get(finding.id)


def _answer(entry: ChainRun, place: str, text: str) -> records.PreviousAnswer | None:
    for row in entry.run.previous:
        if row.finding and (row.finding.place, row.finding.text) == (place, text):
            return next((answer for answer in entry.result.previous_rows if answer.id == row.id), None)
    return None


def kept(
    chain: Chain, data: records.ReviewFile | None
) -> tuple[tuple[records.Remark, ...], tuple[records.Remark, ...]]:
    """The remarks a stamp keeps: data file and chain, without the settled ones.

    One finding is kept once, by its latest decision: the runs come topmost first.
    """
    rejected: dict[tuple[str, str], records.Remark] = {}
    deferred: dict[tuple[str, str], records.Remark] = {}
    for index, entry in enumerate(chain.runs):
        for finding in entry.result.findings:
            key = (finding.place, finding.text)
            if key in rejected or key in deferred or settled(chain.runs, index, finding):
                continue
            disposition = latest(entry, chain.runs[:index], finding)
            remark = records.Remark(
                finding.id, finding.severity, finding.place, finding.text, disposition.reason if disposition else ""
            )
            if disposition is not None and disposition.decision == "rejected":
                rejected[key] = remark
            else:
                deferred[key] = remark
    if data is not None:
        for remarks, was_rejected in ((data.rejected, True), (data.deferred, False)):
            for remark in remarks:
                key = (remark.place, remark.text)
                if key in rejected or key in deferred or _answered(chain.runs, *key):
                    continue  # the chain decided it again, and it is newer
                (rejected if was_rejected else deferred)[key] = remark
    return tuple(rejected.values()), tuple(deferred.values())
