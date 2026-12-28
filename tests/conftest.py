import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
from course import Course

from azvedi.attach import agents
from azvedi.contract import study
from azvedi.library import catalogue, places
from azvedi.review import records

PARITY = Path(__file__).parent / "parity" / "fixture"

PLAN = """[plan]
schema = 1
outcome = "tie a bowline"
prerequisites = []
example = "a mooring line"
self_check = "tie it around a post"

[[plan.claim]]
id = "holds"
statement = "The knot holds under load."
kind = "definition"
outcome_required = true
planned_evidence = "E1"
section = "explanation"
"""

ARTICLE = """# Bowline

**Outcome:** tie a bowline.

**Status:** draft

**Prerequisites:** none

## 1. Explanation

It holds. <!-- azvedi:claim holds -->

## 2. Example (by hand)

A line.

## 3. Check yourself

Tie it.
"""


# A fake `page_text` adapter: a fake book is a JSON object whose `content` lists its pages.
PAGE_TEXT = """
import json, sys
with open(__file__ + ".log", "a", encoding="utf-8") as log:
    print(sys.argv[1], file=log)
with open(sys.argv[1], encoding="utf-8") as handle:
    book = json.load(handle)
if "broken" in book:
    sys.exit("the book is broken")
for number, words in enumerate(book["content"], 1):
    print(json.dumps({"page": number, "text": words, "extractor": "fake"}))
"""


class FakePageText:
    """The fake extractor in a folder: its command, and how many files it has read."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.adapter = folder / "fake_page_text.py"
        self.adapter.write_text(PAGE_TEXT, encoding="utf-8")
        self.command = (sys.executable, str(self.adapter))

    def read_count(self) -> int:
        log = self.adapter.with_name(self.adapter.name + ".log")
        return len(log.read_text(encoding="utf-8").splitlines()) if log.is_file() else 0


@pytest.fixture
def page_text(tmp_path: Path) -> FakePageText:
    return FakePageText(tmp_path / "extractor")


class Bookshelf:
    """A catalogue, one place and a machine file in a temporary folder, with a fake text extractor."""

    def __init__(self, root: Path) -> None:
        self.folder = root / "shelf" / "catalogue"
        self.place = root / "shelf" / "books"
        self.place.mkdir(parents=True)
        self.extractor = FakePageText(root / "shelf")
        self.environ = {"XDG_CONFIG_HOME": str(root / "config"), "XDG_CACHE_HOME": str(root / "cache")}
        self.works: dict[str, catalogue.Work] = {}
        self.files: list[catalogue.File] = []
        machine = places.Machine(self.folder, {"books": self.place}, page_text=self.extractor.command)
        places.save(machine, places.config_file(self.environ))
        self._save()

    def add(
        self,
        key: str,
        content: list[str],
        *,
        form: str = "pdf",
        state: str = "accepted",
        old_keys: tuple[str, ...] = (),
    ) -> Path:
        path = self.place / f"{key}.{form}"
        path.write_text(json.dumps({"key": key, "form": form, "content": content}), encoding="utf-8")
        data = path.read_bytes()
        self.works[key] = catalogue.Work(key, state, "book", key.title())
        at = (f"books:{path.name}",)
        sha256 = hashlib.sha256(data).hexdigest()
        self.files.append(catalogue.File(key, sha256, len(data), form, len(content), "ok", at, old_keys))
        self._save()
        return path

    def _save(self) -> None:
        catalogue.save(catalogue.build(self.works.values(), self.files, {}, {}), self.folder)


@pytest.fixture
def bookshelf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Bookshelf:
    shelf = Bookshelf(tmp_path)
    for name, value in shelf.environ.items():
        monkeypatch.setenv(name, value)
    return shelf


class Project:
    """A small English consumer in a temporary folder."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.write("study.toml", 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n')
        self.write("units/bowline/README.md", ARTICLE)
        self.write("units/bowline/README.toml", f"# {records.HEADING}\nschema = 1\n\n{PLAN}")

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def add_block(self) -> None:
        """Write an `AGENTS.md` holding the block of the contract as it stands, as an earlier `init` left it."""
        self.write("AGENTS.md", f"{agents.render(study.load(self.root / 'study.toml'))}\n")

    def edit(self, path: str, old: str, new: str) -> None:
        text = (self.root / path).read_text(encoding="utf-8")
        assert old in text
        self.write(path, text.replace(old, new))


@pytest.fixture
def project(tmp_path: Path) -> Project:
    return Project(tmp_path)


@pytest.fixture
def consumer(tmp_path: Path) -> Path:
    """The synthetic Russian consumer, as a writable copy."""
    root = shutil.copytree(PARITY / "tree", tmp_path / "consumer")
    shutil.copyfile(PARITY / "study.toml", root / "study.toml")
    return root


@pytest.fixture
def course(tmp_path: Path) -> Course:
    return Course(tmp_path)
