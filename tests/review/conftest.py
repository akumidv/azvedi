import hashlib
import tempfile

import pytest

from azvedi.contract import study, units
from azvedi.review import changes
from azvedi.status import digest

RUN = """schema = 1
id = "bowline-1"
mode = "full"
unit = "units/bowline"
digest = "{digest}"
basis = "{basis}"
snapshot = "{snapshot}"
pack = "p"
checklist = "c"
method = "0.1"
check_errors = 0
copy = ["README.md", "README.toml"]
independence = "cross-family"
contaminated = "unknown"
author = {{ engine = "pen", family = "x", assumed = true }}
reviewer = {{ engine = "Lens", family = "y", session = "s", level = "verifier", model = "m1" }}

[self_check]
attempt = "a"
revealed_after_attempt = true

[[span]]
key = "web:knots"
locator = "p. 1"

[[rerun]]
execution = "load"
exit_status = 0
values = [{{ label = "load =", expected = 2.5, got = 2.5, ok = true }}]
"""

RESULT = """schema = 1
inventory_complete = true
coverage_confirmed = true

[[source]]
claim = "holds"
evidence = "E1"
key = "web:knots"
locator = "p. 1"
outcome = "supports"

[[source]]
claim = "strength"
evidence = "E5"
outcome = "supports"
"""

CLAIM = """
[[plan.claim]]
id = "strength"
statement = "The line takes a load of 2.5."
kind = "computed"
outcome_required = true
planned_evidence = "E5"
section = "example"
execution = "load"

[[plan.execution]]
id = "load"
command = "python load.py"
expect = [{ label = "load =", value = 2.5, tolerance = 0.1 }]
"""


@pytest.fixture(autouse=True)
def scratch(tmp_path, monkeypatch):
    """The scratch folders of a review, kept ones included, stay under pytest's folder."""
    folder = tmp_path / "azvedi-tmp"
    folder.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(folder))


class Reviewed:
    """A unit with a run that meets every stamp condition."""

    folder = ".azvedi/reviews/bowline-1"

    def __init__(self, project) -> None:
        self.project = project
        self.root = project.root
        text = (self.root / "units/bowline/README.toml").read_text(encoding="utf-8")
        project.write("units/bowline/README.toml", text + CLAIM)
        project.write("units/bowline/solution.md", "Around the post, then through the loop.\n")
        self.record()

    def record(self) -> None:
        """Write the run, its snapshot and its result for the text as it is now, as the driver would."""
        text, snapshot = self._run("units/bowline")
        self.project.write(f"{self.folder}/snapshot.json", snapshot)
        self.project.write(f"{self.folder}/run.toml", text)
        self.project.write(f"{self.folder}/result.toml", RESULT)

    def record_section(self) -> None:
        """Write a run of the section `units`."""
        text, snapshot = self._run("units")
        self.project.write(".azvedi/reviews/knots-1/snapshot.json", snapshot)
        self.project.write(".azvedi/reviews/knots-1/run.toml", text.replace("bowline-1", "knots-1"))
        self.project.write(".azvedi/reviews/knots-1/result.toml", RESULT)

    def _run(self, unit_id: str) -> tuple[str, str]:
        contract = study.load(self.root / "study.toml")
        found = units.discover(self.root, contract)
        unit = next(unit for unit in found if unit.id == unit_id)
        rests_on = digest.basis(unit.kind, contract)
        snapshot = changes.snapshot(unit, digest.covered(unit, found, rests_on), rests_on)
        values = {
            "digest": digest.digest(unit, found, rests_on),
            "basis": rests_on.id,
            "snapshot": hashlib.sha256(snapshot.encode("utf-8")).hexdigest(),
        }
        return RUN.format(**values).replace('unit = "units/bowline"', f'unit = "{unit_id}"'), snapshot

    def edit_run(self, old, new):
        self.project.edit(f"{self.folder}/run.toml", old, new)

    def edit_result(self, old, new):
        self.project.edit(f"{self.folder}/result.toml", old, new)

    def edit_article(self, old, new):
        self.project.edit("units/bowline/README.md", old, new)

    @property
    def article(self) -> str:
        return (self.root / "units/bowline/README.md").read_text(encoding="utf-8")


@pytest.fixture
def reviewed(project) -> Reviewed:
    return Reviewed(project)
