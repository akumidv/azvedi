"""The command: its options, the loopback default and the message without the extra; no extra is needed."""

import subprocess
import sys
import tomllib
from pathlib import Path

import azvedi
from azvedi import cli
from azvedi.contract import study

SOURCE = Path(azvedi.__file__).parents[1]


def test_without_the_extra_the_command_exits_2_and_names_the_install_command(knots: Path):
    script = f"import sys; sys.path.insert(0, {str(SOURCE)!r}); from azvedi import cli; sys.exit(cli.main())"
    # -S leaves site-packages out, so the extra is not there
    run = [sys.executable, "-S", "-B", "-c", script]
    done = subprocess.run([*run, "reader", "--root", knots], capture_output=True, text=True, check=False, timeout=60)
    assert done.returncode == 2
    assert 'uv add --dev "azvedi[reader]"' in done.stderr
    status = subprocess.run([*run, "status", "--root", knots], capture_output=True, text=True, check=False, timeout=60)
    assert (status.returncode, status.stderr) == (0, "")


def test_it_listens_on_the_loopback_address_by_default():
    args = cli._parser().parse_args(["reader"])
    assert (args.host, args.port, args.allow_host) == ("127.0.0.1", 8000, [])


def test_both_catalogues_have_the_same_words():
    english, russian = study.catalogue("en")["reader"], study.catalogue("ru")["reader"]
    assert english.keys() == russian.keys()


def test_the_extra_declares_what_the_reader_imports():
    declared = tomllib.loads((SOURCE.parent / "pyproject.toml").read_text(encoding="utf-8"))
    names = {line.split(">=")[0] for line in declared["project"]["optional-dependencies"]["reader"]}
    assert names == {"fastapi", "markdown", "pygments", "pymdown-extensions", "uvicorn"}
    assert declared["project"]["dependencies"] == []
