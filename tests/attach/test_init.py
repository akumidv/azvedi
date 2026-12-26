import tomllib

from azvedi import cli
from azvedi.contract import study


def init(folder, capsys, *options):
    code = cli.main(["init", "--root", str(folder), *options])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def test_init_creates_contract_once(tmp_path, capsys):
    new, old = tmp_path / "new", tmp_path / "old"
    new.mkdir()
    old.mkdir()
    code, printed = init(new, capsys)
    assert code == 0, printed
    assert printed.startswith("created study.toml\n")
    contract = study.load(new / "study.toml")
    assert (contract.goal, contract.language, contract.providers) == ("learn", "en", ("claude", "agents"))
    assert (new / ".claude/skills/azvedi-author/SKILL.md").is_file()
    assert cli.main(["new", "units/first", "--title", "First", "--root", str(new)]) == 0
    capsys.readouterr()

    text = b'# mine\r\nschema = 1\ngoal = { kind = "exam" }\nlanguage = { texts = "en" }\n'
    (old / "study.toml").write_bytes(text)
    code, printed = init(old, capsys, "--goal", "interview")
    assert code == 0, printed
    assert printed.startswith("kept study.toml\n")
    assert (old / "study.toml").read_bytes() == text
    assert (old / ".agents/skills/azvedi-review/SKILL.md").is_file()


def test_options_of_a_new_contract(tmp_path, capsys):
    code, printed = init(tmp_path, capsys, "--language", "ru", "--goal", "interview")
    assert code == 0, printed
    record = tomllib.loads((tmp_path / "study.toml").read_text(encoding="utf-8"))
    assert record["goal"] == {"kind": "interview"}
    assert record["language"] == {"texts": "ru"}
    assert "declare [markers]" in printed


def test_bad_option_writes_nothing(tmp_path, capsys):
    code, printed = init(tmp_path, capsys, "--goal", "fun")
    assert code == 2
    assert "goal.kind" in printed
    assert list(tmp_path.iterdir()) == []


def test_foreign_file_stops_before_the_contract(tmp_path, capsys):
    stub = tmp_path / ".claude/skills/azvedi-library/SKILL.md"
    stub.parent.mkdir(parents=True)
    stub.write_text("mine\n", encoding="utf-8")
    code, printed = init(tmp_path, capsys)
    assert code == 2, printed
    assert not (tmp_path / "study.toml").exists()
    assert not (tmp_path / ".agents").exists()
