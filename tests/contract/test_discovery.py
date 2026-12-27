import unicodedata

import pytest

from azvedi.checks import run
from azvedi.contract import study, units


def test_unicode_path_nfc_id(project):
    nfd = unicodedata.normalize("NFD", "units/йод")
    project.write(f"{nfd}/README.md", "# x\n")
    ids = [unit.id for unit in units.discover(project.root, study.load(project.root / "study.toml"))]
    assert unicodedata.normalize("NFC", nfd) in ids
    assert units.resolve(nfd, {}) in ids


def test_unit_id_case_significant(project):
    project.edit("units/bowline/README.toml", "prerequisites = []", 'prerequisites = ["units/Knot"]')
    project.write("units/knot/README.md", "# x\n\n**Status:** draft\n")
    report = run.run(project.root, study.load(project.root / "study.toml"), ["units/bowline"])
    assert [f.message for f in report.findings] == [
        "claims 'holds' planned at E1-E3 or E6 name no sources",
        "prerequisite 'units/Knot' is not an existing unit (a gap)",
    ]
    assert report.errors == 0


def test_moved_unit_resolves_through_alias():
    assert units.resolve("a", {"a": "b", "b": "c"}) == "c"
    assert units.resolve("a", {"a": "b", "b": "a"}) in {"a", "b"}


def test_skipped_folders_hold_no_units(project):
    project.write("units/_drafts/x/README.md", "# x\n")
    assert len(units.discover(project.root, study.load(project.root / "study.toml"))) == 1


def test_unknown_path_is_an_error(project):
    with pytest.raises(ValueError, match="units/nope"):
        run.run(project.root, study.load(project.root / "study.toml"), ["units/nope"])
