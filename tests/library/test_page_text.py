"""The standard `page_text` adapter, run as azvedi runs it."""

import json
import os
import subprocess
import sys
import zipfile

from azvedi.contract import study

COMMAND = (sys.executable, "-I", "{adapters}/page_text.py")


def pages(path, **environ):
    done = subprocess.run(
        [*study.adapter_command(COMMAND), str(path)],
        capture_output=True,
        text=True,
        check=False,
        env=os.environ | environ,
    )
    return done, [json.loads(line) for line in done.stdout.splitlines()]


def epub(path, *chapters):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("META-INF/container.xml", '<container><rootfile full-path="o/book.opf"/></container>')
        items = "".join(f'<item id="c{n}" href="c{n}.xhtml"/>' for n in range(len(chapters)))
        spine = "".join(f'<itemref idref="c{n}"/>' for n in reversed(range(len(chapters))))
        archive.writestr("o/book.opf", f"<package><manifest>{items}</manifest><spine>{spine}</spine></package>")
        for number, chapter in enumerate(chapters):
            archive.writestr(f"o/c{number}.xhtml", chapter)
    return path


def test_epub_parts_in_spine_order(tmp_path):
    declared = '<!DOCTYPE x [<!ENTITY boom "BOOM">]><p>Second &boom;</p><script>no()</script>'
    done, found = pages(epub(tmp_path / "a.epub", "<p>Last</p>", declared))
    assert done.returncode == 0, done.stderr
    assert [(row["page"], row["extractor"]) for row in found] == [(1, "epub"), (2, "epub")]
    assert "BOOM" not in found[0]["text"].replace("&boom;", "")
    assert "Second" in found[0]["text"]
    assert "no()" not in found[0]["text"]
    assert found[1]["text"] == "Last"


def test_epub_over_the_cap(tmp_path):
    done, _ = pages(epub(tmp_path / "big.epub", "a" * 50_000_001))
    assert done.returncode == 1
    assert "bytes of text when unpacked" in done.stderr


def test_fb2_top_level_sections(tmp_path):
    body = (
        "<FictionBook><description/><body><title><p>Book</p></title><section><p>One</p>"
        "<section><p>inside</p></section></section><section><p>Two</p></section></body>"
        "<binary>AAAA</binary></FictionBook>"
    )
    (tmp_path / "a.fb2").write_text(body, encoding="utf-8")
    done, found = pages(tmp_path / "a.fb2")
    assert done.returncode == 0, done.stderr
    assert [row["text"] for row in found] == ["Book One inside", "Two"]


def test_pdf_and_djvu_through_the_tools_on_path(tmp_path):
    for name in ("pdftotext", "djvutxt"):
        tool = tmp_path / name
        tool.write_text(f"#!{sys.executable}\nprint('first\\fsecond\\f\\fфинал\\f', end='')\n", encoding="utf-8")
        tool.chmod(0o755)
    for name, extractor in (("a.pdf", "pdftotext"), ("a.djvu", "djvutxt")):
        (tmp_path / name).write_bytes(b"x")
        done, found = pages(tmp_path / name, PATH=str(tmp_path))
        assert done.returncode == 0, done.stderr
        assert [(row["page"], row["text"]) for row in found] == [(1, "first"), (2, "second"), (3, ""), (4, "финал")]
        assert {row["extractor"] for row in found} == {extractor}


def test_no_reader(tmp_path):
    (tmp_path / "a.mobi").write_bytes(b"x")
    done, _ = pages(tmp_path / "a.mobi")
    assert done.returncode == 1
    assert "no text reader for .mobi" in done.stderr
