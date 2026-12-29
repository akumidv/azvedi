"""`azvedi check --run` runs the plan's executions and compares the numbers they print (R13.15)."""

import sys

import pytest

from azvedi import cli
from azvedi.checks import run
from azvedi.contract import study

PLAN = "units/bowline/README.toml"

ROPE = """# Rope

**Status:** draft

**Outcome:** knot it.

**Prerequisites:** none

## Explanation

It holds.

## Example

A line.

## Check yourself

Tie it.
"""

ROPE_PLAN = """schema = 1

[plan]
schema = 1
outcome = "knot it"
prerequisites = []
example = "a line"
self_check = "tie it"

[[plan.execution]]
id = "table"
command = "{command}"
expect = [{ label = "total =", value = 6.09, tolerance = 0.01 }]
"""


def errors(project, *paths, do_run=False):
    report = run.run(project.root, study.load(project.root / "study.toml"), paths, say=_announce if do_run else None)
    return [str(finding) for finding in report.findings if not finding.is_note]


def _announce(text: str) -> None:
    print(text, flush=True)


def declare(project, plan, command, expect='expect = [{ label = "total =", value = 6.09, tolerance = 0.01 }]'):
    block = f'\n[[plan.execution]]\nid = "table"\ncommand = "{command}"\n{expect}\n'
    project.edit(plan, 'section = "explanation"\n', f'section = "explanation"\n{block}')


def test_run_compares_printed_numbers(project):
    project.write("units/bowline/count.py", 'print("total = 6.09")\n')
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    assert errors(project, "units/bowline", do_run=True) == []
    project.write("units/bowline/count.py", 'print("total = 7.5")\n')
    found = errors(project, "units/bowline", do_run=True)
    assert len(found) == 1
    assert "units/bowline" in found[0] and "'table'" in found[0] and "'total ='" in found[0]


def test_two_units_run_each_execution_once(project):
    project.write("units/bowline/count.py", 'print("total = 6.09")\n')
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    project.write("units/rope/count.py", 'print("total = 6.09")\n')
    project.write("units/rope/README.md", ROPE)
    project.write("units/rope/README.toml", ROPE_PLAN.replace("{command}", f"{sys.executable} units/rope/count.py"))
    contract = study.load(project.root / "study.toml")
    report = run.run(project.root, contract, ["units/bowline", "units/rope"], say=_announce)
    assert (report.looked.run, report.looked.declared) == (2, 2)
    assert [str(finding) for finding in report.findings if not finding.is_note] == []


def test_missing_command_fails_once(project):
    expect = 'expect = [{ label = "a =", value = 1.0 }, { label = "b =", value = 2.0 }]'
    declare(project, PLAN, "no-such-command", expect)
    found = errors(project, "units/bowline", do_run=True)
    assert len(found) == 1  # one finding for the run, not one per label
    assert "exited 127" in found[0]


def test_failed_run_shows_its_last_line(project):
    project.write("units/bowline/count.py", "import sys\nprint('noise')\nsys.exit(3)\n")
    expect = 'expect = [{ label = "a =", value = 1.0 }, { label = "b =", value = 2.0 }]'
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py", expect)
    found = errors(project, "units/bowline", do_run=True)
    assert len(found) == 1
    assert found[0].endswith("exited 3: noise")


def test_absent_label_fails(project):
    project.write("units/bowline/count.py", "print('nothing here')\n")
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    found = errors(project, "units/bowline", do_run=True)
    assert len(found) == 1
    assert "did not print label 'total ='" in found[0]


def test_comma_decimal_is_the_same_number(project):
    project.write("units/bowline/count.py", "print('total = 6,09')\n")
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    assert errors(project, "units/bowline", do_run=True) == []


def test_without_run_no_command_starts(project):
    project.write("units/bowline/count.py", "open('raced.txt', 'w').write('x')\n")
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    assert errors(project, "units/bowline") == []
    assert not (project.root / "raced.txt").exists()


def test_each_command_is_announced(project, capsys):
    project.write("units/bowline/count.py", "print('total = 6.09')\n")
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py")
    run.run(project.root, study.load(project.root / "study.toml"), ["units/bowline"], say=_announce)
    assert "running units/bowline table" in capsys.readouterr().out


def test_run_without_a_path_is_refused(project, capsys):
    assert cli.main(["check", "--run", "--root", str(project.root)]) == 2
    assert "--run needs" in capsys.readouterr().err


def test_a_value_not_filled_in_yet_is_named_with_what_was_printed(project):
    project.write("units/bowline/count.py", 'print("total = 6.09")\n')
    declare(project, PLAN, f"{sys.executable} units/bowline/count.py", 'expect = [{ label = "total =" }]')
    found = errors(project, "units/bowline", do_run=True)
    assert found == [
        "ERROR units/bowline/README.toml: execution 'table' of units/bowline: label 'total =' printed 6.09; "
        "write it in the plan as its value",
        "ERROR units/bowline/README.toml: execution 'table': label 'total =' has no value yet; "
        "take it from the program's output",
    ]


COUNTER = """import sys
open('starts.txt', 'a').write(sys.argv[1] + ' ')
print('total = 6.09')
sys.exit(int(sys.argv[2]))
"""


@pytest.mark.parametrize("status", [0, 3])
def test_equal_commands_of_a_unit_start_once(project, status):
    """Each execution keeps its own findings; another unit and another check start the command again."""
    project.write("count.py", COUNTER)
    command = f"{sys.executable} count.py"
    expect = 'expect = [{ label = "total =", value = 7.0 }]'
    blocks = "".join(
        f'\n[[plan.execution]]\nid = "{name}"\ncommand = "{command} {args}"\n{expect}\n'
        for name, args in (("table", f"shared {status}"), ("again", f"shared  {status}"), ("other", "other 0"))
    )
    project.edit(PLAN, 'section = "explanation"\n', f'section = "explanation"\n{blocks}')
    project.write("units/rope/README.md", ROPE)
    project.write("units/rope/README.toml", ROPE_PLAN.replace("{command}", f"{command} shared {status}"))
    found = errors(project, "units/bowline", "units/rope", do_run=True)
    starts = (project.root / "starts.txt").read_text(encoding="utf-8").split()
    assert sorted(starts) == ["other", "shared", "shared"]
    bowline = [finding for finding in found if "of units/bowline" in finding]
    assert len(bowline) == 3
    for name in ("table", "again"):
        ending = f"exited {status}: total = 6.09" if status else "expected 7.0 within"
        assert any(f"'{name}'" in finding and ending in finding for finding in bowline)
    errors(project, "units/bowline", do_run=True)
    assert len((project.root / "starts.txt").read_text(encoding="utf-8").split()) == 5
