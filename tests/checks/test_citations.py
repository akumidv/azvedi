import pytest

from azvedi import cli
from azvedi.checks import run
from azvedi.contract import study

ARTICLE = "units/bowline/README.md"
BRIEF = "units/bowline/brief.md"
SOURCES = """## Sources

1. Knot guide `web:knots.example/guide`.
2. Bowline paper `doi:10.1000/bow`.
"""
NO_CLAIMS = """```toml
schema = 1
outcome = "x"
prerequisites = []
example = "y"
self_check = "z"
```
"""


def setup(project, sources=SOURCES, cites="It holds [1] and [2]."):
    """The bowline unit with a numbered sources list and text citing both entries.

    The claim is computed at E4: a kind that allows that evidence and needs no source.
    """
    project.edit(BRIEF, 'kind = "definition"', 'kind = "computed"')
    project.edit(BRIEF, 'planned_evidence = "E1"', 'planned_evidence = "E4"')
    project.edit(ARTICLE, "It holds.", cites)
    project.edit(ARTICLE, "Tie it.", "Tie it.\n\n" + sources.rstrip("\n"))


def findings(project):
    """What `check` finds, without the note on sources that have no local copy (R29.12): here none has one."""
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    return [finding for finding in found if "will ask for local copies" not in str(finding)]


def errors(project):
    return [str(finding) for finding in findings(project) if not finding.is_note]


def test_a_cited_numbered_list_passes(project):
    setup(project)
    assert findings(project) == []


def test_entries_must_be_numbered_in_order(project):
    setup(project, sources=SOURCES.replace("2. Bowline", "3. Bowline"), cites="It holds [1] and [3].")
    found = errors(project)
    assert len(found) == 1
    assert "entry writes 3. but is number 2 in the list: renumber" in found[0]


def test_a_reference_to_no_entry_fails(project):
    setup(project, cites="It holds [1], [2] and [5].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: reference [5] names no entry of the sources list: "
        "add entry 5. or drop the reference"
    ]


def test_an_entry_no_reference_uses_fails(project):
    setup(project, cites="It holds [1].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:24: entry 2. is referenced nowhere: cite [2] in the text or drop the entry"
    ]


def test_a_reference_inside_the_list_is_no_reference(project):
    setup(project, cites="It holds [1].")
    project.edit(ARTICLE, "2. Bowline paper", "2. Bowline paper [2]")
    assert "entry 2. is referenced nowhere" in "".join(errors(project))


def test_one_key_may_be_the_first_key_of_one_entry_only(project):
    shared = SOURCES.replace("2. Bowline paper `doi:10.1000/bow`.", "2. Knot guide again `web:KNOTS.example/guide`.")
    setup(project, sources=shared)
    found = errors(project)
    assert len(found) == 1
    assert "entries 1., 2. share the first key `web:knots.example/guide`" in found[0]


def test_an_entry_without_a_key_is_a_note(project):
    setup(project, sources=SOURCES.replace("1. Knot guide `web:knots.example/guide`.", "1. Knot guide."))
    assert [str(finding) for finding in findings(project)] == [
        "note  units/bowline/README.md:23: entry 1. names no source key in backticks; add it"
    ]


def test_a_claim_key_in_no_entry_fails(project):
    setup(project, cites="It holds [1] and [2]. See `arxiv:9999.99999`.")
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["arxiv:9999.99999"]')
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: claim 'holds' names the source key `arxiv:9999.99999`, which is in no entry"
    ]


def test_a_claim_text_must_cite_its_entry(project):
    setup(project, cites="It holds [2].")
    project.edit(ARTICLE, "A line.", "A line [1].")
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    found = errors(project)
    assert found == [
        f"ERROR {ARTICLE}:11: claim 'holds' rests on `web:knots.example/guide`, "
        "but its text does not refer to it as [1]"
    ]
    project.edit(ARTICLE, "It holds [2].", "It holds [1] and [2].")
    assert errors(project) == []


def test_a_marker_alone_in_its_block_takes_the_block_before(project):
    setup(project)
    project.edit(
        ARTICLE,
        "It holds [1] and [2]. <!-- azvedi:claim holds -->",
        "It holds [1] and [2].\n\n<!-- azvedi:claim holds -->",
    )
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []
    project.edit(
        ARTICLE, "It holds [1] and [2].\n\n<!-- azvedi:claim holds -->", "It holds [2].\n\n<!-- azvedi:claim holds -->"
    )
    project.edit(ARTICLE, "A line.", "A line [1].")
    assert "does not refer to it as [1]" in "".join(errors(project))


def test_several_markers_of_one_claim_join_their_blocks(project):
    setup(project, cites="It holds [2].")
    project.edit(ARTICLE, "A line.", "A line.\n\nThe guide [1]. <!-- azvedi:claim holds -->")
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []


def test_a_table_is_part_of_its_block(project):
    setup(project, cites="It holds.")
    project.edit(ARTICLE, "A line.", "A line [2].")
    project.edit(
        ARTICLE,
        "It holds. <!-- azvedi:claim holds -->",
        "| step | result <!-- azvedi:claim holds --> |\n| --- | --- |\n| tie | holds [1] |",
    )
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []


