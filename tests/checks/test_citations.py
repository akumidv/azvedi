import pytest

from azvedi import cli
from azvedi.checks import citations, run
from azvedi.contract import study

ARTICLE = "units/bowline/README.md"
PLAN = "units/bowline/README.toml"
SOURCES = """## Sources

1. Knot guide `web:knots.example/guide`.
2. Bowline paper `doi:10.1000/bow`.
"""
NO_CLAIMS = """schema = 1

[plan]
schema = 1
outcome = "x"
prerequisites = []
example = "y"
self_check = "z"
"""


def setup(project, sources=SOURCES, cites="It holds [1] and [2]."):
    """The bowline unit with a numbered sources list and text citing both entries.

    The claim is computed at E4: a kind that allows that evidence and needs no source.
    """
    project.edit(PLAN, 'kind = "definition"', 'kind = "computed"')
    project.edit(PLAN, 'planned_evidence = "E1"', 'planned_evidence = "E4"')
    project.edit(ARTICLE, "It holds.", cites)
    project.edit(ARTICLE, "Tie it.", "Tie it.\n\n" + sources.rstrip("\n"))


NOTES = ("will ask for local copies", "labelled as not read", "no link to the source")


def findings(project):
    """What `check` finds, without the notes the R43 and R44 tests read themselves: the copies note (R29.12),
    the labelled-entries note (R43.3) and the unlinked-entries note (R44.1)."""
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    return [finding for finding in found if not any(word in str(finding) for word in NOTES)]


def errors(project):
    return [str(finding) for finding in findings(project) if not finding.is_note]


def notes(project, words):
    """The notes of one `check` run whose message holds one of the words."""
    found = run.run(project.root, study.load(project.root / "study.toml")).findings
    return [str(finding) for finding in found if finding.is_note and any(word in finding.message for word in words)]


LABELLED = SOURCES.replace("2. Bowline paper `doi:10.1000/bow`.", "2. Not verified — Bowline paper `doi:10.1000/bow`.")


def rounds(project):
    """A `relist(sources, cites)` writing the fixture's plain article with a new citing line and sources list;
    capture it before `setup` touches the article, and call `setup` once for the plan."""
    plain = (project.root / ARTICLE).read_text(encoding="utf-8")

    def relist(sources=SOURCES, cites="It holds [1] and [2]."):
        project.write(
            ARTICLE, plain.replace("It holds.", cites).replace("Tie it.", "Tie it.\n\n" + sources.rstrip("\n"))
        )

    return relist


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
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["arxiv:9999.99999"]')
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: claim 'holds' names the source key `arxiv:9999.99999`, which is in no entry"
    ]


def test_a_claim_text_must_cite_its_entry(project):
    setup(project, cites="It holds [2].")
    project.edit(ARTICLE, "A line.", "A line [1].")
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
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
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []
    project.edit(
        ARTICLE, "It holds [1] and [2].\n\n<!-- azvedi:claim holds -->", "It holds [2].\n\n<!-- azvedi:claim holds -->"
    )
    project.edit(ARTICLE, "A line.", "A line [1].")
    assert "does not refer to it as [1]" in "".join(errors(project))


def test_several_markers_of_one_claim_join_their_blocks(project):
    setup(project, cites="It holds [2].")
    project.edit(ARTICLE, "A line.", "A line.\n\nThe guide [1]. <!-- azvedi:claim holds -->")
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []


def test_a_table_is_part_of_its_block(project):
    setup(project, cites="It holds.")
    project.edit(ARTICLE, "A line.", "A line [2].")
    project.edit(
        ARTICLE,
        "It holds. <!-- azvedi:claim holds -->",
        "| step | result <!-- azvedi:claim holds --> |\n| --- | --- |\n| tie | holds [1] |",
    )
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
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
        ("see [5]:", 5),
        ("The guide [5, p. 7]: a knot.", 5),
        ("\n\n[5, p. 7]: a knot.", 5),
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
        "[5](README.toml)",
        "[5][x]",
        "\n\n[5]: https://knots.example/guide",
        "\n\n   [5]: https://knots.example/guide",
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
    project.edit(PLAN, 'kind = "definition"', 'kind = "computed"')
    project.edit(PLAN, 'planned_evidence = "E1"', 'planned_evidence = "E4"')
    project.edit(ARTICLE, "It holds.", "It holds `web:knots.example/guide`.")
    assert [str(finding) for finding in findings(project)] == [
        "note  units/bowline/README.md: the article cites 1 source key(s), but the sources are not a numbered list, "
        "so the citations were not checked"
    ]


