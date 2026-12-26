"""Running one full review of a unit by an engine of another family and recording it."""

from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import Any

import azvedi
from azvedi.checks import citations
from azvedi.checks import run as checks
from azvedi.contract import schema, skeleton, study, units
from azvedi.review import chain, changes, records, rerun, toml
from azvedi.sources import library
from azvedi.status import derived, digest

ENGINE_TIMEOUT = 3600
_KEPT_OF_FAILURE = 1500  # characters of each end of what a failed engine said
_JSON_BLOCK = re.compile(r"```json[ \t]*\n(.*?)\n```", re.DOTALL)
_ATTEMPT = """

# This step

Read the article and solve its self-check task from the article alone. The reference answer is withheld from your
folder and comes in the next step. Reply with your solution only, in {language}; no review yet.
"""
_REVIEW = """

# This step

{answers}Do the whole review now. Write the texts of findings in {language}.
End your reply with one JSON block of exactly this shape, and nothing after it:

```json
{{
  "schema": 1,
  "inventory_complete": true,
  "coverage_confirmed": true,
  "source": [
    {{"claim": "ID from brief.md", "evidence": "E1", "key": "source key as in sources/INDEX.md",
      "locator": "section, page or equation", "outcome": "supports"}},
    {{"claim": "ID of a claim that rests on code", "evidence": "E5", "outcome": "supports"}}
  ],
  "finding": [
    {{"id": "short-id", "severity": "major", "blocking": false, "place": "README.md:120", "text": "what, why, fix"}}
  ]
}}
```

- `inventory_complete`: brief.md lists every claim the outcome rests on. `coverage_confirmed`: the article delivers it.
  Each is false only together with a major or blocking finding that says what is missing.
- `source`: at least one row for every claim of brief.md. `evidence`: E1 original, E2 identical copy, E3 excerpt,
  E4 derivation shown in the text, E5 code whose output is in `rerun/`; `key` and `locator` for E1 to E3 only.
- `outcome`: `supports` if you opened the place and it says what the article says for the main case; a source that
  leaves out an edge condition is `supports` with a minor finding. `partial` only when the source does not support
  the main case; otherwise `contradicts` or `not-opened`.
- `severity`: `major` or `minor`; `blocking` true or false. Empty lists are allowed.
"""
_REVIEW_CHANGE = """

# This step

{answers}Do the whole review now. Write the texts of findings in {language}.
End your reply with one JSON block of exactly this shape, and nothing after it:

```json
{{
  "schema": 1,
  "inventory_complete": true,
  "coverage_confirmed": true,
  "impact_bounded": true,
  "source": [
    {{"claim": "ID from brief.md", "evidence": "E1", "key": "source key as in sources/INDEX.md",
      "locator": "section, page or equation", "outcome": "supports"}},
    {{"claim": "ID of a claim that rests on code", "evidence": "E5", "outcome": "supports"}}
  ],
  "finding": [
    {{"id": "short-id", "severity": "major", "blocking": false, "place": "README.md:120", "text": "what, why, fix"}}
  ],
  "hunk": [
    {{"id": "H1", "outcome": "accepted"}},
    {{"id": "H2", "outcome": "finding", "finding": "id of a finding you report, or a P-id"}}
  ],
  "previous": [
    {{"id": "P1", "outcome": "resolved"}}
  ]
}}
```

- `inventory_complete`, `coverage_confirmed`, `source` and `finding`: as the review method says.
- `impact_bounded`: false when the change reaches further than changes.md lists; a false answer needs a full review.
- `hunk`: one row per hunk of changes.md; `outcome` is `accepted` or `finding`, and with `finding` it names a finding
  of this answer or a P-id of an earlier finding.
- `previous`: one row per P-id of changes.md; `outcome` is `resolved`, `open` or `obsolete`. No answer on a rejected
  or deferred one keeps it.
"""
_RETRY = """The JSON block does not fit: {problem}

Reply with the corrected JSON block only. Change the form, not your judgement."""
_REFUSAL = """Your answer says {what}, but names no major or blocking finding for it.

Reply with the corrected JSON block only: a finding that says what is missing, or the answer as it should stand."""
_SKIPPED = """The self-check was not solved again: the change touches neither the answer files, the self-check
part, nor a claim marked in it. The reference answer is in your folder from the start: {files}. A change that alters
the answer of the self-check is a finding.
"""


