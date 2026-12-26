import json
import sys

import pytest

from azvedi import cli
from azvedi.library import catalogue, places

# A fake adapter: a fake book is a JSON object of metadata, so the test controls what is "read".
FAKE = """
import json, sys
for path in json.load(sys.stdin):
    try:
        with open(path, "rb") as handle:
            found = json.loads(handle.read())
    except ValueError:
        found = {}
    with open(__file__ + ".log", "a", encoding="utf-8") as log:
        print(path, file=log)
    print(json.dumps({"path": path, **found}))
"""


class Library:
    """A catalogue and two places in a temporary folder, with a fake adapter."""

    def __init__(self, root, capsys):
        self.root = root
        self.capsys = capsys
        self.folder = root / "catalogue"
        self.study = root / "study"
        self.disk = root / "disk"
        self.adapter = root / "fake_book_info.py"
        self.adapter.write_text(FAKE, encoding="utf-8")
        self.study.mkdir()
        self.disk.mkdir()
        self.config = root / "config" / "azvedi" / "library.toml"
        self.cache = root / "cache" / "azvedi"
        assert self.run("init", str(self.folder))[0] == 0
        assert self.run("place", "study", str(self.study))[0] == 0
        assert self.run("place", "disk", str(self.disk))[0] == 0
        self.use_adapter(sys.executable, str(self.adapter))

    def use_adapter(self, *command):
        machine = places.load(self.config)
        places.save(places.Machine(machine.catalogue, machine.places, command), self.config)

    def run(self, *args):
        self.capsys.readouterr()
        code = cli.main(["library", *args])
        output = self.capsys.readouterr()
        return code, output.out + output.err

    def book(self, path, **metadata):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        # The path makes the bytes of each fake book its own.
        target.write_text(json.dumps({"made_as": path, **metadata}), encoding="utf-8")
        return target

    def move(self, old, new):
        (self.root / new).parent.mkdir(parents=True, exist_ok=True)
        (self.root / old).rename(self.root / new)

    def update(self, *args):
        code, output = self.run("update", "--write", *args)
        assert code == 0, output
        return output

    def listed(self):
        return catalogue.load(self.folder)

    def edit(self, old, new):
        path = self.folder / "library.toml"
        text = path.read_text(encoding="utf-8")
        assert old in text
        path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """No test may touch the developer's own configuration or cache."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


@pytest.fixture
def library(tmp_path, capsys):
    return Library(tmp_path, capsys)
