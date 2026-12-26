import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from azvedi import cli

REPO = Path(__file__).parents[2]
RUN = "import sys; sys.path.insert(0, sys.argv[1]); from azvedi import cli; sys.exit(cli.main(sys.argv[2:]))"


def holds_every_skill(folder):
    shipped = sorted(path.name for path in (REPO / "skills").iterdir())
    return shipped == sorted(path.parent.name for path in folder.glob("skills/*/SKILL.md"))


def test_sources_reachable(tmp_path, capsys):
    # The editable install the tests run from.
    assert cli.main(["path"]) == 0
    printed = Path(capsys.readouterr().out.strip())
    assert printed == REPO
    assert holds_every_skill(printed)

    # The wheel, built from the machine's cache: no network.
    uv = shutil.which("uv")
    assert uv, "uv builds the wheel"
    build = [uv, "build", "--offline", "--wheel", "--out-dir", str(tmp_path / "dist"), str(REPO)]
    subprocess.run(build, check=True, capture_output=True)
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    site = tmp_path / "site"
    zipfile.ZipFile(wheel).extractall(site)
    command = [sys.executable, "-I", "-c", RUN, str(site), "path"]
    done = subprocess.run(command, check=True, capture_output=True, text=True, cwd=tmp_path)
    installed = Path(done.stdout.strip())
    assert installed == site / "azvedi" / "_tree"
    assert holds_every_skill(installed)


def test_method_folder(capsys):
    assert cli.main(["path", "method"]) == 0
    folder = Path(capsys.readouterr().out.strip())
    assert {"author.md", "library.md", "revise.md", "questions.md"} <= {path.name for path in folder.iterdir()}
