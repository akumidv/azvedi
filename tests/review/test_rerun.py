"""R47.2, R47.4: what the rerun passes to the code, and how often it starts a command."""

import subprocess
import sys

import pytest

from azvedi.contract import skeleton
from azvedi.review import rerun


def test_only_named_variables_reach_the_code(tmp_path, monkeypatch):
    """UV_PROJECT_ENVIRONMENT and UV_NO_SYNC reach the code by exact name; the others stay out."""
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", "/venv")
    monkeypatch.setenv("UV_NO_SYNC", "1")
    monkeypatch.setenv("UV_PUBLISH_TOKEN", "token")
    monkeypatch.setenv("UV_INDEX_EXAMPLE_PASSWORD", "pw")
    monkeypatch.setenv("SECRET", "secret")
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import os\n"
        "for name in ('UV_PROJECT_ENVIRONMENT', 'UV_NO_SYNC', 'UV_PUBLISH_TOKEN', 'SECRET'):\n"
        "    print(name, os.environ.get(name, 'absent'))\n",
        encoding="utf-8",
    )
    plan = skeleton.Skeleton(
        author_family="",
        prerequisites=(),
        claims=(),
        executions=("probe",),
        expected={"probe": ()},
        commands={"probe": f"{sys.executable} {probe}"},
    )
    (output,) = rerun.run(["probe"], plan, tmp_path)
    assert output.exit_status == 0, output.text
    assert "UV_PROJECT_ENVIRONMENT /venv" in output.text
    assert "UV_NO_SYNC 1" in output.text
    assert "UV_PUBLISH_TOKEN absent" in output.text
    assert "SECRET absent" in output.text


COUNTER = """import sys
open('starts.txt', 'a').write(sys.argv[1] + ' ')
print('total = 1')
sys.exit(int(sys.argv[2]))
"""


def _plan(commands):
    return skeleton.Skeleton(
        author_family="",
        prerequisites=(),
        claims=(),
        executions=tuple(commands),
        expected={name: (skeleton.Expectation(f"{name} =", 1.0, 0.0),) for name in commands},
        commands=commands,
    )


@pytest.mark.parametrize("status", [0, 3])
def test_equal_commands_start_once(tmp_path, status):
    """Commands equal after shlex.split share one start, a failed one too; a different command has its own."""
    (tmp_path / "count.py").write_text(COUNTER, encoding="utf-8")
    command = f"{sys.executable} count.py"
    plan = _plan({"a": f"{command} one {status}", "b": f"{command}   'one' {status}", "c": f"{command} two 0"})
    outputs = rerun.run(["a", "b", "c"], plan, tmp_path)
    assert (tmp_path / "starts.txt").read_text(encoding="utf-8").split() == ["one", "two"]
    assert [output.execution for output in outputs] == ["a", "b", "c"]
    assert [output.exit_status for output in outputs] == [status, status, 0]
    assert outputs[0].text == outputs[1].text
    assert [output.expected for output in outputs] == [plan.expected[name] for name in "abc"]
    rerun.run(["a"], plan, tmp_path)  # nothing is kept for a later call
    assert (tmp_path / "starts.txt").read_text(encoding="utf-8").split() == ["one", "two", "one"]


def test_a_timed_out_command_is_not_started_again(tmp_path, monkeypatch):
    starts = []

    def stop(command, **_):
        starts.append(command)
        raise subprocess.TimeoutExpired(command, rerun.TIMEOUT)

    monkeypatch.setattr(subprocess, "run", stop)
    outputs = rerun.run(["a", "b"], _plan({"a": "slow", "b": "slow"}), tmp_path)
    assert len(starts) == 1
    assert [(output.execution, output.exit_status) for output in outputs] == [("a", 124), ("b", 124)]
