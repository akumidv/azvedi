"""The Qwen Code adapter: the protocol of the Codex one, over `qwen -o json`."""

import json
import os
import subprocess
import sys
from importlib import resources

import pytest

ADAPTER = resources.files("azvedi") / "templates" / "adapters" / "qwen.py"
DONE = {
    "type": "result",
    "result": "the text",
    "is_error": False,
    "session_id": "q1",
    "usage": {"input_tokens": 10, "output_tokens": 2, "cache_read_input_tokens": 4},
}


def run_adapter(tmp_path, monkeypatch, stdout: str, *, stderr: str = "", status: int = 0, **request: str):
    """Run the adapter against a fake `qwen` on PATH that records its arguments and input."""
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir(exist_ok=True)
    qwen = bin_folder / "qwen"
    seen = tmp_path / "seen.json"
    qwen.write_text(
        f"#!{sys.executable}\nimport json, os, sys\n"
        "row = {'argv': sys.argv[1:], 'stdin': sys.stdin.read(), 'cwd': os.getcwd()}\n"
        f"json.dump(row, open({str(seen)!r}, 'w'))\n"
        f"sys.stdout.write({stdout!r})\nsys.stderr.write({stderr!r})\nsys.exit({status})\n",
        encoding="utf-8",
    )
    qwen.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_folder) + os.pathsep + os.environ["PATH"])
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    asked = {
        "prompt": "p",
        "copy": str(work),
        "answer": str(work / "a.md"),
        "log": str(work / "log"),
        "session": "",
        "model": "",
        "effort": "",
        **request,
    }
    done = subprocess.run(
        [sys.executable, str(ADAPTER)], input=json.dumps(asked), capture_output=True, text=True, check=False
    )
    return done, json.loads(seen.read_text(encoding="utf-8")) if seen.exists() else None


@pytest.mark.parametrize(
    "output",
    [json.dumps([{"type": "system"}, DONE]), json.dumps({"type": "system"}) + "\n" + json.dumps(DONE) + "\n"],
)
def test_the_answer_session_and_usage_come_from_the_last_result(tmp_path, monkeypatch, output):
    done, seen = run_adapter(tmp_path, monkeypatch, output)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"session": "q1", "usage": {"input": 10, "cached": 4, "output": 2}}
    assert (tmp_path / "work/a.md").read_text(encoding="utf-8") == "the text"
    assert (tmp_path / "work/log").read_text(encoding="utf-8") == output
    assert seen["argv"] == ["-o", "json", "--approval-mode", "default", "--safe-mode"]
    assert (seen["stdin"], seen["cwd"]) == ("p", str(tmp_path / "work"))


def test_model_and_session_reach_qwen_and_the_log_grows(tmp_path, monkeypatch):
    run_adapter(tmp_path, monkeypatch, json.dumps([DONE]))
    _, seen = run_adapter(tmp_path, monkeypatch, json.dumps([DONE]), model="q-model", session="q0")
    assert seen["argv"][-4:] == ["-m", "q-model", "-r", "q0"]
    assert (tmp_path / "work/log").read_text(encoding="utf-8").count("the text") == 2


def test_an_effort_is_refused_before_qwen_runs(tmp_path, monkeypatch):
    done, seen = run_adapter(tmp_path, monkeypatch, "", effort="high")
    assert done.returncode == 2 and "Qwen Code takes no effort" in done.stderr and seen is None


@pytest.mark.parametrize("reason", ["401 Unauthorized", "quota exceeded", "Connection refused", "please log in"])
def test_an_engine_it_cannot_reach_exits_75(tmp_path, monkeypatch, reason):
    result = {"type": "result", "is_error": True, "error": {"message": reason}}
    done, _ = run_adapter(tmp_path, monkeypatch, json.dumps([result]), status=1)
    assert done.returncode == 75 and reason in done.stderr
    done, _ = run_adapter(tmp_path, monkeypatch, "", stderr=reason, status=1)
    assert done.returncode == 75


def test_an_ordinary_failure_keeps_its_status_and_an_error_result_is_one(tmp_path, monkeypatch):
    done, _ = run_adapter(tmp_path, monkeypatch, "", stderr="the reason", status=3)
    assert done.returncode == 3 and "the reason" in done.stderr
    result = {"type": "result", "is_error": True, "result": "the model gave up"}
    done, _ = run_adapter(tmp_path, monkeypatch, json.dumps([result]))
    assert done.returncode == 1 and "the model gave up" in done.stderr
    done, _ = run_adapter(tmp_path, monkeypatch, "not an event")
    assert done.returncode == 1
    assert not (tmp_path / "work/a.md").exists()


def test_a_missing_program_exits_75(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    request = {"prompt": "p", "copy": str(tmp_path), "answer": str(tmp_path / "a"), "log": str(tmp_path / "l")}
    done = subprocess.run(
        [sys.executable, str(ADAPTER)],
        input=json.dumps({**request, "session": ""}),
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 75 and "No such file or directory" in done.stderr
