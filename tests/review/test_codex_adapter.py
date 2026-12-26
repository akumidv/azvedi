"""The Codex adapter says the engine's own reason first (spec R12.12)."""

import json
import os
import subprocess
import sys
from importlib import resources

import pytest

ADAPTER = resources.files("azvedi") / "templates" / "adapters" / "codex.py"


def run_adapter(tmp_path, monkeypatch, stdout: str, stderr: str):
    """Run the adapter against a fake `codex` on PATH that prints `stdout` and `stderr` and exits 3."""
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    codex = bin_folder / "codex"
    script = f"#!{sys.executable}\nimport sys\nprint({stdout!r})\nprint({stderr!r}, file=sys.stderr)\nsys.exit(3)\n"
    codex.write_text(script, encoding="utf-8")
    codex.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_folder) + os.pathsep + os.environ["PATH"])
    work = tmp_path / "work"
    work.mkdir()
    request = {"prompt": "p", "copy": str(work), "answer": str(work / "a.md"), "log": str(work / "log"), "session": ""}
    return subprocess.run(
        [sys.executable, str(ADAPTER)], input=json.dumps(request), capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    "event",
    [
        {"type": "turn.failed", "error": {"message": "the reason"}},
        {"type": "error", "error": "the reason"},
        {"type": "error", "message": "the reason"},  # the form Codex prints when the credits are spent
    ],
)
def test_error_event_comes_before_stderr(tmp_path, monkeypatch, event):
    event = json.dumps(event)
    done = run_adapter(tmp_path, monkeypatch, event, "an unrelated warning")
    assert done.returncode == 3
    assert "the reason" in done.stderr
    assert done.stderr.index("the reason") < done.stderr.index("an unrelated warning")


def test_a_spent_credit_says_the_unit_is_unchanged(tmp_path, monkeypatch):
    event = json.dumps({"type": "turn.failed", "error": {"message": "You've exceeded your credit limit"}})
    done = run_adapter(tmp_path, monkeypatch, event, "")
    assert "no report was written, the unit is unchanged, run the same command again later" in done.stderr


def test_the_event_message_is_not_cut(tmp_path, monkeypatch):
    long = "x" * 2000
    event = json.dumps({"type": "error", "error": long})
    done = run_adapter(tmp_path, monkeypatch, event, "w" * 3000)
    assert long in done.stderr  # the event's message stays whole
    tail = done.stderr.rstrip("\n").split("\n")[-1]  # the stderr tail is cut to the limit, whatever print adds
    assert 1400 <= len(tail) <= 1500 and tail.startswith("w")


def test_stderr_without_an_event_is_shown(tmp_path, monkeypatch):
    done = run_adapter(tmp_path, monkeypatch, "not an event", "the only reason")
    assert done.stderr.strip() == "the only reason"


def run_recording(tmp_path, monkeypatch, session: str, model: str = "gpt-x", effort: str = "medium") -> list[str]:
    """Run the adapter against a fake `codex` that records its arguments; return them."""
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    codex = bin_folder / "codex"
    argv = tmp_path / "argv.json"
    script = (
        f"#!{sys.executable}\nimport json, sys\n"
        f"json.dump(sys.argv[1:], open({str(argv)!r}, 'w'))\n"
        "print(json.dumps({'thread_id': 't1'}))\n"
    )
    codex.write_text(script, encoding="utf-8")
    codex.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_folder) + os.pathsep + os.environ["PATH"])
    work = tmp_path / "work"
    work.mkdir()
    request = {
        "prompt": "p",
        "copy": str(work),
        "answer": str(work / "a.md"),
        "log": str(work / "log"),
        "session": session,
        "model": model,
        "effort": effort,
    }
    done = subprocess.run(
        [sys.executable, str(ADAPTER)], input=json.dumps(request), capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    return json.loads(argv.read_text(encoding="utf-8"))


@pytest.mark.parametrize("session", ["", "old-session"])  # a new session and a resumed one
def test_model_and_effort_reach_codex(tmp_path, monkeypatch, session):
    """R12.17: the adapter passes model and effort as -m MODEL and --effort EFFORT."""
    argv = run_recording(tmp_path, monkeypatch, session)
    assert argv[argv.index("-m") + 1] == "gpt-x"
    assert argv[argv.index("--effort") + 1] == "medium"


def test_empty_model_and_effort_pass_nothing(tmp_path, monkeypatch):
    """An empty model or effort passes nothing to the command."""
    argv = run_recording(tmp_path, monkeypatch, "", model="", effort="")
    assert "-m" not in argv and "--effort" not in argv


def test_a_resumed_session_reports_its_own_step(tmp_path, monkeypatch):
    """Codex counts a resumed session from its start; the adapter reports what this step added."""
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    codex = bin_folder / "codex"
    script = (
        f"#!{sys.executable}\nimport json, sys\nmore = 90 if 'resume' in sys.argv else 0\n"
        "print(json.dumps({'thread_id': 't1'}))\n"
        "usage = {'input_tokens': 10 + more, 'cached_input_tokens': 4 + more, 'output_tokens': 2 + more}\n"
        "print(json.dumps({'type': 'turn.completed', 'usage': usage}))\n"
    )
    codex.write_text(script, encoding="utf-8")
    codex.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_folder) + os.pathsep + os.environ["PATH"])
    request = {"prompt": "p", "copy": str(tmp_path), "answer": str(tmp_path / "a.md"), "log": str(tmp_path / "log")}
    spent = []
    for session in ("", "t1"):
        text = json.dumps({**request, "session": session})
        done = subprocess.run([sys.executable, str(ADAPTER)], input=text, capture_output=True, text=True, check=True)
        spent.append(json.loads(done.stdout)["usage"])
    assert spent == [{"input": 10, "cached": 4, "output": 2}, {"input": 90, "cached": 90, "output": 90}]
