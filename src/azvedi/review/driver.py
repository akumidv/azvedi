"""Running one full review of a unit by an engine of another family and recording it."""

from __future__ import annotations

import dataclasses
import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import Any

import azvedi
from azvedi import work
from azvedi.checks import citations, rules
from azvedi.checks import run as checks
from azvedi.contract import schema, skeleton, study, units
from azvedi.review import chain, changes, records, rerun, toml
from azvedi.sources import library
from azvedi.status import canonical, derived, digest

ENGINE_TIMEOUT = 3600
_OUT_OF_REACH = 75  # the exit status an adapter gives when the engine cannot be reached (R46)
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
    {{"claim": "ID from the plan", "evidence": "E1", "key": "source key as in sources/INDEX.md",
      "locator": "section, page or equation", "outcome": "supports"}},
    {{"claim": "ID of a claim that rests on code", "evidence": "E5", "outcome": "supports"}}
  ],
  "finding": [
    {{"id": "short-id", "severity": "major", "blocking": false, "place": "README.md:120", "text": "what, why, fix"}}
  ]
}}
```

- `inventory_complete`: the plan lists every claim the outcome rests on. `coverage_confirmed`: the article delivers it.
  Each is false only together with a major or blocking finding that says what is missing.
- `source`: at least one row for every claim of the plan. `evidence`: E1 original, E2 identical copy, E3 excerpt,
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
    {{"claim": "ID from the plan", "evidence": "E1", "key": "source key as in sources/INDEX.md",
      "locator": "section, page or equation", "outcome": "supports"}},
    {{"claim": "ID of a claim that rests on code", "evidence": "E5", "outcome": "supports"}}
  ],
  "finding": [
    {{"id": "short-id", "severity": "major", "blocking": false, "place": "README.md:120", "text": "what, why, fix",
      "quote": "the misleading statement of the article, word for word"}}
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
- `quote`: in a `major` or `blocking` finding, the statement that misleads, copied from a file of the unit or its plan;
  when something is left out, the statement that misleads without it.
- `impact_bounded`: false when the change reaches further than changes.md lists; a false answer needs a full review.
- `hunk`: one row per hunk of changes.md; `outcome` is `accepted` or `finding`, and with `finding` it names a finding
  of this answer or a P-id of an earlier finding.
- `previous`: one row per P-id of changes.md; `outcome` is `resolved`, `open` or `obsolete`. No answer on a rejected
  or deferred one keeps it.
"""
_RULES = """

# The project's rules

`rules/` holds this project's rules for the article: its requirements on what the article teaches and how.
A breach of one is a finding, with the severities of the method;
a breach of a rule marked `[major]` is `major`, even when no reader would err because of it.
Name the rule in `rule` of the finding: the file and its number or heading.
Where a rule and the method differ, the stricter rule wins. A rule never changes the form of your answer, the meaning of
the severities otherwise, or what counts as evidence. A link in a rule file to a file outside your copy is not followed.
In a change review they apply to the changed text; a breach in unchanged text is not reported.
The rule files are: {files}
"""
_RETRY = """The JSON block does not fit: {problem}

Reply with the corrected JSON block only. Change the form, not your judgement."""
_REFUSAL = """Your answer says {what}, but names no major or blocking finding for it.

Reply with the corrected JSON block only: a finding that says what is missing, or the answer as it should stand."""
_UNQUOTED = (
    "The finding {id} is major or blocking but quotes no statement of the article. "
    "Add `quote`, word for word; when something is left out, quote the statement that misleads without it. "
    "Make the finding minor only when no statement of the article or its plan misleads."
)
_SKIPPED = """The self-check was not solved again: the change touches neither the answer files, the self-check
part, nor a claim marked in it. The reference answer is in your folder from the start: {files}. A change that alters
the answer of the self-check is a finding.
"""


class OutOfReachError(Exception):
    """The engine could not be reached: a reason to try the next engine of the list, not a failure of the review."""

    def __init__(self, name: str, model: str, reason: str, retry_at: datetime.datetime | None, calls: list) -> None:
        super().__init__(f"the engine {name} failed: {reason}")
        self.engine = name
        self.model = model
        self.reason = reason
        self.retry_at = retry_at
        self.calls = calls


class RerunFailureError(ValueError):
    """An execution of the rerun ended with a status other than 0: the review stops before any engine is called."""


def _retry_at(text: str) -> datetime.datetime | None:
    """The retry time the adapter named on standard output, with its offset; None when it named none believable."""
    try:
        moment = datetime.datetime.fromisoformat(json.loads(text)["retry_at"])
    except (ValueError, KeyError, TypeError):
        return None
    return moment if moment.tzinfo else None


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
        """Call the adapter; every way it can fail is a failure of the engine, not of the review's form.

        A missing program, a timeout and an exit status of 75 are out of reach instead (R46).
        """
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
        except FileNotFoundError as error:
            raise OutOfReachError(self.engine.name, self.engine.model, str(error), None, self.calls) from error
        except subprocess.TimeoutExpired as error:
            raise OutOfReachError(self.engine.name, self.engine.model, str(error), None, self.calls) from error
        except OSError as error:
            raise schema.RecordError(f"{failed}: {error}") from error
        if done.returncode == _OUT_OF_REACH:
            reason = _shortened(done.stderr.strip()) or "exit status 75 with no reason"
            raise OutOfReachError(self.engine.name, self.engine.model, reason, _retry_at(done.stdout), self.calls)
        if done.returncode or not answer.is_file():
            reason = _shortened(done.stderr.strip()) or "it wrote no answer"
            raise schema.RecordError(f"{failed}: {reason}")
        try:
            reply = json.loads(done.stdout)
            text = answer.read_text(encoding="utf-8")
        except (OSError, ValueError) as error:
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
    rules: tuple[Path, ...] = ()  # the project's rule files this review serves (R45); empty when none are declared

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
    plan = skeleton.load(unit.data)
    if unit.kind == "unit" and plan is None:
        raise ValueError(f"{unit_id} has no plan ([plan] in its data file): a review needs its outcome and claims")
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
        rules=rules.serving(root, contract, unit),
    )


def choose(contract: study.Contract, author_family: str, name: str) -> study.Engine:
    """Return the named engine, or the first verifier-level engine of another family than the author's."""
    if not author_family:
        raise ValueError("the author's family is unknown: set `author_family` in the unit's plan")
    if name:
        engine = next((engine for engine in contract.engines if engine.name == name), None)
        if engine is None or engine.family.casefold() == author_family.casefold():
            raise ValueError(f"no engine {name!r} of another family than {author_family!r}")
        _need(engine)
        return engine
    others = _others(contract, author_family)
    for engine in others:
        if engine.level == "verifier":
            _need(engine)
            return engine
    if levelless := next((engine for engine in others if not engine.level), None):
        _need(levelless)
    raise _none_left(contract, author_family, others)


def _others(contract: study.Contract, author_family: str) -> list[study.Engine]:
    """The engines of another family than the author's."""
    return [engine for engine in contract.engines if engine.family.casefold() != author_family.casefold()]


def _none_left(contract: study.Contract, author_family: str, others: Sequence[study.Engine]) -> ValueError:
    """The error `choose` raises when no engine of another family can review, naming every engine it declares."""
    known = ", ".join(f"{engine.name} ({engine.family})" for engine in contract.engines) or "none"
    if others:
        return ValueError(
            f"no verifier-level engine of another family than {author_family!r}; "
            f"a worker-level engine runs only when named with --engine; {study.FILE_NAME} declares: {known}"
        )
    return ValueError(f"no engine of another family than {author_family!r}; {study.FILE_NAME} declares: {known}")


@dataclasses.dataclass(frozen=True)
class Order:
    """The engines a review tries, in order, with the author's family and the retry setting (R46)."""

    engines: tuple[study.Engine, ...]
    author_family: str
    retry_minutes: int


@dataclasses.dataclass
class Left:
    """What the engines that were out of reach leave for the run record of the review that stands (R46)."""

    replaced: list[dict[str, str]] = dataclasses.field(default_factory=list)
    spent: list[dict[str, Any]] = dataclasses.field(default_factory=list)


def order(contract: study.Contract, author_family: str, name: str, environ: Mapping[str, str] | None = None) -> Order:
    """The engines a review tries, in order: the machine's `[work]` list, else the project's, else `[engines]`.

    An engine named with --engine is the only candidate: it is always tried and never replaced (R46.3, R46.4).
    """
    if not author_family:
        raise ValueError("the author's family is unknown: set `author_family` in the unit's plan")
    if name:
        engines = (choose(contract, author_family, name),)
    else:
        listed = _listed(contract, environ)
        engines = listed if listed is not None else tuple(contract.engines)
    return Order(engines, author_family, _retry_minutes(contract, environ))


def _listed(contract: study.Contract, environ: Mapping[str, str] | None) -> tuple[study.Engine, ...] | None:
    """The engines of the `[work].review` list that decides, in its order; None: no list, `[engines]` decides."""
    entries, source = _work_entries(contract, environ)
    if entries is None:
        return None
    engines = []
    for text in entries:
        entry = work.parse_entry(text, source)
        engine = next((one for one in contract.engines if one.name == entry.engine), None)
        if engine is None:
            raise ValueError(f"unknown engine {entry.engine!r} in {source}")
        engines.append(_apply(engine, entry))
    return tuple(engines)


def _retry_minutes(contract: study.Contract, environ: Mapping[str, str] | None) -> int:
    """How long an engine out of reach is remembered: the machine's setting when it names one, else the project's."""
    machine_work = work.machine(os.environ if environ is None else environ)
    if machine_work and machine_work.retry_minutes is not None:
        return machine_work.retry_minutes
    return contract.work.retry_minutes


def _work_entries(contract: study.Contract, environ: Mapping[str, str] | None) -> tuple[tuple[str, ...] | None, str]:
    """The `[work].review` list that decides and the file it was read from; None: the contract holds no list.

    The machine's file replaces what it names on that machine (R46.5).
    """
    environ = os.environ if environ is None else environ
    machine_work = work.machine(environ)
    if machine_work and machine_work.review is not None:
        return machine_work.review, str(work.machine_path(environ))
    if contract.work.review:
        return contract.work.review, study.FILE_NAME
    return None, ""


def _apply(engine: study.Engine, entry: work.Entry) -> study.Engine:
    """The engine with the entry's model and effort.

    An effort in the entry holds for every mode; the engine's `effort_by_mode` only when the entry holds none.
    """
    model = entry.model or engine.model
    if entry.effort:
        return dataclasses.replace(engine, model=model, effort=entry.effort, effort_by_mode={})
    return dataclasses.replace(engine, model=model)


def _ineligible(engine: study.Engine, author_family: str) -> str:
    """Why a driver-chosen engine may not review: the author's family, the worker level, the missing level.

    Empty when it may (R46.2: such an engine is passed over and named when the list is used up).
    """
    if engine.family.casefold() == author_family.casefold():
        return f"of the author's family {author_family!r}"
    if engine.level == "worker":
        return "worker-level, runs only when named with --engine"
    if not engine.level:
        return "without a level, a review refuses it"
    return ""


def _stop_message(reasons: Sequence[tuple[str, str]]) -> ValueError:
    """The error when the list is used up: it names each engine and its reason (R46.2)."""
    lines = ["no engine could run; each engine and its reason:"]
    lines += [f"  {name}: {reason}" for name, reason in reasons]
    return ValueError("\n".join(lines))


def _exhausted(
    contract: study.Contract,
    author_family: str,
    *,
    tried: bool,
    remembered: bool,
    reasons: Sequence[tuple[str, str]],
) -> ValueError:
    """The error of a used-up list: choose's message when no engine ran, else each engine and its reason."""
    if not tried and not remembered:
        others = _others(contract, author_family)
        if levelless := next((engine for engine in others if not engine.level), None):
            _need(levelless)  # refuse it with the line to add, as choose does
        return _none_left(contract, author_family, others)
    return _stop_message(reasons)


def review_chain(
    material: Material,
    order: Order,
    tell: Callable[[str], None],
    plan: chain.Start | None = None,
    *,
    named: bool = False,
) -> tuple[Path, study.Engine, Path]:
    """Run the engines of the order until one reviews; an engine out of reach is replaced by the next (R46).

    Returns the run's folder, the engine that reviewed and the work folder. The next engine starts from the
    beginning in a new work folder, with nothing of the first one's answers; a failure that is not of access stops
    the review as it does today, and a failed rerun leaves no scratch folder behind (R47.1). An engine named with
    --engine is always tried, never replaced, never remembered.
    """
    now = datetime.datetime.now().astimezone()
    memory = material.root / work.MEMORY
    down = {(row.engine, row.model): row for row in work.load(memory)}
    left = Left()
    reasons: list[tuple[str, str]] = []
    tried = remembered = False
    for candidate in order.engines:
        engine = candidate
        if not named and (reason := _ineligible(engine, order.author_family)):
            reasons.append((engine.name, reason))
            tell(f"{engine.name}: skipped, {reason}")
            continue
        _need(engine)
        if not named:
            row = down.get((engine.name, engine.model))
            when = work.next_try(row, now, order.retry_minutes) if row else None
            if when:
                remembered = True
                at = when.isoformat(timespec="minutes")
                reasons.append((engine.name, f"{row.reason}; next try at {at}"))
                left.replaced.append({"engine": engine.name, "model": engine.model, "reason": row.reason})
                tell(f"{engine.name}: skipped, {row.reason}; next try at {at}")
                continue
        folder = Path(tempfile.mkdtemp(prefix="azvedi-review-"))
        tell(f"scratch folder {folder} (kept if the review fails)")
        try:
            run_folder = review(material, engine, folder, tell, plan=plan, left=left)
        except RerunFailureError:  # R47.1: the failed review leaves nothing behind, not even the empty scratch folder
            shutil.rmtree(folder, ignore_errors=True)
            raise
        except OutOfReachError as failure:
            if named:
                raise schema.RecordError(f"the engine {engine.name} failed: {failure.reason}") from failure
            shutil.rmtree(folder, ignore_errors=True)
            tried = True
            reasons.append((engine.name, f"out of reach, the engine {engine.name} failed: {failure.reason}"))
            left.replaced.append({"engine": engine.name, "model": engine.model, "reason": failure.reason})
            left.spent.extend(failure.calls)
            now = datetime.datetime.now().astimezone()  # the review may have run for long before it failed
            reached = work.Down(engine.name, engine.model, failure.reason, now, failure.retry_at)
            work.remember(memory, reached)
            when = work.next_try(reached, now, order.retry_minutes)
            at = f"; next try at {when.isoformat(timespec='minutes')}" if when else ""
            tell(f"{engine.name}: out of reach, {failure.reason}{at}")
            continue
        else:
            work.forget(memory, engine.name, engine.model)
            return run_folder, engine, folder
    raise _exhausted(material.contract, order.author_family, tried=tried, remembered=remembered, reasons=reasons)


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


def earlier_rounds(unit: units.Unit, root: Path, contract: study.Contract) -> chain.Rounds:
    """The rounds behind a new run: the runs after the one the `[review]` table names, from the last full one on."""
    return chain.rounds(unit.id, root, contract, stamped=named_run(unit))


def round_note(counted: chain.Rounds, limit: int) -> str:
    """Say which round a repeated review is, and from the last one where the stopping rule is."""
    note = f"round {counted.number} of {limit}"
    if counted.has_full:
        note += " since the full review"
        if counted.since_stamp != counted.number:
            note += f" ({counted.since_stamp} runs since the stamp)"
    if counted.number < limit:
        return note
    rule = resources.files("azvedi") / "method" / "revise.md"
    return (
        f"{note}: stop fixing after this one, as {rule} says: minor findings are deferred in the run's result.toml, "
        "but a wrong fact or a blocking finding is never waived"
    )


def review(  # noqa: PLR0913, PLR0915 — a review runs with its inputs and writes its record, both whole
    material: Material,
    engine: study.Engine,
    work: Path,
    tell: Callable[[str], None],
    *,
    plan: chain.Start | None = None,
    left: Left | None = None,
) -> Path:
    """Run the review and write its folder; `work` is an empty scratch folder outside the project.

    A `plan` carries what `chain.start` computed before any model call: the base, the hunks, the impact set and the
    earlier findings; its presence is the change mode. Every run stores its snapshot, so a later change run can
    continue from it. `left` carries the engines that were out of reach before this one (R46): their rows and their
    spend join the record of the run that stands.
    """
    left = left or Left()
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
    if failed := [output for output in outputs if output.exit_status != 0]:  # R47.1: a failed rerun stops the review
        raise RerunFailureError(rerun.failure_text(failed, planned))
    snapshot = changes.snapshot(material.unit, material.files, digest.basis(material.unit.kind, contract))
    split = _split(material, plan)
    served = _served(material, plan)
    _build_copy(material, outputs, work / "copy", plan, split)
    tell(_size_line(engine, work / "copy"))
    session = Session(engine, work)
    pages = resources.files("azvedi") / "method"
    method = "\n\n".join((pages / page).read_text(encoding="utf-8") for page in ("review.md", "content.md"))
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
    rules_part = _rules_part(material)
    ask = template.format(answers=answers, language=language) + rules_part
    texts = _statements(material) if mode == "change" else None
    prompt = ask if session.id else method + changes_method + ask
    result = _result(session, prompt, plan, material.labelled, texts)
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
        "pack": _hash(method + changes_method + _ATTEMPT + template + rules_part + _tree(work / "copy")),
        "checklist": _hash(method + changes_method),
        "method": azvedi.__version__,
        "check_errors": 0,
        "copy": [
            *(name for name, _ in material.files if name not in material.answers),
            *([material.unit.data.name] if records.plan_text(material.unit) is not None else []),
        ],
        **({"rules": _rule_rows(root, material.rules)} if material.rules else {}),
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
        "call": [*left.spent, *session.calls],
        **({"replaced": [dict(row) for row in left.replaced]} if left.replaced else {}),
    }
    schema.validated(record, "run", records.RUN)
    (folder / records.RUN).write_text(toml.dumps(record, "Written by azvedi; do not edit."), encoding="utf-8")
    (folder / records.RESULT).write_text(
        toml.dumps(result, "The reviewer's answer; triage adds [[disposition]] rows."), encoding="utf-8"
    )
    report = _report(record, result, attempt, plan, _unquoted(result, texts))
    (folder / "report.md").write_text(report, encoding="utf-8")
    tell(_spend_line(session.calls))
    return folder


def _rules_part(material: Material) -> str:
    """The prompt part naming the rule files of the copy; empty when the review serves no rules (R45.1, R45.3)."""
    if not material.rules:
        return ""
    return _RULES.format(files=", ".join(f"rules/{name}" for name in _rule_names(material.rules)))


def _rule_names(sources: Sequence[Path]) -> list[str]:
    """One name per rule file in `rules/` of the copy: its own, suffixed when another rule file already took it."""
    taken: set[str] = set()
    names = []
    for source in sources:
        stem, dot, suffix = source.name.partition(".")
        name = source.name
        number = 1
        while name in taken:
            number += 1
            name = f"{stem}-{number}{dot}{suffix}"
        taken.add(name)
        names.append(name)
    return names


def _rule_rows(root: Path, sources: Sequence[Path]) -> list[dict[str, str]]:
    """The run record's rows for the rule files a run served: their path from the project root and the sha256 served."""
    return [
        {"path": source.relative_to(root).as_posix(), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
        for source in sources
    ]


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
            **({"quote": note.quote} if note.quote else {}),
            **({"rule": note.rule} if note.rule else {}),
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
    # R41.13: the plan as the author wrote it, without the earlier verdict
    author_text = records.plan_text(material.unit)
    if author_text is not None:
        target = copy / "unit" / material.unit.data.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(author_text, encoding="utf-8", newline="")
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
    if material.rules:  # R45.1: the project's rules under their own names; a taken name gets a suffix
        names = _rule_names(material.rules)
        (copy / "rules").mkdir()
        for source, name in zip(material.rules, names, strict=True):
            (copy / "rules" / name).write_bytes(source.read_bytes())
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
    session: Session,
    prompt: str,
    plan: chain.Start | None,
    labelled: frozenset[str],
    texts: Sequence[str] | None,
) -> dict[str, Any]:
    """Ask for the review.

    An answer of the wrong form gets one chance to correct the form. One that withholds the stamp without a finding,
    or holds it back with a finding that quotes no statement (`texts`, change mode), gets one more question; then the
    answer stands as it is. The two never meet: the first needs an answer without a major or blocking finding.
    """
    mode = "full" if plan is None else "change"
    known = (
        ({hunk.id for hunk in plan.hunks}, {row.id for row in plan.previous}) if plan is not None else (set(), set())
    )
    try:
        record = _parsed(session.ask(prompt), mode, *known, labelled)
    except ValueError as error:
        record = _parsed(session.ask(_RETRY.format(problem=error)), mode, *known, labelled)
    if lacking := _without_a_finding(record):
        question = _REFUSAL.format(what=lacking)
    elif unquoted := _unquoted(record, texts):
        lines = [_UNQUOTED.format(id=name) for name in unquoted]
        question = "\n".join([*lines, "", "Reply with the corrected JSON block only."])
    else:
        return record
    try:  # a review is never lost for this: the first answer stands when the retry does not fit, the engine fails
        # or it is out of reach (R12.21 keeps its rule here; a failure of the step before starts the next engine)
        return _parsed(session.ask(question), mode, *known, labelled)
    except (ValueError, schema.RecordError, OutOfReachError):
        return record


def _statements(material: Material) -> list[str]:
    """The text files of the reviewed copy and the plan, whitespace collapsed; a quote is looked for in them."""
    texts = [canonical.text_of(file.read_bytes()) for _, file in material.files]
    texts.append(records.plan_text(material.unit))
    return [_collapsed(text) for text in texts if text is not None]


def _collapsed(text: str) -> str:
    return " ".join(text.split())


def _unquoted(record: Mapping[str, Any], texts: Sequence[str] | None) -> list[str]:
    """The ids of major or blocking findings whose `quote` stands in no file; none without `texts` (full mode)."""
    if texts is None:
        return []
    out = []
    for row in record.get("finding", []):
        quote = _collapsed(row.get("quote", ""))
        if (row["severity"] == "major" or row["blocking"]) and not (quote and any(quote in text for text in texts)):
            out.append(row["id"])
    return out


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


def _report(
    record: Mapping[str, Any],
    result: Mapping[str, Any],
    attempt: str,
    plan: chain.Start | None,
    unquoted: Sequence[str],
) -> str:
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
        *([_finding_line(row, unquoted) for row in result.get("finding", [])] or ["None."]),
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
    lines += [f"- earlier {row.id}: {_earlier_outcome(row, earlier.get(row.id))}" for row in plan.previous]
    return lines


def _earlier_outcome(row: records.PreviousRow, answer: Mapping[str, Any] | None) -> str:
    """The answer on an earlier finding; without one, a decision to reject or defer it holds."""
    decision = row.finding.decision if row.finding else ""
    if answer is None and decision in ("rejected", "deferred"):
        return f"no answer, the earlier decision stands: {decision}"
    return _outcome(answer)


def _outcome(row: Mapping[str, Any] | None) -> str:
    if row is None:
        return "no answer"
    return row["outcome"] + (f" ({row['finding']})" if row.get("finding") else "")


def _finding_line(row: Mapping[str, Any], unquoted: Sequence[str]) -> str:
    weight = f"{'blocking, ' if row['blocking'] else ''}{row['severity']}"
    line = f"- **{row['id']}** ({weight}), {row['place']}: {row['text']}"
    if row["id"] in unquoted:
        line += " (quotes nothing)"
    if row.get("rule"):
        line += f"\n  - rule: {row['rule']}"
    return line


def _tree(folder: Path) -> str:
    files = sorted(path for path in folder.rglob("*") if path.is_file())
    return "".join(f"{path.relative_to(folder)}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n" for path in files)


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
