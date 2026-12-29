"""The tree, the files of a unit and the links; no extra is needed."""

from pathlib import Path

from azvedi.contract import study, units
from azvedi.reader import links, tree


def scan(root: Path) -> tree.Project:
    return tree.scan(root, study.load(root / study.FILE_NAME))


def flat(nodes: list[tree.Node], parent: str = "") -> list[tuple[str, str, str]]:
    found = []
    for node in nodes:
        found.append((parent, node.id, node.title))
        found += flat(node.children, node.id)
    return found


def unit(project: tree.Project, name: str) -> units.Unit:
    return next(found for found in project.found if found.id == name)


def test_the_tree_is_the_units_discovery_finds_by_parent(knots: Path, tea: Path):
    assert flat(tree.nodes(scan(knots))) == [
        ("", "units", "units"),
        ("units", "units/bowline", "Bowline"),
        ("units", "units/hitch", "Hitch"),
    ]
    assert flat(tree.nodes(scan(tea))) == [
        ("", "green", "Зелёный чай"),
        ("green", "green/brews/01_hot", "01_hot"),
        ("green", "green/brews/02_cold", "Холодная заварка"),
    ]


def test_the_order_is_that_of_discovery(tea: Path):
    contract = study.load(tea / study.FILE_NAME)
    assert [name for _, name, _ in flat(tree.nodes(scan(tea)))] == [u.id for u in units.discover(tea, contract)]


def test_a_unit_whose_article_leaves_the_project_is_not_read(knots: Path):
    folder = knots / "units/gone"
    folder.mkdir()
    (folder / "README.md").symlink_to(knots.parent / "outside.md")
    assert [name for _, name, _ in flat(tree.nodes(scan(knots)))] == ["units", "units/bowline", "units/hitch"]


def test_units_with_no_unit_above_them_hang_below_one_entry_of_their_top_folder(tea: Path):
    for path, text in (
        ("black/brews/01_red/README.md", "# Red\n"),
        ("black/brews/02_dark/README.md", "# Dark\n"),
        ("white/brews/01_bud/README.md", "# Bud\n"),
        ("white/README.md", "# White tea\n"),
    ):
        (tea / path).parent.mkdir(parents=True, exist_ok=True)
        (tea / path).write_text(text, encoding="utf-8")
    found = tree.nodes(scan(tea))
    assert [(node.kind, node.title, node.article) for node in found] == [
        ("folder", "black", ""),
        ("theme", "Зелёный чай", "green/SUMMARY.md"),
        ("folder", "White tea", "white/README.md"),
    ]
    assert [node.id for node in found[0].children] == ["black/brews/01_red", "black/brews/02_dark"]


def test_a_unit_in_a_top_folder_needs_no_folder_entry(knots: Path):
    (knots / "study.toml").write_text(
        'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
        '[[units]]\nkind = "unit"\narticles = ["README.md", "*/README.md", "units/*/README.md"]\n',
        encoding="utf-8",
    )
    (knots / "README.md").write_text("# Root\n", encoding="utf-8")
    (knots / "units/README.md").write_text("# Knots\n", encoding="utf-8")
    assert [(node.kind, node.title) for node in tree.nodes(scan(knots))] == [("unit", "Root"), ("unit", "Knots")]


def test_a_folder_page_goes_through_the_guard(knots: Path):
    (knots / "units/README.md").symlink_to(knots.parent / "outside.md")
    (folder,) = tree.nodes(scan(knots))
    assert (folder.title, folder.article) == ("units", "")


def test_answers_are_apart_by_the_patterns_of_the_contract(knots: Path, tea: Path):
    project = scan(knots)
    companions, answers = tree.companions(unit(project, "units/bowline"), project)
    assert [entry.name for entry in answers] == ["solution.md"]
    # no hidden file, no unlisted kind and no link that leads to what is not shown
    assert [entry.name for entry in companions] == [
        "book.pdf",
        "charts/load.html",
        "charts/loop.png",
        "charts/loop.svg",
        "table.csv",
        "tie.py",
    ]
    project = scan(tea)
    companions, answers = tree.companions(unit(project, "green/brews/01_hot"), project)
    assert [entry.name for entry in answers] == ["answers/first.md"]
    assert [entry.name for entry in companions] == ["solution.py"]


def test_links_lead_to_their_places_in_the_reader(knots: Path):
    project = scan(knots)

    def rewritten(html: str) -> str:
        return links.rewrite(html, "units/bowline", project)

    assert rewritten('<a href="../hitch/README.md#top">') == '<a href="/doc/units/hitch/README.md#top">'
    assert rewritten('<a href="../hitch/">') == '<a href="/doc/units/hitch/README.md">'
    assert rewritten("<a href='charts/load.html'>") == '<a href="/doc/units/bowline/charts/load.html">'
    assert rewritten('<a href="charts/loop.svg">') == '<a href="/raw/units/bowline/charts/loop.svg">'
    assert rewritten('<img src="charts/loop.png">') == '<img src="/raw/units/bowline/charts/loop.png">'
    assert rewritten('<iframe src="charts/load.html">') == '<iframe src="/raw/units/bowline/charts/load.html">'
    for untouched in (
        '<a href="#here">',
        '<a href="https://example.org/a.md">',
        '<a href="away.md">',
        '<a href="env.md">',
        '<a href="../../../outside.md">',
        '<a href="missing.md">',
        '<code>href="../hitch/README.md"</code>',
    ):
        assert rewritten(untouched) == untouched