def test_without_the_marker_the_note_says_to_declare_it(consumer):
    (consumer / "tea/questions/00_basics/01_leaf/README.toml").write_text(NO_CLAIMS, encoding="utf-8")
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
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["web:knots.example/guide"]')
    assert errors(project) == []


def test_a_label_must_be_in_both_places(project):
    """R43.1: the reference and the entry carry the same label, and a labelled entry is never referred to with a
    page — a page means the source was read."""
    relist = rounds(project)
    setup(project)
    relist(SOURCES, "It holds [1] and [2, not verified].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: reference [2] carries the label 'not verified', but entry 2. does not: "
        "the text and the entry must carry the same one"
    ]
    relist(LABELLED, "It holds [1] and [2, p. 3].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: entry 2. is labelled 'not verified', but reference [2] gives the page "
        "'p. 3': a page means the source was read"
    ]
    relist(LABELLED, "It holds [1] and [2, not verified, p. 3].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: reference [2] gives the label and more than it: a page means the source "
        "was read, so drop the label or the page"
    ]
    relist(LABELLED, "It holds [1] and [2, indirect].")
    assert "carries the label 'indirect', but entry 2. carries 'not verified'" in "".join(errors(project))
    relist(LABELLED, "It holds [1] and [2, not verified].")
    assert errors(project) == []
    relist(LABELLED, "It holds [1] and [2].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:11: entry 2. is labelled 'not verified', but reference [2] does not say so: "
        "write [2, not verified]"
    ]


def test_a_title_that_starts_with_the_label_word_is_no_label(project):
    """R43.1: a mark follows a label; "Indirect inference" is a title and "indirect effects, p. 3" a place."""
    relist = rounds(project)
    setup(project)
    relist(
        SOURCES.replace("2. Bowline paper", "2. Indirect inference"), "It holds [1] and [2, indirect effects, p. 3]."
    )
    assert errors(project) == []
    assert notes(project, ("labelled as not read",)) == []
    relist(SOURCES.replace("2. Bowline paper", "2. **Indirect**: Bowline paper"), "It holds [1] and [2, indirect].")
    assert errors(project) == []


def test_the_source_that_quotes_an_indirect_one_keeps_its_own_standing(project):
    """R43.4: entry 2 names the source that quotes it, which entry 1 holds as read."""
    text = SOURCES.replace(
        "2. Bowline paper `doi:10.1000/bow`", "2. Indirect — `doi:10.1000/bow`, `web:knots.example/guide`"
    )
    contract = study.load(project.root / "study.toml")
    assert citations.labelled(text, contract) == {"doi:10.1000/bow"}
    assert citations.unlabelled(text, contract) == {"web:knots.example/guide"}


def test_a_required_claim_needs_a_source_that_was_read(project):
    """R43.2: a required claim whose only references carry a label fails naming the claim; one more reference to
    a source that was read lets it pass. Entry 1 is cited outside the claim's block, so the claim rests on the
    labelled entry 2 alone."""
    relist = rounds(project)
    setup(project)
    project.edit(PLAN, 'section = "explanation"', 'section = "explanation"\nsources = ["doi:10.1000/bow"]')
    relist(LABELLED, "A knot reference [1] stands apart.\n\nIt holds [2, not verified].")
    assert errors(project) == [
        "ERROR units/bowline/README.md:13: claim 'holds' rests on labelled sources only ([2]): a required claim "
        "needs one reference to a source that was read"
    ]
    relist(LABELLED, "A knot reference [1] stands apart.\n\nIt holds [1] and [2, not verified].")
    assert errors(project) == []
    relist(LABELLED, "It holds.")
    found = "".join(errors(project))
    assert "does not refer to it as [2]" in found  # R42.5, and R43.2 stays out of a claim with no reference
    assert "labelled sources only" not in found


