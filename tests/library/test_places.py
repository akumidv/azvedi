from pathlib import Path

from azvedi.library import places


def test_folders_follow_xdg(tmp_path):
    environ = {"XDG_CONFIG_HOME": str(tmp_path / "c"), "XDG_CACHE_HOME": "relative"}
    assert places.config_file(environ) == tmp_path / "c" / "azvedi" / "library.toml"
    assert places.cache_folder(environ) == Path.home() / ".cache" / "azvedi"


def test_init_writes_the_default_command_and_keeps_an_existing_catalogue(tmp_path, library):
    library.config.unlink()
    (library.folder / "library.toml").write_text("schema = 1\n# mine\n", encoding="utf-8")
    code, output = library.run("init", str(library.folder))
    assert code == 0
    assert "kept" in output
    assert (library.folder / "library.toml").read_text(encoding="utf-8") == "schema = 1\n# mine\n"
    machine = places.load(library.config)
    assert machine == places.Machine(library.folder.resolve(), {}, places.BOOK_INFO)
    assert "{adapters}/book_info.py" in machine.book_info


def test_init_again_keeps_places(library, tmp_path):
    before = places.load(library.config)
    assert library.run("init", str(tmp_path / "second"))[0] == 0
    after = places.load(library.config)
    assert (after.places, after.book_info, after.catalogue) == (before.places, before.book_info, tmp_path / "second")


def test_place_needs_a_folder_and_a_plain_name(library, tmp_path):
    assert library.run("place", "a:b", str(tmp_path / "catalogue"))[0] == 2
    assert library.run("place", "new", str(tmp_path / "nowhere"))[0] == 2


def test_commands_need_init(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "empty"))
    from azvedi import cli

    assert cli.main(["library", "check"]) == 2
    assert "library init" in capsys.readouterr().err
