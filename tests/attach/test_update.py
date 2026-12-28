"""`azvedi update`: the release it picks, the pin it moves, and the realign after it, with a fake `uv` and `git`."""

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import azvedi
from azvedi import cli

REPO = Path(__file__).parents[2]
CONTRACT = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
TAGS = ("v0.9.0", "v0.10.0", "v1.0.0rc1", "nightly")
PATH_PIN = '[dependency-groups]\ndev = ["azvedi"]\n\n[tool.uv.sources]\nazvedi = { path = "../azvedi" }\n'
PIN = '[dependency-groups]\ndev = ["azvedi @ git+https://example.invalid/azvedi@v0.9.0"]\n\n[tool.uv]\n'

FAKE_GIT = """
import os, sys
for tag in os.environ["FAKE_TAGS"].split():
    print("0" * 40 + "\\trefs/tags/" + tag)
sys.exit(int(os.environ.get("FAKE_GIT_EXIT", "0")))
"""
FAKE_UV = """
import os, sys
from pathlib import Path
with open(os.environ["FAKE_LOG"], "a") as log:
    print("uv", *sys.argv[1:], file=log)
Path("pyproject.toml").write_bytes(b"spoiled")
Path("uv.lock").write_bytes(b"spoiled")
print("resolution failed", file=sys.stderr)
sys.exit(int(os.environ.get("FAKE_UV_EXIT", "0")))
"""
FAKE_AZVEDI = """
import os, sys
if sys.argv[1] == "--version":
    print("azvedi", os.environ["FAKE_VERSION"])
    sys.exit(0)
words = " ".join(sys.argv[1 : sys.argv.index("--root")])
with open(os.environ["FAKE_LOG"], "a") as log:
    print("azvedi", words, file=log)
sys.exit(3 if words == os.environ.get("FAKE_FAIL") else 0)
"""


