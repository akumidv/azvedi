import unicodedata

import pytest

from azvedi.contract import study, units
from azvedi.status import canonical, digest

GOLDEN = {
    "tea": "f842aea961262a23cd9565ee944982bc5e22342ea3acfe83cdba7af339e84be3",
    "tea/questions/00_basics": "b55f7f87ab0c93e0dfdd16a6b4ec8242b16415e9cdbb2260ebd3045532a8ced1",
    "tea/questions/00_basics/01_leaf": "9216d4c3c49eabc2fd9a76866d35d0a215bb91b36564b88985c7aff85a422a82",
    "tea/questions/00_basics/02_вода": "a6cb023911f697f11a6fe2fceaa13eef104fe64a88eb4dd2b7f53805d78ad068",
}


def digest_of(root, unit_id="units/bowline"):
    contract = study.load(root / "study.toml")
    found = units.discover(root, contract)
    unit = next(unit for unit in found if unit.id == unit_id)
    return digest.digest(unit, found, digest.basis(unit.kind, contract))


def digest_with(project, text):
    project.write("units/bowline/README.md", text)
    return digest_of(project.root)


def test_golden_digests(consumer):
    unit = "tea/questions/00_basics/02_вода"
    (consumer / unit / "схема.png").write_bytes(b"\x89PNG\r\n\x00\xff")
    assert {name: digest_of(consumer, name) for name in GOLDEN} == GOLDEN


def test_rewrap_neutral(project):
    long = "- one two\n  three four\n\n> five six\n> seven\n\ntext and\nmore   text\n"
    assert digest_with(project, long) == digest_with(
        project, "- one two three\n  four\n\n\n> five six seven\n\ntext\nand more text\n\n"
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("# Title\ntext\n", "Title\ntext\n"),
        ("a\n===\n", "a ===\n"),
        ("a\n\nb\n", "a\nb\n"),
        ("- a\n- b\n", "- a - b\n"),
        ("- a\n  - b\n", "- a\n- b\n"),
        ("- # a\nb\n", "- # a b\n"),
        ("a | b\n--- | ---\n1 | 2\n3 | 4\n", "a | b\n--- | ---\n1 | 2 3 | 4\n"),
        ("| a |\n|---|\nb\nc\n", "| a |\n|---|\nb c\n"),
        ("text\n\n    code  x\n", "text\n\n    code x\n"),
        ("```\na\nb\n```\n", "```\na b\n```\n"),
        ("- ```\n  a  b\n  ```\n", "- ```\n  a b\n  ```\n"),
        ("<pre>\na\n\nb  c\n</pre>\n", "<pre>\na\n\nb c\n</pre>\n"),
        ("---\na: 1\nb: 2\n---\n", "---\na: 1 b: 2\n---\n"),
        ("> a\n\nb\n", "> a\n> b\n"),
    ],
)
def test_structure_is_significant(project, before, after):
    assert digest_with(project, before) != digest_with(project, after)


def test_heading_demotion_changes_digest(project):
    before = digest_of(project.root)
    project.edit("units/bowline/README.md", "## 1. Explanation", "1. Explanation")
    assert digest_of(project.root) != before


@pytest.mark.parametrize(("before", "after"), [("if a:\n    b\n", "if a:\n  b\n"), ("x = 1\n", "x = 1  \n")])
def test_code_is_significant(project, before, after):
    project.write("units/bowline/knot.py", before)
    first = digest_of(project.root)
    project.write("units/bowline/knot.py", after)
    assert digest_of(project.root) != first


def test_status_line_language_neutral(project):
    before = digest_of(project.root)
    project.edit("units/bowline/README.md", "**Status:** draft", "**Status:** черновик")
    assert digest_of(project.root) == before
    project.edit("units/bowline/README.md", "**Status:** черновик", "Status: draft")
    assert digest_of(project.root) != before


def test_hard_break_canonical_marker(project):
    spaces, backslash, plain = (digest_with(project, f"a{mark}\nb\n") for mark in ("  ", "\\", ""))
    assert spaces == backslash != plain


def test_inline_code_whitespace_kept(project):
    base = digest_with(project, "take `a  b`  now\n")
    assert digest_with(project, "take `a b`  now\n") != base
    assert digest_with(project, "take `a  b` now\n") == base


def test_line_ends_bom_and_unicode_form_are_neutral(project):
    base = digest_with(project, "# й\n\ntext\n")
    article = project.root / "units/bowline/README.md"
    article.write_bytes(b"\xef\xbb\xbf" + unicodedata.normalize("NFD", "# й\r\n\r\ntext\r\n").encode())
    assert digest_of(project.root) == base


def test_new_companion_changes_digest(project):
    base = digest_of(project.root)
    project.write("units/bowline/__pycache__/knot.pyc", "x")
    project.write("units/bowline/.cache/x", "x")
    assert digest_of(project.root) == base
    project.write("units/bowline/charts/a.png", "x")
    assert digest_of(project.root) != base
    project.edit(
        "study.toml",
        "schema = 1\n",
        'schema = 1\nunits = [{ kind = "unit", articles = ["units/**/README.md"], '
        'digest_exclude = [".*", "__pycache__", "charts/*.png"] }]\n',
    )
    assert digest_of(project.root) == base


def test_review_file_is_not_covered(project):
    """R41.3 + R41.13: the data file is never covered; the [plan] values are one more entry, [review] counts for
    nothing; every other .toml stays covered."""
    base = digest_of(project.root)  # the fixture's plan stands in the data file
    text = (project.root / "units/bowline/README.toml").read_text(encoding="utf-8")
    project.write("units/bowline/README.toml", text + '\n[review]\nrun = "x"\n')
    assert digest_of(project.root) == base
    project.write("units/bowline/knot.toml", "a = 1\n")
    assert digest_of(project.root) != base


def test_digest_takes_the_values_of_the_plan(project):
    """R41.13: the digest takes the values of [plan]; its comments, layout and key order do not count."""
    base = digest_of(project.root)
    path = project.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    project.write(
        "units/bowline/README.toml",
        text.replace('outcome = "tie a bowline"', '# from memory\noutcome = "tie a bowline"  # as written'),
    )
    assert digest_of(project.root) == base  # a comment changes no value
    project.write(
        "units/bowline/README.toml",
        text.replace('outcome = "tie a bowline"', 'outcome = "haul a bowline"'),
    )
    assert digest_of(project.root) != base  # a changed value reopens the unit


def test_a_date_in_the_plan_does_not_stop_the_digest(project):
    """R41.13: `check` names the wrong value; `status` still gives an answer."""
    path = project.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    base = digest_of(project.root)
    path.write_text(text.replace("[plan]\n", "[plan]\nmade = 2020-01-01\n", 1), encoding="utf-8")
    assert digest_of(project.root) != base


def test_a_unit_without_a_plan_keeps_its_digest(project):
    """R41.13: a unit without [plan] keeps its digest — no entry stands, and comments and [review] change nothing."""
    project.write("units/bowline/README.toml", "# no plan\nschema = 1\n")
    base = digest_of(project.root)
    path = project.root / "units/bowline/README.toml"
    text = path.read_text(encoding="utf-8")
    project.write("units/bowline/README.toml", text + '\n# a comment\n\n[review]\nrun = "x"\n')
    assert digest_of(project.root) == base


def test_generated_block_is_neutral(project):
    text = "# A\n\n<!-- azvedi:generated -->\n| {} |\n<!-- /azvedi:generated -->\n\nend\n"
    assert digest_with(project, text.format(1)) == digest_with(project, text.format(2))
    unclosed = text.replace("<!-- /azvedi:generated -->\n", "")
    assert digest_with(project, unclosed.format(1)) != digest_with(project, unclosed.format(2))


def test_section_digest_excludes_descendant_units(consumer):
    section, child = "tea/questions/00_basics", "tea/questions/00_basics/01_leaf"
    before = digest_of(consumer, section), digest_of(consumer, child)
    article = consumer / child / "README.md"
    article.write_text(article.read_text(encoding="utf-8") + "\nЕщё.\n", encoding="utf-8")
    assert digest_of(consumer, section) == before[0]
    assert digest_of(consumer, child) != before[1]


def test_move_keeps_digest(project):
    before = digest_of(project.root)
    (project.root / "units/bowline").rename(project.root / "units/loop")
    assert digest_of(project.root, "units/loop") == before


def test_basis_follows_the_contract_keys():
    raw = {"schema": 1, "goal": {"kind": "learn"}, "language": {"texts": "en"}}
    base = digest.basis("unit", study.parse(raw)).id
    assert digest.basis("unit", study.parse({**raw, "goal": {"kind": "exam"}})).id == base
    assert digest.basis("unit", study.parse({**raw, "markers": {"status": ["State:"]}})).id != base


def test_canonical_text_is_stable():
    text = "# A  b\n\n- one\n  two  \n  three\n\n> q\n> r\n\n| a |  b |\n|---|---|\n"
    assert canonical.markdown(canonical.markdown(text)) == canonical.markdown(text)
