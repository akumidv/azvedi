import pytest

from azvedi.checks import links


@pytest.mark.parametrize(
    ("heading", "slug"),
    [
        ("Итог: цена — это `r = 0`", "итог-цена--это-r--0"),
        ("Dunder `__init__` и [ссылка](x.md)", "dunder-__init__-и-ссылка"),
        ("STRASSE Straße", "strasse-straße"),
    ],
)
def test_unicode_slugs(heading, slug):
    assert links.heading_slug(heading) == slug


def test_missing_anchor(tmp_path):
    page = tmp_path / "a.md"
    page.write_text(
        "# Тема\n# Тема\n[ok](#тема-1) [ok](b%20c.md#x) [ok](https://x.org/#y) `[code](no.md)`\n"
        "[bad](#нет)\n[bad](no.md) ![bad](no(1).png 'title')\n",
        encoding="utf-8",
    )
    (tmp_path / "b c.md").write_text('<a id="x"></a>\n', encoding="utf-8")
    assert [str(finding) for finding in links.broken_links(page, tmp_path)] == [
        "ERROR a.md:4: missing anchor: #нет",
        "ERROR a.md:5: missing link target: no.md",
        "ERROR a.md:5: missing link target: no(1).png",
    ]
