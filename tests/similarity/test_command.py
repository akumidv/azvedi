import json
import unicodedata

import pytest

from azvedi import cli

PLAN = """[plan]
schema = 1
outcome = "tie a bowline"
prerequisites = ["units/old/reef"]
example = "a mooring line"
self_check = "tie it around a post"
"""


def _run(project, *args):
    return cli.main(["similar", *args, "--root", str(project.root)])


def _snapshot(folder):
    return {path: path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def _units(capsys):
    return [line.split()[-1] for line in capsys.readouterr().out.splitlines()]


def test_duplicate_leaves_the_unit_out(project, capsys):
    before = _snapshot(project.root)
    assert _run(project, "units/knots/bowline") == 0
    listed = _units(capsys)
    assert listed[0] == "units/knots/reef"
    assert "units/knots/bowline" not in listed
    assert _snapshot(project.root) == before


@pytest.mark.parametrize(
    "subject", ["units/knots/reef/", "units/old/reef", "{root}/units/knots/reef/README.md"], ids=str
)
def test_unit_named_in_other_forms(project, capsys, subject):
    assert _run(project, subject.format(root=project.root), "--json") == 0
    assert json.loads(capsys.readouterr().out)["unit"] == "units/knots/reef"


def test_unit_id_in_decomposed_form(project, capsys):
    project.write("units/knots/узел-й/README.md", "# Узел\n\nA rope.\n")
    assert _run(project, unicodedata.normalize("NFD", "units/knots/узел-й"), "--json") == 0
    assert json.loads(capsys.readouterr().out)["unit"] == "units/knots/узел-й"


def test_json_is_one_document_and_the_same_each_time(project, capsys):
    assert _run(project, "units/tea/green", "--json", "--limit", "1") == 0
    first = capsys.readouterr().out
    assert _run(project, "units/tea/green", "--json", "--limit", "1") == 0
    assert capsys.readouterr().out == first
    document = json.loads(first)
    assert (document["schema"], document["point"], len(document["proposals"])) == (1, "duplicate", 1)
    proposal = document["proposals"][0]
    assert proposal["score"] == round(proposal["score"], 3)
    assert {key: proposal[key] for key in ("unit", "rank", "asserted_by", "ranker")} == {
        "unit": "units/tea/black",
        "rank": 1,
        "asserted_by": "model-proposed",
        "ranker": "bm25",
    }


def test_code_comments_and_link_targets_are_not_compared(project, capsys):
    draft = project.write(
        "draft.md",
        "Zebra <!-- sail --> [zebra](../sail/sail.md) https://example.org/sail\n\n```\nsail\n```\n\n"
        "<!-- azvedi:generated -->\nsail\n<!-- /azvedi:generated -->\n\n[ref]: ../sail.md\n",
    )
    assert _run(project, str(draft)) == 0
    assert capsys.readouterr().out == "no proposals\n"


def test_placement_leaves_the_choice_to_the_author(project, capsys):
    draft = project.write("draft.md", "A rope around a sail.\n")
    assert _run(project, str(draft), "--point", "placement", "--limit", "1") == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].split()[::2] == ["1", "units/knots"]
    assert out[1].split()[-1] == "units/knots/reef"
    assert out[-1].endswith("the author's choice")
    assert "new unit" in out[-1]


def test_prerequisite_leaves_out_the_declared(project, capsys):
    assert _run(project, "units/knots/bowline", "--point", "prerequisite") == 0
    assert "units/knots/reef" in _units(capsys)
    project.write("units/knots/bowline/README.toml", PLAN)
    assert _run(project, "units/knots/bowline", "--point", "prerequisite", "--json") == 0
    proposals = json.loads(capsys.readouterr().out)["proposals"]
    assert "units/knots/reef" not in [proposal["unit"] for proposal in proposals]
    assert [proposal["rank"] for proposal in proposals] == list(range(1, len(proposals) + 1))


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["units/knots/none"], "no unit 'units/knots/none' and no file"),
        (["units/knots"], "no unit"),
        (["x" * 5000], "no unit"),
        (["units/knots/reef", "--point", "placement"], "asked for a draft"),
        (["{draft}", "--point", "prerequisite"], "asked for a unit"),
        (["units/knots/reef", "--limit", "0"], "name 1 or more"),
        (["{empty}"], "holds no words"),
        (["{binary}"], "is not a UTF-8 text"),
    ],
)
def test_refusals(project, capsys, args, message):
    draft = project.write("draft.md", "rope\n")
    empty = project.write("empty.md", "<!-- nothing -->\n")
    binary = project.root / "binary.md"
    binary.write_bytes(b"\xff\xfe\0")
    assert _run(project, *(arg.format(draft=draft, empty=empty, binary=binary) for arg in args)) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err


@pytest.mark.parametrize(
    ("file", "content", "args"),
    [
        ("units/tea/green/README.md", b"\xff", ["units/knots/reef"]),
        ("units/knots/reef/README.toml", b"[plan\n", ["units/knots/reef", "--point", "prerequisite"]),
    ],
)
def test_broken_project_file(project, capsys, file, content, args):
    (project.root / file).write_bytes(content)
    assert _run(project, *args) == 2
    assert file in capsys.readouterr().err
