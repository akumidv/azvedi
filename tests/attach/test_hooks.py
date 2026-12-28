"""The harness settings and the session counters, driven through `azvedi sync` and the hook command."""

import json
import os
import stat
import tempfile
import time
from pathlib import Path

import pytest

from azvedi import cli
from azvedi.attach import agents, delegation, hooks
from azvedi.contract import study

ENFORCE = """schema = 1
goal = { kind = "learn" }
language = { texts = "en" }

[attach]
providers = ["claude"]

[delegation]
mode = "enforce"
"""

OFF = ENFORCE.replace('mode = "enforce"', 'mode = "off"')


def sync(root, capsys, *options):
    code = cli.main(["sync", "--root", str(root), *options])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


@pytest.fixture
def tempdir(tmp_path, monkeypatch):
    folder = tmp_path / "tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(folder))


def test_settings_round_trip(tmp_path, capsys):
    (tmp_path / "study.toml").write_text(ENFORCE, encoding="utf-8")
    block = agents.render(study.load(tmp_path / "study.toml"))
    (tmp_path / "AGENTS.md").write_text(f"{block}\n", encoding="utf-8")  # as an earlier `init` left it
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    ours = {"type": "command", "command": '"$CLAUDE_PROJECT_DIR/.venv/bin/azvedi" hook delegation'}
    settings.write_text(
        json.dumps(
            {
                "theme": "dark",
                "hooks": {
                    "PostToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "notify"}]}],
                    "PreToolUse": [
                        {"matcher": "Edit", "hooks": [{"type": "command", "command": "mine"}, ours]},
                        {"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]},
                    ],
                },
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    code, printed = sync(tmp_path, capsys)
    assert code == 0, printed
    assert "written .claude/settings.json" in printed
    document = json.loads(settings.read_text(encoding="utf-8"))
    assert document["theme"] == "dark"
    assert document["hooks"]["PostToolUse"] == [
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "notify"}]}
    ]
    pre = document["hooks"]["PreToolUse"]
    assert {"matcher": "Edit", "hooks": [{"type": "command", "command": "mine"}]} in pre  # only our command removed
    assert {"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]} in pre
    assert any(entry.get("matcher") == hooks.MATCHER for entry in pre)
    assert any(one["hooks"][0]["command"].endswith(hooks.SUFFIX) for one in document["hooks"]["SessionStart"])

    first = settings.read_bytes()
    code, printed = sync(tmp_path, capsys)  # again: nothing changes
    assert code == 0 and "written .claude/settings.json" not in printed
    assert settings.read_bytes() == first
    assert sync(tmp_path, capsys, "--check")[0] == 0

    (tmp_path / "study.toml").write_text(OFF, encoding="utf-8")
    code, printed = sync(tmp_path, capsys, "--check")
    assert code == 1 and "changed .claude/settings.json" in printed
    code, printed = sync(tmp_path, capsys)
    assert code == 0 and "written .claude/settings.json" in printed
    document = json.loads(settings.read_text(encoding="utf-8"))
    assert document["hooks"]["PreToolUse"] == [
        {"matcher": "Edit", "hooks": [{"type": "command", "command": "mine"}]},
        {"matcher": "Bash", "hooks": [{"type": "command", "command": "other"}]},
    ]
    assert "SessionStart" not in document["hooks"]
    assert document["theme"] == "dark"
    assert sync(tmp_path, capsys, "--check")[0] == 0


def test_settings_not_an_object_is_refused(tmp_path, capsys):
    (tmp_path / "study.toml").write_text(ENFORCE, encoding="utf-8")
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_text("[1, 2]\n", encoding="utf-8")
    code, printed = sync(tmp_path, capsys)
    assert code == 2 and "not a JSON object" in printed
    assert settings.read_text(encoding="utf-8") == "[1, 2]\n"  # refused and kept
    assert not (tmp_path / ".claude/skills").exists()


def test_settings_symlink_refused(tmp_path, capsys):
    (tmp_path / "study.toml").write_text(ENFORCE, encoding="utf-8")
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.symlink_to(outside)
    code, printed = sync(tmp_path, capsys)
    assert code == 2 and "symlink" in printed
    assert outside.read_text(encoding="utf-8") == "{}"


def test_settings_missing_reported(tmp_path, capsys):
    (tmp_path / "study.toml").write_text(ENFORCE, encoding="utf-8")
    code, printed = sync(tmp_path, capsys, "--check")
    assert code == 1 and "missing .claude/settings.json" in printed


def test_off_without_file_touches_nothing(tmp_path, capsys):
    (tmp_path / "study.toml").write_text(OFF, encoding="utf-8")
    code, printed = sync(tmp_path, capsys)
    assert code == 0 and "written .claude/settings.json" not in printed
    assert not (tmp_path / ".claude/settings.json").exists()


def test_hook_not_in_help():
    assert "hook" not in cli._parser().format_help()


def test_counters_round_trip(tempdir):
    counters = delegation.Counters(lines=3, read_kb=40, reminded=True, asked_kb=120)
    hooks._save("s1", counters)
    assert hooks._load("s1") == counters
    folder = hooks._counter_folder()
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    assert stat.S_IMODE(folder.parent.stat().st_mode) == 0o700


def test_counters_bad_id(tempdir):
    hooks._save("bad id!", delegation.Counters(lines=1))
    hooks._save("x" * 65, delegation.Counters(lines=1))
    assert hooks._load("bad id!") == delegation.Counters()
    assert hooks._load("x" * 65) == delegation.Counters()
    assert not hooks._counter_folder().exists()  # nothing written at all


def test_counters_wrong_mode_is_fixed(tempdir):
    folder = hooks._counter_folder()
    folder.mkdir(parents=True)
    folder.chmod(0o755)
    folder.parent.chmod(0o755)
    hooks._save("s2", delegation.Counters(lines=2))
    assert hooks._load("s2") == delegation.Counters(lines=2)  # the umask no longer hides the state
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700


def test_counters_symlink_unusable(tempdir, tmp_path):
    folder = hooks._counter_folder()
    folder.parent.mkdir(parents=True)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    folder.symlink_to(elsewhere)
    hooks._save("s2", delegation.Counters(lines=2))
    assert list(elsewhere.iterdir()) == []  # nothing written through the symlink
    assert hooks._load("s2") == delegation.Counters()


def test_counters_parent_symlink_unusable(tempdir, tmp_path):
    base = Path(tempfile.gettempdir())
    real = tmp_path / "real"
    real.mkdir()
    (base / f"azvedi-{os.getuid()}").symlink_to(real)
    hooks._save("s2", delegation.Counters(lines=2))
    assert list(real.iterdir()) == []
    assert hooks._load("s2") == delegation.Counters()


def test_counters_sweep(tempdir):
    folder = hooks._counter_folder()
    folder.mkdir(parents=True)
    old, fresh, foreign = folder / "old-session.json", folder / "fresh-session.json", folder / "bad name.json"
    for path in (old, fresh, foreign):
        path.write_text("{}", encoding="utf-8")
    stamp = time.time() - 15 * 86400
    os.utime(old, (stamp, stamp))
    hooks._sweep()
    assert not old.exists()
    assert fresh.is_file() and foreign.is_file()  # only this name form, only past the days
