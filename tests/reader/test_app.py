"""The web application: what each address answers."""

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from azvedi.contract import study
from azvedi.reader import app, chart

ARTICLE = "units/bowline/README.md"


def client(root: Path, hosts: tuple[str, ...] = ()) -> TestClient:
    contract = study.load(root / study.FILE_NAME)
    return TestClient(app.create(root, contract, hosts), base_url="http://127.0.0.1")


def doc(reader: TestClient, path: str) -> dict:
    reply = reader.get("/api/doc", params={"path": path})
    assert reply.status_code == 200, reply.text
    return reply.json()


def snapshot(root: Path) -> dict[str, tuple[bool, bytes]]:
    return {
        path.relative_to(root).as_posix(): (path.is_symlink(), path.read_bytes() if path.is_file() else b"")
        for path in root.rglob("*")
    }


def test_the_tree(knots: Path, tea: Path):
    (folder,) = client(knots).get("/api/tree").json()
    assert (folder["kind"], folder["title"], folder["article"]) == ("folder", "units", "")
    assert [(node["title"], node["article"]) for node in folder["children"]] == [
        ("Bowline", ARTICLE),
        ("Hitch", "units/hitch/README.md"),
    ]
    theme = client(tea).get("/api/tree").json()
    assert [node["title"] for node in theme[0]["children"]] == ["01_hot", "Холодная заварка"]


def test_the_crumbs_begin_with_the_folder_and_its_page_lists_its_units(knots: Path):
    reader = client(knots)
    assert doc(reader, ARTICLE)["above"] == [{"id": "units", "article": "", "title": "units"}]
    (knots / "units/README.md").write_text("# Knots\n", encoding="utf-8")
    folder = {"id": "units", "article": "units/README.md", "title": "Knots"}
    assert doc(reader, ARTICLE)["above"] == [folder]
    page = doc(reader, "units/README.md")
    assert (page["unit"], page["above"]) == (folder, [])
    assert [entry["title"] for entry in page["below"]] == ["Bowline", "Hitch"]


def test_an_article_is_rendered_and_its_links_lead_into_the_reader(knots: Path):
    page = doc(client(knots), ARTICLE)
    body = page["body"]
    assert "<table>" in body and "<td>fixed</td>" in body
    assert '<div class="highlight">' in body
    assert "<code>T = m * g</code>" in body
    assert '<div class="mermaid">graph LR\n    rope --&gt; loop</div>' in body
    assert 'href="/doc/units/hitch/README.md"' in body
    assert 'href="/raw/units/bowline/charts/loop.svg"' in body
    assert 'src="/raw/units/bowline/charts/loop.svg"' in body
    assert 'href="/doc/units/bowline/charts/load.html"' in body
    assert 'href="/doc/units/bowline/tie.py"' in body
    assert 'href="#why-it-holds-2-ends"' in body and 'id="why-it-holds-2-ends"' in body
    assert "why-it-holds-2-ends" in page["contents"]
    assert page["unit"] == {"id": "units/bowline", "article": ARTICLE, "title": "Bowline"}


def test_anchors_follow_the_rule_of_check(knots: Path):
    (knots / "notes.md").write_text("# Ёлка — и `ель`\n\n## Twice\n\n## Twice\n", encoding="utf-8")
    body = doc(client(knots), "notes.md")["body"]
    assert re.findall(r'id="([^"]+)"', body) == ["ёлка--и-ель", "twice", "twice-1"]


def test_the_solution_is_named_apart_and_not_quoted(knots: Path):
    page = doc(client(knots), ARTICLE)
    assert [entry["path"] for entry in page["answers"]] == ["units/bowline/solution.md"]
    assert "units/bowline/solution.md" not in [entry["path"] for entry in page["companions"]]
    assert "rabbit" not in json.dumps(page)
    assert "rabbit" in doc(client(knots), "units/bowline/solution.md")["body"]