@pytest.mark.parametrize(
    ("form", "number"),
    [
        ("[5]", 5),
        ("[5, §12.2.4]", 5),
        ("[5, page 12]", 5),
        ("[5, стр]", 5),
        ("[5,ab]", 5),
        ("[5, §4]", 5),
        ("[5, p. 7]", 5),
        ("[999]", 999),
    ],
)
def test_what_counts_as_a_reference(project, form, number):
    setup(project, cites=f"It holds [1] and [2]. {form}")
    found = errors(project)
    assert len(found) == 1
    assert f"reference [{number}]" in found[0]


@pytest.mark.parametrize(
    "form",
    [
        "[5, 3]",
        "[5,3]",
        "[5, 15]",
        "[5, -25]",
        "[5, -5]",
        "[5, +5]",
        "[5, −5]",
        "[5, n]",
        "[0, T]",
        "[01]",
        "[1000]",
        "[5](brief.md)",
        "[5][x]",
        "see [5]:",
        "![5]",
        "a][5]",
        "`[5]`",
        "``[5]``",
        "<!-- see [5] -->",
    ],
)
def test_what_is_no_reference(project, form):
    setup(project, cites=f"It holds [1] and [2]. {form}")
    assert findings(project) == []


def test_a_reference_in_a_code_fence_is_no_reference(project):
    setup(project)
    project.edit(ARTICLE, "A line.", "A line.\n\n```text\n[5]\n```")
    assert findings(project) == []


def test_a_reference_in_a_multi_line_comment_is_no_reference(project):
    setup(project)
    project.edit(ARTICLE, "A line.", "A line.\n\n<!--\nSee [5].\n-->")
    assert findings(project) == []


def test_an_entry_may_run_over_two_lines(project):
    setup(
        project,
        sources=SOURCES.replace(
            "1. Knot guide `web:knots.example/guide`.", "1. Knot guide\n   `web:knots.example/guide`."
        ),
    )
    assert findings(project) == []


def test_an_entry_may_write_a_parenthesis(project):
    setup(project, sources=SOURCES.replace("1. Knot", "1) Knot").replace("2. Bowline", "2) Bowline"))
    assert findings(project) == []


def test_an_answer_file_may_cite_an_entry(project):
    setup(project, cites="It holds [1].")
    project.write("units/bowline/solution.md", "Tie it [2].\n")
    assert findings(project) == []


def test_a_reference_in_an_answer_file_without_an_entry_fails(project):
    setup(project)
    project.write("units/bowline/solution.md", "Tie it.\nSee [5].\n")
    assert errors(project) == [
        "ERROR units/bowline/solution.md:2: reference [5] names no entry of the sources list: "
        "add entry 5. or drop the reference"
    ]


def test_a_cited_key_without_a_list_is_one_note(project):
    project.edit(BRIEF, 'kind = "definition"', 'kind = "computed"')
    project.edit(BRIEF, 'planned_evidence = "E1"', 'planned_evidence = "E4"')
    project.edit(ARTICLE, "It holds.", "It holds `web:knots.example/guide`.")
    assert [str(finding) for finding in findings(project)] == [
        "note  units/bowline/README.md: the article cites 1 source key(s), but the sources are not a numbered list, "
        "so the citations were not checked"
    ]


def test_without_the_marker_the_note_says_to_declare_it(consumer):
    (consumer / "tea/questions/00_basics/01_leaf/brief.md").write_text(NO_CLAIMS, encoding="utf-8")
    leaf = "tea/questions/00_basics/01_leaf/README.md"
    path = consumer / leaf
    path.write_text(path.read_text(encoding="utf-8") + "\nSource `web:knots.example/guide`.\n", encoding="utf-8")
    found = [
        str(finding)
        for finding in run.run(consumer, study.load(consumer / "study.toml")).findings
        if "numbered list" in finding.message
    ]
    assert found == [
        "note  tea/questions/00_basics/01_leaf/README.md: the article cites 1 source key(s), but the sources are "
        "not a numbered list, so the citations were not checked; declare markers.sources"
    ]


def test_scaffold_carries_the_sources_part_when_the_contract_has_the_alias(project):
    assert cli.main(["new", "units/tea", "--title", "Tea", "--root", str(project.root)]) == 0
    text = (project.root / "units/tea/README.md").read_text(encoding="utf-8")
    assert "## Sources" in text
    assert "$sources" not in text


def test_scaffold_without_the_alias_leaves_no_placeholder(consumer):
    assert cli.main(["new", "tea/questions/02_new/01_new", "--title", "x", "--root", str(consumer)]) == 0
    text = (consumer / "tea/questions/02_new/01_new/README.md").read_text(encoding="utf-8")
    assert "$sources" not in text
    assert "## Sources" not in text


@pytest.mark.parametrize(
    "stray", ["A ` stray backtick.\n\nSee [5].\n\nAnother ` one.", "```text\na ` in code\n```\n\nSee [5] ` here."]
)
def test_a_stray_backtick_hides_no_reference(project, stray):
    setup(project)
    project.edit(ARTICLE, "A line.", stray)
    assert "reference [5]" in "".join(errors(project))


def test_the_last_line_of_the_list_is_no_reference(project):
    setup(project, sources=SOURCES.rstrip("\n") + " See also [7].")
    assert (project.root / ARTICLE).read_text(encoding="utf-8").rstrip("\n").endswith("[7].")
    assert errors(project) == []


def test_a_claim_right_after_a_fence_with_a_blank_line_keeps_its_references(project):
    setup(project, cites="```text\na\n\nb\n```\nIt holds [1] and [2].")
    project.edit(BRIEF, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []
