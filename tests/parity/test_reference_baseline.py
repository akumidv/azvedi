"""R21.1: the parity baseline is complete, unaltered and pinned to its inputs."""

import json
import os
import shutil
from pathlib import Path

import baseline
import pytest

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