def test_code_data_and_files_without_a_text(knots: Path):
    reader = client(knots)
    code = doc(reader, "units/bowline/tie.py")
    assert (code["kind"], code["lines"]) == ("code", 2)
    assert 'class="highlighttable"' in code["body"]
    assert code["unit"]["article"] == ARTICLE
    assert doc(reader, "units/bowline/table.csv")["kind"] == "data"
    for name, kind in (("charts/load.html", "chart"), ("charts/loop.png", "picture"), ("book.pdf", "pdf")):
        page = doc(reader, f"units/bowline/{name}")
        assert page["kind"] == kind and "body" not in page
    assert doc(reader, "notes.md")["unit"] is None


def test_a_long_file_is_cut(knots: Path):
    (knots / "units/bowline/long.txt").write_text("x" * 600_000, encoding="utf-8")
    assert doc(client(knots), "units/bowline/long.txt")["truncated"] is True


@pytest.mark.parametrize(
    "path",
    [
        "..%2Foutside.md",
        "%2E%2E/outside.md",
        "units/%2e%2e/%2e%2e/outside.md",
        "%2Fetc%2Fpasswd",
        ".git/notes.md",
        "units/bowline/.env",
        "units/bowline/away.md",
        "units/bowline/env.md",
        "units/bowline/copy.md",
        "units/bowline/tool.bin",
        "settings.json",
        "units/bowline/missing.md",
        "units/bowline",
    ],
)
def test_every_refusal_reads_the_same(knots: Path, path: str):
    reader = client(knots)
    for reply in (reader.get(f"/raw/{path}"), reader.get(f"/api/doc?path={path}")):
        assert reply.status_code == 404
        assert "SECRET" not in reply.text and str(knots.parent) not in reply.text
        if reply.request.url.path == "/api/doc":
            assert reply.json() == {"detail": "not found"}


def test_a_chart_is_isolated_in_a_frame_and_on_its_own(knots: Path):
    reader = client(knots)
    for query in ("", "?embed=1"):
        reply = reader.get(f"/raw/units/bowline/charts/load.html{query}")
        assert reply.headers["content-security-policy"] == "sandbox allow-scripts"
        assert reply.headers["content-type"].startswith("text/html")
    picture = reader.get("/raw/units/bowline/charts/loop.svg")
    assert picture.headers["content-security-policy"] == "sandbox"
    assert picture.headers["content-type"] == "image/svg+xml"


def test_source_is_never_served_as_a_script_or_a_page(knots: Path):
    reader = client(knots)
    (knots / "units/bowline/evil.js").write_text("alert(1)", encoding="utf-8")
    for name in ("evil.js", "README.md", "table.csv"):
        reply = reader.get(f"/raw/units/bowline/{name}")
        assert reply.headers["content-type"] == "text/plain; charset=utf-8"
        assert reply.headers["x-content-type-options"] == "nosniff"


def test_a_page_runs_only_the_readers_scripts(knots: Path):
    reader = client(knots)
    for address in ("/", f"/doc/{ARTICLE}", f"/api/doc?path={ARTICLE}"):
        policy = reader.get(address).headers["content-security-policy"]
        assert "script-src 'self';" in policy
        assert "default-src 'self'" in policy and "object-src 'none'" in policy
        assert "base-uri 'none'" in policy and "frame-ancestors 'self'" in policy
        assert "unsafe-eval" not in policy
    shell = reader.get("/").text
    assert re.findall(r"<script[^>]*>[^<]*</script>", shell) == [
        '<script src="/static/document.js"></script>',
        '<script src="/static/app.js"></script>',
    ]
    assert "securityLevel: 'strict'" in (chart.STATIC / "document.js").read_text(encoding="utf-8")