def program(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    path.chmod(0o755)


class Machine:
    """A consumer with its own fake azvedi, and a PATH that holds only a fake `git` and `uv`."""

    def __init__(self, project, folder, monkeypatch):
        self.root = project.root
        self.project = project
        self.tools = folder / "tools"
        self.log = folder / "calls"
        self.log.write_text("", encoding="utf-8")
        program(self.tools / "git", FAKE_GIT)
        program(self.tools / "uv", FAKE_UV)
        program(self.root / ".venv" / "bin" / "azvedi", FAKE_AZVEDI)
        monkeypatch.setenv("PATH", str(self.tools))
        monkeypatch.setenv("FAKE_LOG", str(self.log))
        monkeypatch.setenv("FAKE_TAGS", " ".join(TAGS))
        monkeypatch.setenv("FAKE_VERSION", "0.9.0")

    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines()

    def moves(self):
        return [line for line in self.calls() if line.startswith("uv ")]

    def pin(self, text, lock="lock\n"):
        self.project.write("pyproject.toml", text)
        if lock is not None:
            self.project.write("uv.lock", lock)

    def files(self):
        return {
            path.relative_to(self.root).as_posix(): path.read_bytes()
            for path in sorted(self.root.rglob("*"))
            if path.is_file()
        }

    def update(self, capfd, *words):
        code = cli.main(["update", *words, "--root", str(self.root)])
        printed = capfd.readouterr()
        return code, printed.out + printed.err


@pytest.fixture
def machine(project, tmp_path_factory, monkeypatch):
    return Machine(project, tmp_path_factory.mktemp("machine"), monkeypatch)


def test_newest_final_tag_by_number(machine, capfd):
    machine.pin(PIN)
    code, printed = machine.update(capfd)
    assert code == 0, printed
    assert machine.moves() == ["uv add --group dev azvedi @ git+https://github.com/akumidv/azvedi@v0.10.0"]
    assert "moved 0.9.0 -> v0.10.0" in printed and "nothing was committed" in printed


@pytest.mark.parametrize("current", ["0.10.0", "0.11.0"])
def test_never_back_without_ref(machine, capfd, monkeypatch, current):
    monkeypatch.setenv("FAKE_VERSION", current)
    machine.pin(PIN)
    code, printed = machine.update(capfd)
    assert code == 0, printed
    assert machine.calls() == ["azvedi init", "azvedi sync --check", "azvedi verify"]
    assert "the pin is not moved" in printed


def test_rollback_with_ref(machine, capfd):
    machine.pin(PIN)
    code, printed = machine.update(capfd, "--ref", "v0.8.0", "--repo", "file:///r")
    assert code == 0, printed
    assert machine.moves() == ["uv add --group dev azvedi @ git+file:///r@v0.8.0"]
    assert "rollback: 0.9.0 -> v0.8.0" in printed


def test_folder_is_left_without_ref(machine, capfd):
    machine.pin(PATH_PIN)
    before = machine.files()
    code, printed = machine.update(capfd)
    assert code == 0, printed
    assert machine.calls() == ["azvedi init", "azvedi sync --check", "azvedi verify"]
    assert "local folder" in printed and "azvedi update --ref vX.Y.Z" in printed
    assert machine.files() == before


@pytest.mark.parametrize(
    ("declared", "options"),
    [
        ('[project]\ndependencies = ["azvedi"]\n', ""),
        ('[project.optional-dependencies]\nstudy = ["azvedi"]\n', " --optional study"),
        ("[dependency-groups]\ntools = [\"AzVeDi[charts] ; python_version >= '3.12'\"]\n", " --group tools"),
    ],
)
def test_the_table_that_declares_it_is_moved(machine, capfd, declared, options):
    machine.pin(declared)
    code, printed = machine.update(capfd, "--ref", "main", "--repo", "file:///r")
    assert code == 0, printed
    extra = "[charts]" if "charts" in declared else ""
    marker = " ; python_version >= '3.12'" if "charts" in declared else ""
    assert machine.moves() == [f"uv add{options} azvedi{extra} @ git+file:///r@main{marker}"]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ('[dependency-groups]\ndev = ["pytest"]\n\n[tool.uv]\n', "declares no azvedi"),
        ('[project]\ndependencies = ["azvedi"]\n[dependency-groups]\ndev = ["azvedi"]\n[tool.uv]\n', "more than once"),
        ('[dependency-groups]\ndev = ["azvedi"]\n', "only uv is supported"),
    ],
)
def test_refusal_leaves_every_file(machine, capfd, text, reason):
    machine.pin(text, lock=None)
    before = machine.files()
    code, printed = machine.update(capfd, "--ref", "v0.10.0")
    assert code == 2 and reason in printed
    assert '@ git+https://github.com/akumidv/azvedi@v0.10.0"' in printed and "azvedi verify" in printed
    assert machine.calls() == [] and machine.files() == before


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        (((), {"FAKE_TAGS": "v1.0.0rc1 nightly"}), "no release tag"),
        (((), {"FAKE_GIT_EXIT": "128"}), "cannot read the releases"),
        (((), {"PATH": ""}), "cannot run `git`"),
        ((("--ref=-x",), {}), "is refused"),
        ((("--repo=--upload-pack=x",), {}), "is refused"),
        ((("--ref", "v0.10.0"), {"PATH": ""}), "`uv` is not found"),
    ],
)
def test_no_target_or_no_tool_changes_nothing(machine, capfd, monkeypatch, case, reason):
    words, setup = case
    machine.pin(PIN)
    for name, value in setup.items():
        monkeypatch.setenv(name, value)
    before = machine.files()
    code, printed = machine.update(capfd, *words)
    assert code == 2 and reason in printed, printed
    assert machine.moves() == [] and machine.files() == before


def test_slow_network_is_an_error(machine, capfd, monkeypatch):
    def hang(command, **options):
        raise subprocess.TimeoutExpired(command, options["timeout"])

    machine.pin(PIN)
    monkeypatch.setattr(subprocess, "run", hang)
    monkeypatch.setattr("azvedi.attach.update._current", lambda _: "0.9.0")
    code, printed = machine.update(capfd)
    assert code == 2 and "more than 60 s" in printed


def test_without_a_contract_nothing_runs(machine, capfd):
    machine.pin(PIN)
    (machine.root / "study.toml").unlink()
    code, printed = machine.update(capfd)
    assert code == 2 and "run `azvedi init` first" in printed
    assert machine.calls() == []


@pytest.mark.parametrize("lock", ["lock\r\n", None])
def test_failed_uv_add_restores_both_files(machine, capfd, monkeypatch, lock):
    monkeypatch.setenv("FAKE_UV_EXIT", "1")
    machine.pin(PIN, lock=lock)
    before = machine.files()
    code, printed = machine.update(capfd)
    assert code == 2, printed
    assert "resolution failed" in printed and "may need `uv sync`" in printed
    assert machine.files() == before
    assert len(machine.calls()) == 1


@pytest.mark.parametrize(
    ("fails", "ran"),
    [
        ("init", ["init"]),
        ("sync --check", ["init", "sync --check"]),
        ("verify", ["init", "sync --check", "verify"]),
    ],
)
def test_realign_stops_at_the_first_failure(machine, capfd, monkeypatch, fails, ran):
    monkeypatch.setenv("FAKE_FAIL", fails)
    machine.pin(PATH_PIN)
    code, printed = machine.update(capfd)
    assert code == 3, printed
    assert machine.calls() == [f"azvedi {words}" for words in ran]


