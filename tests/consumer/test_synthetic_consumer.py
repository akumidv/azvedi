"""A consuming project end to end: a clean install, a clean checkout, and what each verb may write."""

import os
import shutil
import subprocess
import tomllib
import venv
from pathlib import Path

import pytest

from azvedi import cli

REPO = Path(__file__).parents[2]
WRAPPERS = (".claude/skills/", ".agents/skills/", ".qwen/skills/", ".claude/settings.json")


def run(root, capsys, *words):
    code = cli.main([*words, "--root", str(root)])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def tree(root):
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def changed(before, after):
    return {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}


def outside_wrappers(names):
    return {name for name in names if not name.startswith(WRAPPERS)}


def test_clean_install(tmp_path):
    uv = shutil.which("uv")
    if not uv:
        pytest.skip("no `uv` to build the wheel")
    build = [uv, "build", "--offline", "--wheel", "--out-dir", str(tmp_path / "dist"), str(REPO)]
    built = subprocess.run(build, capture_output=True, text=True, check=False)
    if built.returncode:
        pytest.skip(f"the wheel cannot be built offline: {built.stderr.strip()[-300:]}")
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    venv.create(tmp_path / "venv", with_pip=True)
    environ = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    scripts = tmp_path / "venv" / "bin"
    install = [scripts / "python", "-m", "pip", "install", "--no-index", "--no-deps", wheel]
    subprocess.run(install, check=True, capture_output=True, env=environ, cwd=tmp_path)

    consumer = tmp_path / "consumer"
    consumer.mkdir()
    for verb in ("init", "verify"):
        done = subprocess.run(
            [scripts / "azvedi", verb], capture_output=True, text=True, check=False, env=environ, cwd=consumer
        )
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
    assert done.stdout == "summary: attached, no problems\n"
    assert tomllib.loads((consumer / ".azvedi.toml").read_text(encoding="utf-8"))["mount"] == "package"


def test_clean_checkout_sync_sequence(consumer, tmp_path, capsys):
    assert run(consumer, capsys, "init")[0] == 0
    checkout = shutil.copytree(consumer, tmp_path / "checkout")
    before = tree(checkout)
    for words in (("sync",), ("sync", "--check")):
        code, printed = run(checkout, capsys, *words)
        assert code == 0, printed
    assert tree(checkout) == before


def test_no_tracked_writes(consumer, capsys):
    git = shutil.which("git")
    if not git:
        pytest.skip("no `git`")

    def git_status():
        command = [git, "-C", str(consumer), "status", "--porcelain", "--untracked-files=all"]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout

    subprocess.run([git, "init", "--quiet", str(consumer)], check=True, capture_output=True)
    before = (git_status(), tree(consumer))
    for words, code in (
        (("check",), 1),
        (("graph",), 0),
        (("plan", "study"), 0),
        (("plan", "study", "--verified-only", "--json"), 0),
        (("plan", "author"), 0),
    ):
        assert run(consumer, capsys, *words)[0] == code, words
    assert (git_status(), tree(consumer)) == before


def test_verb_writes_declared_only(consumer, tmp_path, capsys):
    new = tmp_path / "new"
    new.mkdir()
    for root, declared in (
        (new, {"study.toml", "AGENTS.md", "CLAUDE.md", ".azvedi.toml"}),
        (consumer, {"AGENTS.md", ".azvedi.toml"}),  # it has its study.toml and CLAUDE.md already
    ):
        before = tree(root)
        assert run(root, capsys, "init")[0] == 0
        assert outside_wrappers(changed(before, tree(root))) == declared

    agents = consumer / "AGENTS.md"
    agents.write_text(agents.read_text(encoding="utf-8").replace("| Work |", "| Task |"), encoding="utf-8")
    (consumer / ".claude/skills/azvedi-review/SKILL.md").unlink()
    (consumer / "CLAUDE.md").unlink()
    (consumer / ".azvedi.toml").unlink()
    before = tree(consumer)
    for words, code in ((("verify",), 1), (("sync", "--check"), 1), (("check",), 1)):
        assert run(consumer, capsys, *words)[0] == code
        assert tree(consumer) == before, words
    assert run(consumer, capsys, "sync")[0] == 0
    assert outside_wrappers(changed(before, tree(consumer))) == {"AGENTS.md", ".azvedi.toml"}

    # `update` writes what `init` writes; a folder pin needs no release to realign to.
    pyproject = '[dependency-groups]\ndev = ["azvedi"]\n[tool.uv.sources]\nazvedi = { path = "../azvedi" }\n'
    (consumer / "pyproject.toml").write_text(pyproject, encoding="utf-8")
    (consumer / ".azvedi.toml").unlink()
    before = tree(consumer)
    assert run(consumer, capsys, "update")[0] == 0
    assert outside_wrappers(changed(before, tree(consumer))) <= {"AGENTS.md", "CLAUDE.md", ".azvedi.toml"}
