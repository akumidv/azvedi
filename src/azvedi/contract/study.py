"""The contract, `study.toml`, as a typed value."""

from __future__ import annotations

import dataclasses
import tomllib
from collections.abc import Mapping, Sequence
from importlib import resources
from pathlib import Path

from azvedi.contract import schema

FILE_NAME = "study.toml"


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
    """The words an article writes for a source nobody read; empty: the project keeps no labels."""

    unverified: str = ""
    indirect: str = ""


@dataclasses.dataclass(frozen=True)
class Delegation:
    """The hook that holds the main session to its role; `mode` off when the table is absent."""

    mode: str
    worker: str = ""
    author: str = ""
    remind_kb: int = 60
    ask_kb: int = 160


@dataclasses.dataclass(frozen=True)
class Work:
    """Who runs each kind of work (ADR 0006 D06); the first step is the kind `review`.

    Entries are `engine[:model][@effort]`; `retry_minutes` is the memory's setting.
    """

    review: tuple[str, ...] = ()
    retry_minutes: int = 30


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
    catalogue = _catalogue(record["language"]["texts"])
    markers = {**catalogue.get("markers", {}), **record["markers"]}
    labels = Labels(**{**catalogue.get("labels", {}), **record.get("labels", {})})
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
        work=Work(review=tuple(record["work"]["review"]), retry_minutes=record["work"]["retry_minutes"]),
    )


def adapter_command(words: Sequence[str]) -> tuple[str, ...]:
    """Return a command with `{adapters}` resolved to the folder of the package's adapters."""
    adapters = str(resources.files("azvedi") / "templates" / "adapters")
    return tuple(word.replace("{adapters}", adapters) for word in words)


def _catalogue(language: str) -> dict[str, object]:
    """Return the record shipped for the language; empty when the package ships none for it."""
    path = resources.files("azvedi") / "i18n" / f"{language}.toml"
    if not path.is_file():
        return {}
    return tomllib.loads(path.read_text(encoding="utf-8"))