def test_update_never_writes_contract(project, capfd):
    """R19.5: the real `init` of an environment without its own program, on a contract of another schema."""
    contract = CONTRACT.replace("schema = 1", "schema = 0").encode()
    (project.root / "study.toml").write_bytes(contract)
    project.write("pyproject.toml", PATH_PIN)
    code = cli.main(["update", "--root", str(project.root)])
    printed = capfd.readouterr()
    assert code == 1, printed.err
    assert printed.err == (
        "azvedi update: study.toml has schema = 0, this release reads schema 1; "
        "change the file by hand as the changelog says\n"
    )
    assert (project.root / "study.toml").read_bytes() == contract
    assert not (project.root / "AGENTS.md").exists()


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])
    assert stop.value.code == 0
    assert capsys.readouterr().out == f"azvedi {azvedi.__version__}\n"


def release_repository(folder):
    """A bare repository of this checkout with the releases v0.1.0 and v0.2.0."""
    git = shutil.which("git")
    work = folder / "work"
    ignored = shutil.ignore_patterns("__pycache__")
    for name in ("src", "skills"):
        shutil.copytree(REPO / name, work / name, ignore=ignored)
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copyfile(REPO / name, work / name)

    def run(*words):
        identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false")
        subprocess.run([git, *identity, *words], cwd=work, check=True, capture_output=True)

    run("init", "-q")
    version = work / "src" / "azvedi" / "__init__.py"
    text = version.read_text(encoding="utf-8")
    for number in ("0.1.0", "0.2.0"):
        version.write_text(text.replace(f'"{azvedi.__version__}"', f'"{number}"'), encoding="utf-8")
        run("add", "-A")
        run("commit", "-qm", number)
        run("tag", f"v{number}")
    run("clone", "-q", "--bare", ".", str(folder / "azvedi.git"))
    return (folder / "azvedi.git").as_uri()


@pytest.mark.slow
@pytest.mark.parametrize("form", ["folder", "tag"])
def test_real_uv_moves_the_pin(tmp_path, form):
    uv = shutil.which("uv")
    if not uv or not shutil.which("git"):
        pytest.skip("no `uv` or `git`")
    url = release_repository(tmp_path)
    environ = {name: value for name, value in os.environ.items() if name not in ("PYTHONPATH", "VIRTUAL_ENV")}
    environ["UV_OFFLINE"] = "1"
    consumer = tmp_path / "consumer"
    consumer.mkdir()
    head = '[project]\nname = "consumer"\nversion = "1"\nrequires-python = ">=3.12"\n\n[dependency-groups]\n'
    if form == "folder":
        pin = 'dev = [\n    "azvedi",  # kept\n]\n\n[tool.uv.sources]\nazvedi = { path = "../work", editable = true }\n'
    else:
        pin = f'dev = [\n    "azvedi @ git+{url}@v0.1.0",  # kept\n]\n'
    (consumer / "pyproject.toml").write_text(head + pin, encoding="utf-8")
    synced = subprocess.run([uv, "sync"], cwd=consumer, env=environ, capture_output=True, text=True, check=False)
    if synced.returncode:
        pytest.skip(f"uv cannot work offline: {synced.stderr.strip()[-300:]}")
    program_path = consumer / ".venv" / "bin" / "azvedi"

    def azvedi_run(*words):
        done = subprocess.run(
            [program_path, *words], cwd=consumer, env=environ, capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stdout + done.stderr
        return done.stdout

    azvedi_run("init")
    contract = (consumer / "study.toml").read_bytes()
    steps = [("--ref", "v0.1.0"), ()] if form == "folder" else [()]
    for words in steps:
        azvedi_run("update", *words, "--repo", url)
    assert azvedi_run("--version") == "azvedi 0.2.0\n"
    manifest = tomllib.loads((consumer / "pyproject.toml").read_text(encoding="utf-8"))
    assert manifest["dependency-groups"]["dev"] == ["azvedi"]
    assert manifest["tool"]["uv"]["sources"] == {"azvedi": {"git": url, "rev": "v0.2.0"}}
    assert "# kept" in (consumer / "pyproject.toml").read_text(encoding="utf-8")
    assert tomllib.loads((consumer / ".azvedi.toml").read_text(encoding="utf-8"))["version"] == "0.2.0"
    assert (consumer / "study.toml").read_bytes() == contract
