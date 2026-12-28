from azvedi import cli
from azvedi.attach import skills

CONTRACT = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n\n[attach]\n'


def test_generated_wrappers_marked(project, capsys):
    project.write("study.toml", f'{CONTRACT}providers = ["claude", "agents"]\n')
    mine = project.write(".claude/skills/mine/SKILL.md", "---\nname: mine\n---\nhand-written\n")
    before = mine.read_bytes()
    assert cli.main(["sync", "--root", str(project.root)]) == 0
    capsys.readouterr()
    for folder in (".claude/skills", ".agents/skills"):
        stubs = sorted((project.root / folder).glob("azvedi-*/SKILL.md"))
        assert stubs
        for stub in stubs:
            assert stub.read_text(encoding="utf-8").partition("\n---\n")[2].startswith(f"{skills.MARK}\n")
    assert mine.read_bytes() == before
