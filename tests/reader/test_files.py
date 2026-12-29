"""The path guard and the chart preparation; no extra is needed."""

from pathlib import Path

import pytest

from azvedi.reader import chart, files


def folders(root: Path) -> set[Path]:
    return {(root / "units/bowline").resolve()}


@pytest.mark.parametrize(
    "asked",
    [
        "",
        ".",
        "..",
        "../outside.md",
        "units/../../outside.md",
        "units/../units/hitch/README.md",
        "units/./hitch/README.md",
        "/etc/passwd",
        "units//hitch/README.md",
        "units\\hitch\\README.md",
        "units/hitch/README.md\x00",
        ".git/notes.md",
        "units/bowline/.env",
        "units/bowline/away.md",
        "units/bowline/env.md",
        "units/bowline/copy.md",
        "units/bowline/tool.bin",
        "units/bowline/missing.md",
        "units/bowline",
        "settings.json",
        "study.toml",
        "a" * 5000 + ".md",
    ],
)
def test_refused(knots: Path, asked: str):
    with pytest.raises(files.RefusedError):
        files.served(asked, knots.resolve(), folders(knots))


@pytest.mark.parametrize(
    ("asked", "kind"),
    [
        ("notes.md", "markdown"),
        ("units/bowline/charts/loop.png", "picture"),
        ("units/bowline/charts/load.html", "chart"),
        ("units/bowline/book.pdf", "pdf"),
        ("units/bowline/tie.py", "code"),
        ("units/bowline/table.csv", "data"),
    ],
)
def test_served_kinds(knots: Path, asked: str, kind: str):
    assert files.served(asked, knots.resolve(), folders(knots)).kind == kind


def test_a_link_inside_the_project_is_followed(knots: Path):
    (knots / "units/hitch/again.md").symlink_to(knots / "notes.md")
    assert files.served("units/hitch/again.md", knots.resolve(), ()).path == (knots / "notes.md").resolve()


def test_a_loop_of_links_is_refused(knots: Path):
    (knots / "loop.md").symlink_to(knots / "loop.md")
    with pytest.raises(files.RefusedError):
        files.served("loop.md", knots.resolve(), ())


def test_a_shipped_plotly_is_the_readers_own_file():
    page = b'<script src="https://cdn.plot.ly/plotly-4.1.1.min.js" integrity="sha256-x" crossorigin></script>'
    assert chart.prepare(page, embed=False) == b'<script src="/static/vendor/plotly-4.1.1.min.js"></script>'
    other = b'<script src="https://cdn.plot.ly/plotly-1.0.0.min.js" integrity="sha256-x"></script>'
    assert chart.prepare(other, embed=False) == other


def test_the_height_report_is_added_for_a_frame_only():
    page = b"<html><body><p>x</p></BODY></html>"
    assert chart.prepare(page, embed=False) == page
    framed = chart.prepare(page, embed=True)
    assert framed.index(b"azvedi-embed") < framed.index(b"</BODY>")
    assert chart.prepare(b"<p>x</p>", embed=True).endswith(b"</script>\n")


def test_the_vendored_bundles_and_their_licences_are_shipped():
    vendor = chart.STATIC / "vendor"
    assert (vendor / "plotly-4.1.1.min.js").stat().st_size > 1_000_000
    assert (vendor / "mermaid.min.js").stat().st_size > 1_000_000
    for name in ("LICENSE.plotly", "LICENSE.mermaid"):
        assert "Permission is hereby granted" in (vendor / name).read_text(encoding="utf-8")