@dataclasses.dataclass
class Session:
    """A conversation with the engine: every step continues the previous one."""

    engine: study.Engine
    work: Path
    id: str = ""
    calls: list[dict[str, Any]] = dataclasses.field(default_factory=list)

    def ask(self, prompt: str) -> str:
        """Run one step through the adapter and return the engine's last message."""
        answer = self.work / f"answer-{len(self.calls) + 1}.md"
        request = {
            "prompt": prompt,
            "copy": str(self.work / "copy"),
            "answer": str(answer),
            "log": str(self.work / "engine.log"),
            "session": self.id,
            "model": self.engine.model,
            "effort": self.engine.effort,
        }
        reply, text = self._step(request, answer)
        self.id = reply["session"]
        usage = reply.get("usage")
        spent = usage or {"input": len(prompt) // 3, "output": answer.stat().st_size // 3}
        row = {"level": self.engine.level, "engine": self.engine.name, **spent}
        self.calls.append({**row, "source": "reported" if usage else "estimated"})
        return text

    def _step(self, request: Mapping[str, str], answer: Path) -> tuple[dict[str, Any], str]:
        """Call the adapter; every way it can fail is a failure of the engine, not of the review's form."""
        failed = f"the engine {self.engine.name} failed"
        try:
            done = subprocess.run(
                self.engine.command,
                input=json.dumps(request),
                capture_output=True,
                text=True,
                timeout=ENGINE_TIMEOUT,
                check=False,
            )
            if done.returncode or not answer.is_file():
                reason = _shortened(done.stderr.strip()) or "it wrote no answer"
                raise schema.RecordError(f"{failed}: {reason}")
            reply = json.loads(done.stdout)
            text = answer.read_text(encoding="utf-8")
        except (OSError, subprocess.TimeoutExpired, ValueError) as error:
            raise schema.RecordError(f"{failed}: {error}") from error
        if not isinstance(reply, dict) or not reply.get("session"):
            raise schema.RecordError(f"the adapter of {self.engine.name} reported no session")
        return reply, text


def _shortened(text: str) -> str:
    """Keep both ends of a long failure: an adapter puts the engine's reason first, a crash ends with its own."""
    return text if len(text) <= 2 * _KEPT_OF_FAILURE else f"{text[:_KEPT_OF_FAILURE]}\n...\n{text[-_KEPT_OF_FAILURE:]}"


def _size_line(engine: study.Engine, copy: Path) -> str:
    """Say which engine runs, with which model and effort, and how large the review copy is."""
    files = [path for path in copy.rglob("*") if path.is_file()]
    kilobytes = sum(path.stat().st_size for path in files) / 1024
    return (
        f"{engine.name}: model {engine.model}, effort {engine.effort or 'default'}; "
        f"review copy {len(files)} files, {kilobytes:.0f} KB"
    )


def _spend_line(calls: Sequence[Mapping[str, Any]]) -> str:
    """Sum the tokens the calls spent; `estimated` when any adapter reported no usage."""
    totals = {name: sum(call.get(name, 0) for call in calls) for name in ("input", "cached", "output")}
    return f"spend: input {totals['input']}, cached {totals['cached']}, output {totals['output']} tokens" + (
        " (estimated)" if any(call["source"] == "estimated" for call in calls) else ""
    )


@dataclasses.dataclass(frozen=True)
class Material:
    """Everything a review of one unit needs, checked before any model is called."""

    root: Path
    contract: study.Contract
    unit: units.Unit
    files: tuple[tuple[str, Path], ...]
    answers: tuple[str, ...]
    digest: str
    basis: str
    plan: skeleton.Skeleton | None
    copies: Mapping[str, library.Copy]
    labelled: frozenset[str] = frozenset()
    review: records.ReviewFile | None = None

    def is_answer(self, name: str) -> bool:
        """Whether the file is an answer file by the contract, one deleted from the unit included."""
        return any(fnmatch.fnmatchcase(name, pattern) for pattern in self.contract.answers(self.unit.kind))


def prepare(path: str, root: Path, contract: study.Contract, environ: Mapping[str, str] | None = None) -> Material:
    """Collect the unit's files and sources; refuse a unit that could not be stamped anyway."""
    environ = os.environ if environ is None else environ
    found = units.discover(root, contract)
    unit_id = units.resolve(path, contract.aliases)
    unit = next((unit for unit in found if unit.id == unit_id), None)
    if unit is None:
        raise ValueError(f"no unit {unit_id!r}")
    plan = skeleton.load(unit.brief) if unit.brief.is_file() else None
    if unit.kind == "unit" and plan is None:
        raise ValueError(f"{unit_id} has no {units.BRIEF}: a review needs its outcome and claims")
    report = checks.run(root, contract, [unit_id], environ)
    errors = [str(finding) for finding in report.findings if not finding.is_note]
    if errors:
        raise ValueError("`azvedi check` fails, fix it first:\n" + "\n".join(errors))
    text = unit.article.read_text(encoding="utf-8")
    keys = library.cited(text)
    copies = library.found(keys, root, contract, environ)
    needed = citations.unlabelled(text, contract)  # a labelled entry needs no copy (R43.4)
    wanted = keys if needed is None else [key for key in keys if key.casefold() in needed]
    if missing := [key for key in wanted if key not in copies]:
        raise ValueError(f"no local copy in {contract.sources.manifest} for: {', '.join(missing)}")
    rests_on = digest.basis(unit.kind, contract)
    files = tuple(digest.covered(unit, found, rests_on))
    patterns = contract.answers(unit.kind)
    answers = tuple(name for name, _ in files if any(fnmatch.fnmatchcase(name, pattern) for pattern in patterns))
    return Material(
        root,
        contract,
        unit,
        files,
        answers,
        digest.digest(unit, found, rests_on),
        rests_on.id,
        plan,
        copies,
        labelled=citations.labelled(text, contract),
        review=records.review_of(unit),
    )


def choose(contract: study.Contract, author_family: str, name: str) -> study.Engine:
    """Return the named engine, or the first verifier-level engine of another family than the author's."""
    if not author_family:
        raise ValueError(f"the author's family is unknown: set `author_family` in the unit's {units.BRIEF}")
    if name:
        engine = next((engine for engine in contract.engines if engine.name == name), None)
        if engine is None or engine.family.casefold() == author_family.casefold():
            raise ValueError(f"no engine {name!r} of another family than {author_family!r}")
        _need(engine)
        return engine
    others = [engine for engine in contract.engines if engine.family.casefold() != author_family.casefold()]
    for engine in others:
        if engine.level == "verifier":
            _need(engine)
            return engine
    if levelless := next((engine for engine in others if not engine.level), None):
        _need(levelless)
    known = ", ".join(f"{engine.name} ({engine.family})" for engine in contract.engines) or "none"
    if others:
        raise ValueError(
            f"no verifier-level engine of another family than {author_family!r}; "
            f"a worker-level engine runs only when named with --engine; {study.FILE_NAME} declares: {known}"
        )
    raise ValueError(f"no engine of another family than {author_family!r}; {study.FILE_NAME} declares: {known}")


def _need(engine: study.Engine) -> None:
    """Refuse an engine that lacks the lines a review runs with, showing them and the table to add them to."""
    missing = []
    if not engine.level:
        missing.append('level = "verifier"')
    if not engine.model:
        missing.append('model = "the model id"')
    if missing:
        raise ValueError(
            f"engine {engine.name} cannot review: add {', '.join(missing)} "
            f"under [engines.{engine.name}] in {study.FILE_NAME}"
        )


def named_run(unit: units.Unit) -> str:
    """The run the unit's `[review]` table names; empty when there is no readable table."""
    review = records.review_of(unit)
    return review.run if review else ""


def earlier_rounds(unit: units.Unit, root: Path, contract: study.Contract) -> int:
    """Count the runs of the unit after the one its `[review]` table names: the round a new run would be."""
    current = chain.slug(unit.id)
    named = named_run(unit)
    target = chain.order(named, current) if named else None
    count = 0
    for record in (root / contract.runs).glob(f"*/{records.RUN}"):
        if chain.unit_of(record, contract) != unit.id:
            continue
        if target is None or chain.order(record.parent.name, current) > target:
            count += 1
    return count


def round_note(number: int, limit: int) -> str:
    """Say which round a repeated review is, and from the last one where the stopping rule is."""
    note = f"round {number} of {limit}"
    if number < limit:
        return note
    rule = resources.files("azvedi") / "method" / "revise.md"
    return (
        f"{note}: stop fixing after this one, as {rule} says: minor findings are deferred in the run's result.toml, "
        "but a wrong fact or a blocking finding is never waived"
    )


def review(
    material: Material, engine: study.Engine, work: Path, tell: Callable[[str], None], plan: chain.Start | None = None
) -> Path:
    """Run the review and write its folder; `work` is an empty scratch folder outside the project.

    A `plan` carries what `chain.start` computed before any model call: the base, the hunks, the impact set and the
    earlier findings; its presence is the change mode. Every run stores its snapshot, so a later change run can
    continue from it.
    """
    root, contract = material.root, material.contract
    mode = "change" if plan is not None else "full"
    planned = material.plan
    needed = [claim.execution for claim in planned.claims if claim.planned_evidence == "E5"] if planned else []
    names = list(dict.fromkeys(needed))
    engine = engine.for_mode(mode)
    tell(f"running the code again: {len(names)}")
    outputs = rerun.run(names, planned, root) if planned else []
    if _digest(material) != material.digest:
        raise ValueError(f"running the code changed the files of {material.unit.id}; review it again")
    snapshot = changes.snapshot(material.unit, material.files, digest.basis(material.unit.kind, contract))
    split = _split(material, plan)
    served = _served(material, plan)
    _build_copy(material, outputs, work / "copy", plan, split)
    tell(_size_line(engine, work / "copy"))
    session = Session(engine, work)
    method = (resources.files("azvedi") / "method" / "review.md").read_text(encoding="utf-8")
    changes_method = ""
    if mode == "change":
        changes_method = (resources.files("azvedi") / "method" / "review-changes.md").read_text(encoding="utf-8")
    template = _REVIEW_CHANGE if mode == "change" else _REVIEW
    language = f"the language with code `{contract.language}`"
    attempt, answers = "", ""
    solve = plan is None or plan.self_check
    if material.answers and solve:
        tell(f"{engine.name}: solving the self-check")
        attempt = session.ask(method + changes_method + _ATTEMPT.format(language=language))
        _copy_files(material, work / "copy", material.answers)
        answers = f"The reference answer is now in your folder: {', '.join('unit/' + a for a in material.answers)}.\n"
        if plan is not None:
            (work / "copy" / "changes-answers.md").write_text(
                changes.changes_text(split[0], None, split[1], "Changed answer files and earlier findings"),
                encoding="utf-8",
            )
        else:
            _write_remarks(material, work / "copy")
    elif material.answers:  # a change run the self-check rule leaves untouched (R24.16)
        _copy_files(material, work / "copy", material.answers)
        answers = _SKIPPED.format(files=", ".join("unit/" + a for a in material.answers))
        (work / "copy" / "changes-answers.md").write_text(
            changes.changes_text(split[0], None, split[1], "Changed answer files and earlier findings"),
            encoding="utf-8",
        )
    tell(f"{engine.name}: reviewing")
    ask = template.format(answers=answers, language=language)
    result = _result(session, ask if session.id else method + changes_method + ask, mode, plan, material.labelled)
    folder = _new_folder(material.unit, root, contract)
    (folder / records.SNAPSHOT).write_text(snapshot, encoding="utf-8")
    record = {
        "schema": 1,
        "id": folder.name,
        "mode": mode,
        "unit": material.unit.id,
        "digest": material.digest,
        "basis": material.basis,
        "snapshot": _hash(snapshot),
        "pack": _hash(method + changes_method + _ATTEMPT + template + _tree(work / "copy")),
        "checklist": _hash(method + changes_method),
        "method": azvedi.__version__,
        "check_errors": 0,
        "copy": [name for name, _ in material.files if name not in material.answers],
        "independence": "cross-family",
        "contaminated": "unknown",
        "author": {"engine": "", "family": planned.author_family if planned else "", "assumed": False},
        "reviewer": {
            "engine": engine.name,
            "family": engine.family,
            "session": session.id,
            "level": engine.level,
            "model": engine.model,
            **({"effort": engine.effort} if engine.effort else {}),
        },
        **({"self_check": _self_check_row(solve=solve, attempt=attempt)} if material.answers else {}),
        **({"base": {"run": plan.base_run, "digest": plan.base_digest}} if plan else {}),
        **({"hunk": [_hunk_row(hunk) for hunk in plan.hunks]} if plan else {}),
        **({"impact": {"sections": list(plan.impact.sections), "claims": list(plan.impact.claims)}} if plan else {}),
        **({"previous": [_previous_row(row) for row in plan.previous]} if plan else {}),
        "span": [{"key": key, "locator": records.WHOLE, "sha256": c.sha256} for key, c in served.items()],
        "rerun": [_rerun_row(output) for output in outputs],
        "call": session.calls,
    }
    schema.validated(record, "run", records.RUN)
    (folder / records.RUN).write_text(toml.dumps(record, "Written by azvedi; do not edit."), encoding="utf-8")
    (folder / records.RESULT).write_text(
        toml.dumps(result, "The reviewer's answer; triage adds [[disposition]] rows."), encoding="utf-8"
    )
    (folder / "report.md").write_text(_report(record, result, attempt, plan), encoding="utf-8")
    tell(_spend_line(session.calls))
    return folder


def _served(material: Material, plan: chain.Start | None) -> Mapping[str, library.Copy]:
    """The copies the pack serves: all of them in a full review; in a change run those R24.17 names, all when none."""
    if plan is None or not plan.served:
        return material.copies
    wanted = {key.casefold() for key in plan.served}  # the plan may write a key in another letter case
    served = {key: copy for key, copy in material.copies.items() if key.casefold() in wanted}
    return served or material.copies


def _self_check_row(*, solve: bool, attempt: str) -> dict[str, Any]:
    """What the run record says of the self-check: the attempt, or why a change run did not ask for one (R24.16)."""
    if solve:
        return {"attempt": _hash(attempt), "revealed_after_attempt": True}
    reason = "the change touches neither the answer files, the self-check part nor a claim marked in it"
    return {"solved_again": False, "reason": reason}


def _split(
    material: Material, plan: chain.Start | None
) -> tuple[tuple[records.Hunk, ...], tuple[records.PreviousRow, ...]]:
    """What is served only after the reviewer's attempt: the hunks of the answer files and every earlier finding.

    A finding about any place may name the right answer, so none is shown before the attempt.
    """
    if plan is None or not material.answers:
        return (), ()
    return tuple(hunk for hunk in plan.hunks if material.is_answer(hunk.file)), plan.previous


def _hunk_row(hunk: records.Hunk) -> dict[str, Any]:
    return {
        key: value
        for key, value in (
            ("id", hunk.id),
            ("file", hunk.file),
            ("section", hunk.section),
            ("old", hunk.old),
            ("new", hunk.new),
        )
        if value
    }


def _previous_row(row: records.PreviousRow) -> dict[str, Any]:
    note = row.finding
    return {
        "id": row.id,
        **({"run": row.run} if row.run else {}),
        "finding": {
            "severity": note.severity,
            "blocking": note.blocking,
            "place": note.place,
            "text": note.text,
            **({"decision": note.decision} if note.decision else {}),
            **({"reason": note.reason} if note.reason else {}),
        },
    }


def _digest(material: Material) -> str:
    found = units.discover(material.root, material.contract)
    return digest.digest(material.unit, found, digest.basis(material.unit.kind, material.contract))


def _build_copy(
    material: Material,
    outputs: Sequence[rerun.Output],
    copy: Path,
    plan: chain.Start | None = None,
    split: tuple[tuple[records.Hunk, ...], tuple[records.PreviousRow, ...]] = ((), ()),
) -> None:
    contract = material.contract
    _copy_files(material, copy, [name for name, _ in material.files if name not in material.answers])
    given = _served(material, plan)
    (copy / "sources").mkdir(parents=True)
    index = ["# Sources: key = file"]
    for number, (key, source) in enumerate(given.items(), 1):
        name = f"{number:02}.txt"
        (copy / "sources" / name).write_text(library.text_of(source, contract.sources.pdf_text), encoding="utf-8")
        index.append(f"- `{key}` = {name}")
    others = [key for key in material.copies if key not in given]
    if others:  # R24.17: the index names the keys the pack does not serve
        index.append(f"Not given: {', '.join(others)}")
    if material.labelled:  # R43.4: the article says itself that nobody read them
        index.append("# Not verified, support nothing")
        index += [f"- `{key}`" for key in sorted(material.labelled)]
    (copy / "sources" / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    (copy / "rerun").mkdir()
    for output in outputs:
        text = f"exit status {output.exit_status}\n\n{output.text}"
        (copy / "rerun" / f"{output.execution}.txt").write_text(text, encoding="utf-8")
    if plan is not None:
        (copy / "changes.md").write_text(
            changes.changes_text(
                tuple(hunk for hunk in plan.hunks if hunk not in split[0]),
                plan.impact,
                tuple(row for row in plan.previous if row not in split[1]),
                f"What changed since {plan.base_run}",
            ),
            encoding="utf-8",
        )
    elif not material.answers:
        _write_remarks(material, copy)


def _write_remarks(material: Material, copy: Path) -> None:
    """Give the reviewer the kept remarks; with an answer file only after the attempt, as they may name the answer."""
    if material.review is not None and (material.review.rejected or material.review.deferred):
        (copy / "remarks.md").write_text(_remarks_text(material.review), encoding="utf-8")


def _remarks_text(review: records.ReviewFile) -> str:
    """The remarks an earlier review kept, so the reviewer does not report them again."""
    lines = ["# Kept remarks", ""]
    if review.rejected:
        lines += ["Rejected, each with the reason it was rejected for:", ""]
        lines += [
            f"- **{row.id}** ({row.severity}, {row.place}): {row.text} Reason: {row.reason}" for row in review.rejected
        ]
        lines.append("")
    if review.deferred:
        lines += ["Deferred:", ""]
        lines += [f"- **{row.id}** ({row.severity}, {row.place}): {row.text}" for row in review.deferred]
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def _copy_files(material: Material, copy: Path, names: Sequence[str]) -> None:
    for name, file in material.files:
        if name in names:
            target = copy / "unit" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(file.read_bytes())


def _result(
    session: Session, prompt: str, mode: str, plan: chain.Start | None, labelled: frozenset[str]
) -> dict[str, Any]:
    """Ask for the review.

    An answer of the wrong form gets one chance to correct the form, and one that withholds the stamp without a
    finding gets one more; then the answer stands as it is.
    """
    known = (
        ({hunk.id for hunk in plan.hunks}, {row.id for row in plan.previous}) if plan is not None else (set(), set())
    )
    try:
        record = _parsed(session.ask(prompt), mode, *known, labelled)
    except ValueError as error:
        record = _parsed(session.ask(_RETRY.format(problem=error)), mode, *known, labelled)
    lacking = _without_a_finding(record)
    if not lacking:
        return record
    try:  # a review is never lost for this: the first answer stands when the retry does not fit or the engine fails
        return _parsed(session.ask(_REFUSAL.format(what=lacking)), mode, *known, labelled)
    except (ValueError, schema.RecordError):
        return record


def _without_a_finding(record: Mapping[str, Any]) -> str:
    """What in the answer withholds the stamp yet names no major or blocking finding; empty when all have one."""
    if any(row["severity"] == "major" or row["blocking"] for row in record.get("finding", [])):
        return ""
    lacking = []
    if not record["inventory_complete"]:
        lacking.append("inventory_complete = false")
    if not record["coverage_confirmed"]:
        lacking.append("coverage_confirmed = false")
    lacking += [
        f"the row for claim {row['claim']!r} is {row['outcome']}"
        for row in record.get("source", [])
        if row["outcome"] in ("partial", "contradicts")
    ]
    return "; ".join(lacking)


def _parsed(
    answer: str, mode: str, hunk_ids: set[str], previous_ids: set[str], labelled: frozenset[str]
) -> dict[str, Any]:
    blocks = _JSON_BLOCK.findall(answer)
    raw = json.loads(blocks[-1] if blocks else answer)
    if not isinstance(raw, dict) or raw.get("disposition"):
        raise ValueError("expected an object without `disposition`: the triage is not the reviewer's")
    if mode == "full" and any(key in raw for key in ("impact_bounded", "hunk", "previous")):
        raise ValueError("a full answer carries no impact_bounded, hunk or previous rows")
    try:
        record = schema.validated(raw, "result", "the reviewer's answer")
    except schema.RecordError as error:
        raise ValueError(str(error)) from error
    # triage appends its own tables, so the file must not close them with an empty inline array
    record = {
        key: value
        for key, value in record.items()
        if key != "disposition" and not (isinstance(value, list) and not value)
    }
    for row in record.get("source", []):  # R43.4: a labelled source was never read, so it proves nothing
        if labelled and row["evidence"] in ("E1", "E2", "E3") and row.get("key", "").casefold() in labelled:
            raise ValueError(
                f"the source row for claim {row['claim']!r} is {row['evidence']} on {row['key']}, which the article "
                "labels as not read: a labelled source gives no evidence row"
            )
    if mode != "full":
        _known_ids(record.get("hunk", []), hunk_ids, "hunk")
        _known_ids(record.get("previous", []), previous_ids, "earlier finding")
        named = {row["id"] for row in record.get("finding", [])} | previous_ids
        for row in record.get("hunk", []):
            if row["outcome"] == "finding" and row.get("finding") not in named:
                raise ValueError(f"hunk {row['id']} must name a finding of this answer or a P-id")
    return record


def _known_ids(rows: Sequence[Mapping[str, Any]], known: set[str], what: str) -> None:
    """An unknown or repeated id in the answer goes to the retry; a missing one does not (the gate names it)."""
    seen: set[str] = set()
    for row in rows:
        if row["id"] not in known:
            raise ValueError(f"the answer has an unknown {what} {row['id']}")
        if row["id"] in seen:
            raise ValueError(f"the answer repeats {what} {row['id']}")
        seen.add(row["id"])


def _rerun_row(output: rerun.Output) -> dict[str, Any]:
    values = [
        {"label": row.label, "expected": row.value, "got": got, "ok": rerun.is_within(got, row)}
        for row in output.expected
        if (got := output.values.get(row.label)) is not None
    ]
    return {"execution": output.execution, "exit_status": output.exit_status, "values": values}


def _new_folder(unit: units.Unit, root: Path, contract: study.Contract) -> Path:
    """Name the run after the unit, then a counter.

    The counter never repeats the number the `[review]` table names: after the runs folder was deleted, a new run
    continues from the accepted one. A runs folder the driver creates holds a `.gitignore` that ignores all of it;
    an existing folder gets none.
    """
    slug = chain.slug(unit.id)
    runs = root / contract.runs
    fresh = not runs.is_dir()
    accepted = named_run(unit).removeprefix(f"{slug}-")
    number = int(accepted) + 1 if accepted.isdecimal() else 1
    while (folder := derived.run_folder(root, contract, f"{slug}-{number}")).exists():
        number += 1
    if fresh:
        runs.mkdir(parents=True)
        (runs / ".gitignore").write_text("*\n", encoding="utf-8")
    folder.mkdir(parents=True)
    return folder


def _report(record: Mapping[str, Any], result: Mapping[str, Any], attempt: str, plan: chain.Start | None = None) -> str:
    reviewer = record["reviewer"]
    lines = [
        f"# Review {record['id']}",
        "",
        f"`{record['unit']}` · digest `{record['digest'][:12]}` · {reviewer['engine']} ({reviewer['family']})",
        "",
        f"- list of claims complete: {'yes' if result['inventory_complete'] else 'no'}",
        f"- outcome delivered: {'yes' if result['coverage_confirmed'] else 'no'}",
        "",
        "## Findings",
        "",
        *(map(_finding_line, result["finding"]) if result.get("finding") else ["None."]),
        "",
        "## Claims",
        "",
        "| claim | evidence | place | outcome |",
        "|---|---|---|---|",
        *(
            f"| {row['claim']} | {row['evidence']} | {row.get('key', '')} {row.get('locator', '')} | {row['outcome']} |"
            for row in result.get("source", [])
        ),
    ]
    if plan is not None:
        lines += _changes_section(plan, result)
    if attempt:
        lines += ["", "## The reviewer's own solution of the self-check", "", attempt.strip()]
    return "\n".join(lines) + "\n"


def _changes_section(plan: chain.Start, result: Mapping[str, Any]) -> list[str]:
    """The base, the hunks with their outcome and the earlier findings with theirs (change mode)."""
    hunks = {row["id"]: row for row in result.get("hunk", [])}
    earlier = {row["id"]: row for row in result.get("previous", [])}
    lines = [
        "",
        "## Changes",
        "",
        f"- base: {plan.base_run} · digest `{plan.base_digest[:12]}`",
        f"- impact bounded: {'yes' if result.get('impact_bounded') else 'no'}",
        "",
    ]
    lines += [f"- hunk {hunk.id}: {_outcome(hunks.get(hunk.id))}" for hunk in plan.hunks]
    lines += [f"- earlier {row.id}: {_outcome(earlier.get(row.id))}" for row in plan.previous]
    return lines


def _outcome(row: Mapping[str, Any] | None) -> str:
    if row is None:
        return "no answer"
    return row["outcome"] + (f" ({row['finding']})" if row.get("finding") else "")


def _finding_line(row: Mapping[str, Any]) -> str:
    weight = f"{'blocking, ' if row['blocking'] else ''}{row['severity']}"
    return f"- **{row['id']}** ({weight}), {row['place']}: {row['text']}"


def _tree(folder: Path) -> str:
    files = sorted(path for path in folder.rglob("*") if path.is_file())
    return "".join(f"{path.relative_to(folder)}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n" for path in files)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
