"""R21.1: the parity baseline is complete, unaltered and pinned to its inputs."""

import json
import os
import shutil
from pathlib import Path

import baseline
import pytest

from azvedi.contract import study, units
from azvedi.graph import declarations
from azvedi.plan import study as study_plan

FIXTURE = Path(__file__).parent / "fixture"
SYNTHETIC = FIXTURE / "baseline"
# The exact baseline stays in the reference project; its owner points this variable at it.
REFERENCE = os.environ.get("AZVEDI_REFERENCE_BASELINE")


def test_baseline_complete() -> None:
    assert baseline.problems(SYNTHETIC) == []


@pytest.mark.skipif(not REFERENCE, reason="AZVEDI_REFERENCE_BASELINE is not set")
def test_reference_baseline_complete() -> None:
    assert baseline.problems(Path(REFERENCE or "")) == []


def test_synthetic_baseline_matches_its_tree() -> None:
    manifest = json.loads((SYNTHETIC / baseline.MANIFEST).read_text(encoding="utf-8"))
    assert manifest["inputs"] == baseline.tree_id(FIXTURE / "tree")


@pytest.mark.parametrize("name", baseline.COMMANDS)
def test_missing_output_is_reported(tmp_path: Path, name: str) -> None:
    copy = shutil.copytree(SYNTHETIC, tmp_path / "baseline")
    (copy / f"{name}.txt").unlink()
    assert baseline.problems(copy) == [f"{name}: not captured"]


def test_altered_output_is_reported(tmp_path: Path) -> None:
    copy = shutil.copytree(SYNTHETIC, tmp_path / "baseline")
    with (copy / "links.txt").open("a", encoding="utf-8") as output:
        output.write("extra\n")
    assert baseline.problems(copy) == ["links: the stored output differs from its recorded sha256"]


def test_missing_unit_is_reported(tmp_path: Path) -> None:
    copy = shutil.copytree(SYNTHETIC, tmp_path / "baseline")
    units = json.loads((copy / baseline.UNITS).read_text(encoding="utf-8"))
    (copy / baseline.UNITS).write_text(json.dumps(units[1:]), encoding="utf-8")
    assert len(baseline.problems(copy)) == 1


KINDS = {"подтема": "unit", "раздел": "section", "тема": "theme"}


def baseline_units(folder: Path) -> set[tuple[str, str]]:
    rows = json.loads((folder / baseline.UNITS).read_text(encoding="utf-8"))
    return {(row["unit"], KINDS[row["kind"]]) for row in rows}


def discovered(root: Path, contract: Path) -> set[tuple[str, str]]:
    return {(unit.id, unit.kind) for unit in units.discover(root, study.load(contract))}


def test_route_conflicts_reported(consumer: Path) -> None:
    # The routes page of the tree has a branch "brewing, then basics", though brewing needs the water unit.
    route = 'route = ["tea/questions/01_brewing", "tea/questions/00_basics"]'
    with (consumer / study.FILE_NAME).open("a", encoding="utf-8") as contract_file:
        contract_file.write(f'\n[plan]\ndefault_track = "reverse"\n[plan.tracks.reverse]\n{route}\n')
    contract = study.load(consumer / study.FILE_NAME)
    graph = declarations.read(consumer, contract, units.discover(consumer, contract)).graph
    plan = study_plan.plan(graph, study_plan.select_track(contract, "", ()), dict.fromkeys(graph.units, "draft"), {})
    assert [step.unit for step in plan.steps][:3] == [
        "tea/questions/00_basics/01_leaf",
        "tea/questions/00_basics/02_вода",
        "tea/questions/01_brewing/01_time",
    ]
    assert len(plan.steps) == len(graph.units)  # nothing was dropped to keep the route
    assert [(conflict.first, conflict.second, conflict.unit, conflict.later) for conflict in plan.route_conflicts] == [
        (
            "tea/questions/01_brewing",
            "tea/questions/00_basics",
            "tea/questions/01_brewing/01_time",
            "tea/questions/00_basics/01_leaf",
        )
    ]


def test_unit_discovery_matches_baseline() -> None:
    found = discovered(FIXTURE / "tree", FIXTURE / "study.toml")
    # The reference's own table leaves out the unit without a status line.
    assert found - baseline_units(SYNTHETIC) == {("knots/questions/00_loops/02_eight", "unit")}
    assert baseline_units(SYNTHETIC) <= found


@pytest.mark.skipif(not REFERENCE, reason="AZVEDI_REFERENCE_BASELINE is not set")
def test_reference_units_are_discovered() -> None:
    folder = Path(REFERENCE or "").resolve()
    root = folder.parents[2]
    # Units written after the baseline may be added, none of the captured ones may be lost.
    assert baseline_units(folder) <= discovered(root, root / study.FILE_NAME)