def test_labelled_entries_are_one_note(project):
    """R43.3: one note per unit counts the labelled entries; an entry whose copy is recorded as read is named as
    ready to lose its label. With no access file there is nothing recorded, and the note counts only."""
    both = SOURCES.replace(
        "1. Knot guide `web:knots.example/guide`.", "1. Not verified — Knot guide `web:knots.example/guide`."
    ).replace("2. Bowline paper `doi:10.1000/bow`.", "2. Indirect — Bowline paper `doi:10.1000/bow`.")
    relist = rounds(project)
    setup(project)
    relist(both)
    assert notes(project, ("labelled as not read",)) == [
        "note  units/bowline/README.md: 2 source(s) labelled as not read: 1. `web:knots.example/guide`, "
        "2. `doi:10.1000/bow`"
    ]
    project.write("sources/access.json", '{"schema": 1, "sources": {"web:knots.example/guide": {"read": ["p. 1"]}}}')
    assert notes(project, ("labelled as not read",)) == [
        "note  units/bowline/README.md: 2 source(s) labelled as not read: 1. `web:knots.example/guide`, "
        "2. `doi:10.1000/bow`; `web:knots.example/guide` recorded as read, ready to lose the label"
    ]


def test_entries_without_a_link_are_one_note(project, bookshelf):
    """R44.1: one note names the entries without a link, with the address the key gives; a Markdown link and an
    autolink are links, and `lib:` and `wiki:` get no address."""
    bookshelf.add("knots", ["A knot."])  # a `lib:` key the catalogue knows, so `check` stays green
    relist = rounds(project)
    setup(project)
    relist(
        "## Sources\n\n"
        "1. [Knot guide](https://knots.example/guide) `web:knots.example/guide`.\n"
        "2. <https://bow.example/paper> `doi:10.1000/bow`.\n"
        "3. Bowline paper `doi:10.2000/bow`.\n"
        "4. Knot book `lib:knots`.\n",
        "It holds [1], [2], [3] and [4].",
    )
    assert errors(project) == []
    assert notes(project, ("no link to the source",)) == [
        "note  units/bowline/README.md: entries 3. `doi:10.2000/bow` https://doi.org/10.2000/bow, "
        "4. `lib:knots` have no link to the source: link the title to the address"
    ]


def test_an_address_in_a_code_span_is_no_link(project):
    """R44.1: an address in a code span is not a link."""
    relist = rounds(project)
    setup(project)
    relist("## Sources\n\n1. Knot guide `<https://knots.example/guide>` `web:knots.example/guide`.\n", "It holds [1].")
    assert notes(project, ("no link to the source",)) == [
        "note  units/bowline/README.md: entries 1. `web:knots.example/guide` https://knots.example/guide have no "
        "link to the source: link the title to the address"
    ]


def test_a_labelled_entry_without_a_link_is_noted_too(project):
    """R44.1: a labelled entry counts like any other."""
    relist = rounds(project)
    setup(project)
    relist(
        "## Sources\n\n"
        "1. [Knot guide](https://knots.example/guide) `web:knots.example/guide`.\n"
        "2. Not verified — Locked page `web:locked`.\n",
        "It holds [1] and [2, not verified].",
    )
    assert errors(project) == []
    assert notes(project, ("no link to the source",)) == [
        "note  units/bowline/README.md: entries 2. `web:locked` https://locked have no link to the source: "
        "link the title to the address"
    ]


def test_without_labels_the_citations_stay_as_they_were(project):
    """A language without a catalogue and no `[labels]` keeps no labels: no label rule applies, and copies are
    asked for as before."""
    relist = rounds(project)
    setup(project)
    project.write(
        "study.toml",
        'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "ru" }\n'
        'markers = { status = ["**Status:**"], outcome = ["**Outcome:**"], prerequisites = '
        '["**Prerequisites:**"], explanation = ["## Explanation"], example = ["## Example"], '
        '"self-check" = ["## Check yourself"], practice = ["## Practice"], sources = ["## Sources"] }\n',
    )
    relist(LABELLED, "It holds [1] and [2, not verified].")
    assert errors(project) == []
    assert notes(project, ("labelled as not read",)) == []
    assert notes(project, ("local copies",)) == [
        "note  units/bowline/README.md: a review will ask for local copies of web:knots.example/guide, "
        "doi:10.1000/bow: sources/manifest.json has none"
    ]
