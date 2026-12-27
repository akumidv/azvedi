"""R47.2: the rerun keeps only the named environment variables; one that may hold credentials does not pass."""

import sys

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
