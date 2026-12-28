"""The contract, `study.toml`, as a typed value."""

from __future__ import annotations

import dataclasses
import itertools
import math
import tomllib
from collections.abc import Mapping, Sequence
from importlib import resources
from pathlib import Path, PurePosixPath

from azvedi.contract import schema

FILE_NAME = "study.toml"
BLOCK_MARKS = ("<!-- azvedi:begin -->", "<!-- azvedi:end -->")  # the managed block of AGENTS.md
_BREAKING = ("\n", "\r", "|", "`", *BLOCK_MARKS)  # what would break the block's table or its marks


@dataclasses.dataclass(frozen=True)
class UnitGroup:
    """Where units of one kind live."""

    kind: str
    articles: tuple[str, ...]
    skip: tuple[str, ...]
    digest_exclude: tuple[str, ...]
    answers: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class Sources:
    """Where local copies of sources are listed, how a PDF is turned into text, and the learner's browser window."""

    manifest: str
    pdf_text: tuple[str, ...]
    browser: str = ""


@dataclasses.dataclass(frozen=True)
class Labels:
    """The words an article writes for a source nobody read and for "needs nothing"; empty: the word is not kept."""

    unverified: str = ""
    indirect: str = ""
    none: str = ""


@dataclasses.dataclass(frozen=True)
class Track:
    """What a plan is computed for; `targets` and `route` hold unit ids or folders, `id` is empty for an ad-hoc one."""

    id: str
    goal: str
    role: str = ""
    branch: str = ""
    targets: tuple[str, ...] = ()
    route: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Effort:
    """The default minutes of `[plan.effort]`; None: not declared, so unknown."""

    study: int | None = None
    revision: int | None = None


@dataclasses.dataclass(frozen=True)
class Delegation:
    """The hook that holds the main session to its role; `mode` off when the table is absent."""

    mode: str
    worker: str = ""
    author: str = ""
    remind_kb: int = 60
    ask_kb: int = 160


@dataclasses.dataclass(frozen=True)
class AttachRules:
    """The project's files each row of the block of `AGENTS.md` names, by path from the project root."""

    every: tuple[str, ...] = ()
    author: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    session: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class Levels:
    """The agent or model of one harness for each level of work; empty: none is registered."""

    strong: str = ""
    author: str = ""
    worker: str = ""


@dataclasses.dataclass(frozen=True)
class Work:
    """Who runs each kind of work (ADR 0006 D06).

    Entries of `review` and of `routes` are `engine[:model][@effort]`, in `routes` also `own`. `routes` holds the
    other kinds, `external` those whose material may go to an engine, `never` the project paths that never do,
    `own` the agents by harness; `retry_minutes` is the memory's setting.
    """

    review: tuple[str, ...] = ()
    retry_minutes: int = 30
    routes: Mapping[str, tuple[str, ...]] = dataclasses.field(default_factory=dict)
    external: tuple[str, ...] = ()
    never: tuple[str, ...] = ()
    own: Mapping[str, Levels] = dataclasses.field(default_factory=dict)


@dataclasses.dataclass(frozen=True)
class Engine:
    """A reviewing engine and the adapter command that runs it; `level`, `model` and `effort` are empty when absent."""

    name: str
    family: str
    command: tuple[str, ...]
    level: str = ""
    model: str = ""
    effort: str = ""
    effort_by_mode: Mapping[str, str] = dataclasses.field(default_factory=dict)

    def for_mode(self, mode: str) -> Engine:
        """The engine with the effort of this kind of review."""
        return dataclasses.replace(self, effort=self.effort_by_mode.get(mode, self.effort))


@dataclasses.dataclass(frozen=True)
class Contract:
    """The parsed contract; `markers` maps a marker id to its aliases."""

    goal: str
    language: str
    units: tuple[UnitGroup, ...]
    aliases: Mapping[str, str]
    markers: Mapping[str, tuple[str, ...]]
    status_words: Mapping[str, str]
    rubric_for_all: bool
    legacy_units: str
    runs: str
    max_rounds: int
    rules: tuple[str, ...]
    providers: tuple[str, ...]
    attach_command: str
    delegation: Delegation
    sources: Sources
    engines: tuple[Engine, ...]
    labels: Labels = Labels()
    work: Work = Work()
    max_words: int | None = None
    attach_run: str = "azvedi"
    attach_rules: AttachRules = AttachRules()
    default_track: str = ""
    tracks: Mapping[str, Track] = dataclasses.field(default_factory=dict)
    learner_state: str = ""
    ladder: tuple[int, ...] = ()
    hours_per_week: float | None = None
    effort: Effort = Effort()

    def digest_exclude(self, kind: str) -> tuple[str, ...]:
        """Return the patterns that every group of this kind leaves out of a digest."""
        return tuple(dict.fromkeys(p for group in self.units if group.kind == kind for p in group.digest_exclude))

    def answers(self, kind: str) -> tuple[str, ...]:
        """Return the patterns of answer files for units of this kind."""
        return tuple(dict.fromkeys(p for group in self.units if group.kind == kind for p in group.answers))


def load(path: Path) -> Contract:
    """Read and validate the contract file."""
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise schema.RecordError(f"no contract at {path}; run azvedi in the project root or pass --root") from error
    except tomllib.TOMLDecodeError as error:
        raise schema.RecordError(f"{path} is not valid TOML: {error}") from error
    return parse(raw, str(path))