def test_security_headers_are_everywhere(knots: Path):
    reader = client(knots)
    for address in ("/", "/api/tree", "/static/app.js", "/raw/units/bowline/charts/load.html", "/raw/missing.md"):
        headers = reader.get(address).headers
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.1:8000", "localhost:8000", "[::1]:8000", "LOCALHOST"])
def test_loopback_names_are_answered(knots: Path, host: str):
    assert client(knots).get("/api/tree", headers={"host": host}).status_code == 200


@pytest.mark.parametrize(
    "host", ["example.org", "example.org:8000", "127.0.0.1.example.org", "a@localhost", "[::1]x", ""]
)
def test_a_foreign_host_is_refused(knots: Path, host: str):
    reply = client(knots).get("/api/tree", headers={"host": host})
    assert reply.status_code == 400
    assert "Bowline" not in reply.text


def test_an_allowed_host_is_answered(knots: Path):
    reader = client(knots, ("study.lan",))
    assert reader.get("/api/tree", headers={"host": "study.lan:8000"}).status_code == 200
    assert reader.get("/api/tree", headers={"host": "other.lan"}).status_code == 400


def test_the_network_is_not_needed_for_a_shipped_plotly(knots: Path):
    reader = client(knots)
    page = reader.get("/raw/units/bowline/charts/load.html").text
    assert 'src="/static/vendor/plotly-4.1.1.min.js"' in page
    assert "integrity" not in page
    assert 'src="https://cdn.plot.ly/plotly-1.0.0.min.js"' in page
    for name in ("plotly-4.1.1.min.js", "mermaid.min.js"):
        reply = reader.head(f"/static/vendor/{name}")
        assert reply.status_code == 200
        assert "javascript" in reply.headers["content-type"]


@pytest.mark.parametrize(("language", "expected"), [("en", "Contents"), ("ru", "Содержание"), ("de", "Contents")])
def test_the_pages_own_words_come_from_the_catalogue(knots: Path, language: str, expected: str):
    text = f'schema = 1\ngoal = {{ kind = "learn" }}\nlanguage = {{ texts = "{language}" }}\n'
    (knots / "study.toml").write_text(text, encoding="utf-8")
    reply = client(knots).get("/api/words").json()
    assert (reply["language"], reply["words"]["contents"]) == (language, expected)


def test_the_page_holds_no_words_of_its_own_and_asks_for_those_it_shows():
    script = "".join((chart.STATIC / name).read_text(encoding="utf-8") for name in ("app.js", "document.js"))
    words = study.catalogue("en")["reader"]
    asked = set(re.findall(r"word\('(\w+)'", script)) - {"menu_"}
    assert asked <= words.keys()
    for name in ("app.js", "document.js", "index.html"):
        text = (chart.STATIC / name).read_text(encoding="utf-8")
        assert not re.search("[а-яА-Я]", text)


def test_every_address_leaves_the_project_as_it_was(knots: Path):
    reader = client(knots)
    before = snapshot(knots)
    addresses = [
        "/",
        f"/doc/{ARTICLE}",
        "/api/words",
        "/api/tree",
        "/assets/pygments.css",
        "/favicon.ico",
        "/static/style.css",
    ]
    for path in before:
        addresses += [f"/api/doc?path={path}", f"/raw/{path}"]
    for address in addresses:
        assert reader.get(address).status_code in (200, 204, 404), address
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            reply = reader.request(method, address)
            assert (reply.status_code, reply.headers["allow"]) == (405, "GET, HEAD")
    assert snapshot(knots) == before


def test_head_is_answered_where_get_is(knots: Path):
    reader = client(knots)
    for address in ("/", "/api/tree", f"/api/doc?path={ARTICLE}", f"/raw/{ARTICLE}"):
        assert reader.head(address).status_code == 200


def test_an_edit_shows_on_the_next_request(knots: Path):
    reader = client(knots)
    reader.get("/api/tree")
    (knots / ARTICLE).write_text("# Renamed\n", encoding="utf-8")
    assert reader.get("/api/tree").json()[0]["children"][0]["title"] == "Renamed"
