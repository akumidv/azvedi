"""The core runs with the standard library alone."""

import os
import pkgutil
import subprocess
import sys
from pathlib import Path

import azvedi

SOURCE = Path(azvedi.__file__).parents[1]
# -S leaves site-packages out, so an import of any third-party module fails.
BARE = [sys.executable, "-S", "-B", "-c"]


def test_core_commands_without_extras(consumer):
    script = f"import sys; sys.path.insert(0, {str(SOURCE)!r}); from azvedi import cli; sys.exit(cli.main())"
    status = subprocess.run([*BARE, script, "status", "--root", consumer], capture_output=True, text=True, check=False)
    check = subprocess.run([*BARE, script, "check", "--root", consumer], capture_output=True, text=True, check=False)
    assert (status.returncode, status.stderr) == (0, "")
    assert (check.returncode, check.stderr) == (1, "")
    assert check.stdout.splitlines() == [
        "ERROR knots/questions/00_loops/02_eight/README.md: 0 status lines, expected exactly one",
        "ERROR tea/questions/01_brewing/01_time/README.md:7: missing link target: ../02_missing/README.md",
        "checked 10, errors 2, units without a plan 5",
        "looked at: claims 0, links 8, lib: keys 0, executions run 0 of 0",
    ]


# The modules that need an extra; everything else is the core.
EXTRA = {"azvedi.reader.app", "azvedi.reader.document", "azvedi.reader.render"}


def test_core_imports_stdlib_only():
    found = (m.name for m in pkgutil.walk_packages(azvedi.__path__, "azvedi."))
    names = [name for name in found if not name.endswith("__main__") and name not in EXTRA]
    assert "azvedi.checks.run" in names
    script = f"import sys; sys.path.insert(0, {str(SOURCE)!r}); import {', '.join(names)}"
    done = subprocess.run([*BARE, script], capture_output=True, text=True, check=False)
    assert done.stderr == ""


def test_library_commands_without_extras(tmp_path):
    script = f"import sys; sys.path.insert(0, {str(SOURCE)!r}); from azvedi import cli; sys.exit(cli.main())"
    environ = os.environ | {"XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_CACHE_HOME": str(tmp_path / "cache")}
    (tmp_path / "books").mkdir()
    steps = (
        ["init", tmp_path / "catalogue"],
        ["place", "books", tmp_path / "books"],
        ["update", "--write"],
        ["check"],
    )
    for step in steps:
        done = subprocess.run(
            [*BARE, script, "library", *step], capture_output=True, text=True, check=False, env=environ
        )
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