def parse(raw: Mapping[str, object], source: str = FILE_NAME) -> Contract:
    """Validate a contract record and fill in the package defaults."""
    record = schema.validated(raw, "study", source)
    shipped = catalogue(record["language"]["texts"])
    markers = {**shipped.get("markers", {}), **record["markers"]}
    labels = Labels(**{**shipped.get("labels", {}), **record.get("labels", {})})
    delegation = Delegation(
        mode=record["delegation"]["mode"],
        worker=record["delegation"].get("worker", ""),
        author=record["delegation"].get("author", ""),
        remind_kb=record["delegation"]["remind_kb"],
        ask_kb=record["delegation"]["ask_kb"],
    )
    if delegation.ask_kb <= delegation.remind_kb:
        raise schema.RecordError(f"{source}: delegation.ask_kb must be larger than delegation.remind_kb")
    return Contract(
        goal=record["goal"]["kind"],
        language=record["language"]["texts"],
        units=tuple(
            UnitGroup(
                kind=group["kind"],
                articles=tuple(group["articles"]),
                skip=tuple(group["skip"]),
                digest_exclude=tuple(group["digest_exclude"]),
                answers=tuple(group["answers"]),
            )
            for group in record["units"]
        ),
        aliases=record["aliases"],
        markers={name: tuple(aliases) for name, aliases in markers.items()},
        status_words=record["status"],
        rubric_for_all=record["check"]["rubric"] == "all",
        legacy_units=record["check"].get("legacy_units", ""),
        runs=record["review"]["runs"],
        max_rounds=record["review"]["max_rounds"],
        rules=tuple(record["review"]["rules"]),
        providers=tuple(record["attach"]["providers"]),
        attach_command=record["attach"].get("command", '"$CLAUDE_PROJECT_DIR/.venv/bin/azvedi"'),
        delegation=delegation,
        sources=Sources(
            record["sources"]["manifest"], adapter_command(record["sources"]["pdf_text"]), record["sources"]["browser"]
        ),
        labels=labels,
        engines=tuple(
            Engine(
                name,
                engine["family"],
                adapter_command(engine["command"]),
                engine.get("level", ""),
                engine.get("model", ""),
                engine.get("effort", ""),
                engine.get("effort_by_mode", {}),
            )
            for name, engine in record["engines"].items()
        ),
        work=_work(record["work"], record["own"]),
        max_words=record["check"].get("max_words"),
        attach_run=_attach_run(record["attach"]["run"], source),
        attach_rules=_attach_rules(record["attach"]["rules"], source),
        default_track=record["plan"].get("default_track", ""),
        tracks=_tracks(record["plan"], record["goal"]["kind"], source),
        learner_state=_learner_state(record["plan"].get("learner_state", ""), source),
        ladder=_ladder(record["plan"]["ladder"], source),
        hours_per_week=_hours(record["plan"].get("hours_per_week"), source),
        effort=Effort(**record["plan"]["effort"]),
    )


def _learner_state(path: str, source: str) -> str:
    if PurePosixPath(path).is_absolute():
        raise schema.RecordError(f"{source}: plan.learner_state = {path!r} must be a path from the project root")
    return path


def _ladder(days: Sequence[int], source: str) -> tuple[int, ...]:
    if any(later <= earlier for earlier, later in itertools.pairwise(days)):
        raise schema.RecordError(f"{source}: plan.ladder = {list(days)} must be strictly increasing")
    return tuple(days)


def _hours(hours: float | None, source: str) -> float | None:
    if hours is not None and not (hours > 0 and math.isfinite(hours)):
        raise schema.RecordError(f"{source}: plan.hours_per_week = {hours} must be a number larger than 0")
    return hours


def _tracks(plan: Mapping[str, object], goal: str, source: str) -> dict[str, Track]:
    tracks = {
        name: Track(
            name,
            table.get("goal", goal),
            table.get("role", ""),
            table.get("branch", ""),
            tuple(table["targets"]),
            tuple(table["route"]),
        )
        for name, table in plan["tracks"].items()
    }
    default = plan.get("default_track", "")
    if default and default not in tracks:
        raise schema.RecordError(f"{source}: plan.default_track = {default!r} names no track of [plan.tracks]")
    return tracks


def _attach_run(run: str, source: str) -> str:
    if any(breaking in run for breaking in _BREAKING):
        raise schema.RecordError(f"{source}: attach.run = {run!r} holds a newline, `|`, a backtick or a block mark")
    return run


def _attach_rules(record: Mapping[str, Sequence[str]], source: str) -> AttachRules:
    for row, listed in record.items():
        for name in listed:
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or any(breaking in name for breaking in _BREAKING):
                raise schema.RecordError(
                    f"{source}: attach.rules.{row} = {name!r} must be a path inside the project, "
                    "without a newline, `|`, a backtick or a block mark"
                )
    return AttachRules(**{row: tuple(listed) for row, listed in record.items()})


def levels_by_harness(own: Mapping[str, Mapping[str, str]]) -> dict[str, Levels]:
    """The `[own.<harness>]` tables as typed values."""
    return {harness: Levels(**names) for harness, names in own.items()}


def _work(record: Mapping[str, object], own: Mapping[str, Mapping[str, str]]) -> Work:
    other = ("review", "retry_minutes", "external", "never")
    return Work(
        review=tuple(record["review"]),
        retry_minutes=record["retry_minutes"],
        routes={kind: tuple(entries) for kind, entries in record.items() if kind not in other},
        external=tuple(record["external"]),
        never=tuple(record["never"]),
        own=levels_by_harness(own),
    )


def adapter_command(words: Sequence[str]) -> tuple[str, ...]:
    """Return a command with `{adapters}` resolved to the folder of the package's adapters."""
    adapters = str(resources.files("azvedi") / "templates" / "adapters")
    return tuple(word.replace("{adapters}", adapters) for word in words)


def catalogue(language: str) -> dict[str, object]:
    """Return the record shipped for the language; empty when the package ships none for it."""
    path = resources.files("azvedi") / "i18n" / f"{language}.toml"
    if not path.is_file():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))
