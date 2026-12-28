"""R16.3 and the readiness rules of R17: reading the state file and what counts as demonstrated."""

import datetime
import json
from pathlib import Path

import pytest

from azvedi.contract import schema
from azvedi.plan import learner

LADDER = (3, 7, 14, 30, 60, 120)
AT = "2030-04-01T10:00:00Z"
NOW, BEFORE = "a" * 64, "b" * 64  # the digest of the unit now and an earlier one


def entry(*attempts: learner.Attempt) -> learner.Entry:
    return learner.Entry("ready", 1, AT, None, attempts)


def completed(digest: str = "", task: str = "self-check") -> learner.Attempt:
    return learner.Attempt(task, "completed", AT, digest)


def write(folder: Path, document: object) -> Path:
    path = folder / "state.json"
    path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
    return path


def test_reference_state_v2_read(tmp_path: Path) -> None:
    units = {
        "units/a": {"status": "ready", "box": 2, "at": AT, "due": "2030-04-08"},
        "units/b": {"status": "review", "box": 0, "at": AT, "due": "2030-04-01"},
        "units/c": {"status": "ready", "box": 0, "at": AT, "due": None, "extra": 1},
    }
    read = learner.load(write(tmp_path, {"version": 2, "units": units, "other": {}}), LADDER)
    assert read == {
        "units/a": learner.Entry("ready", 2, AT, datetime.date(2030, 4, 8)),
        "units/b": learner.Entry("review", 0, AT, datetime.date(2030, 4, 1)),
        "units/c": learner.Entry("ready", 0, AT, None),
    }


GOOD = {"status": "ready", "box": 1, "at": AT, "due": None}
ATTEMPT = {"task": "practice/one", "result": "completed", "at": AT}


@pytest.mark.parametrize(
    ("changed", "value"),
    [
        ({"status": "done"}, "done"),
        ({"box": 7}, "7"),
        ({"box": True}, "True"),
        ({"at": "soon"}, "soon"),
        ({"due": "tomorrow"}, "tomorrow"),
        ({"attempts": {}}, "{}"),
        ({"attempts": [{**ATTEMPT, "task": "quiz"}]}, "quiz"),
        ({"attempts": [{**ATTEMPT, "result": "passed"}]}, "passed"),
        ({"attempts": [{**ATTEMPT, "digest": 5}]}, "5"),
    ],
)
def test_malformed_entry_is_named(tmp_path: Path, changed: dict[str, object], value: str) -> None:
    path = write(tmp_path, {"version": 2, "units": {"units/a": {**GOOD, **changed}}})
    with pytest.raises(schema.RecordError) as raised:
        learner.load(path, LADDER)
    message = str(raised.value)
    assert str(path) in message and "units/a" in message and value in message


@pytest.mark.parametrize(
    "document", ["{", {"version": 1, "units": {}}, {"version": 2}, [], {"version": 2, "units": {"units/a": 1}}]
)
def test_unreadable_file_is_never_empty(tmp_path: Path, document: object) -> None:
    with pytest.raises(schema.RecordError, match=r"state\.json"):
        learner.load(write(tmp_path, document), LADDER)
    with pytest.raises(schema.RecordError, match=r"missing\.json"):
        learner.load(tmp_path / "missing.json", LADDER)


def test_demonstrated_after_current_digest() -> None:
    assert not learner.demonstrated(entry(completed(BEFORE)), NOW)
    assert learner.demonstrated(entry(completed(NOW)), NOW)
    failed = learner.Attempt("self-check", "needs-repeat", AT, NOW)
    assert not learner.demonstrated(entry(failed), NOW)


def test_demonstrated_through_editorial_restamps() -> None:
    assert learner.demonstrated(entry(completed(BEFORE)), NOW, {BEFORE})


def test_attempt_without_digest_not_counted(tmp_path: Path) -> None:
    listed = {"version": 2, "units": {"units/a": {**GOOD, "attempts": [ATTEMPT]}}}
    read = learner.load(write(tmp_path, listed), LADDER)["units/a"]
    assert read.attempts == (learner.Attempt("practice/one", "completed", AT),)
    assert not learner.demonstrated(read, NOW)


def test_practice_attempt_demonstrates() -> None:
    for task in ("practice", "practice/one"):
        assert learner.demonstrated(entry(completed(NOW, task)), NOW)
