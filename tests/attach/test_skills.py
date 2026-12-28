import pytest

from azvedi import cli
from azvedi.attach import paths, skills

NAMES = ("azvedi-author", "azvedi-course", "azvedi-library", "azvedi-review", "azvedi-sources")
FOLDERS = (".claude/skills", ".agents/skills")
STUBS = [f"{folder}/{name}/SKILL.md" for folder in FOLDERS for name in NAMES]
STUB = ".agents/skills/azvedi-library/SKILL.md"
CONTRACT = 'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'


@pytest.fixture(autouse=True)
def _attached_before(project):
    project.add_block()  # `sync --check` reports a missing block; the stubs are what these tests are about


def configure(project, *providers):
    listed = ", ".join(f'"{provider}"' for provider in providers)
    project.write("study.toml", f"{CONTRACT}\n[attach]\nproviders = [{listed}]\n")


def sync(project, capsys, *options):
    code = cli.main(["sync", "--root", str(project.root), *options])
    printed = capsys.readouterr()
    return code, printed.out + printed.err


def stubs_of(project):
    return sorted(path.relative_to(project.root).as_posix() for path in project.root.rglob("SKILL.md"))


def test_sync_then_check_clean(project, capsys):
    code, printed = sync(project, capsys)
    assert code == 0, printed
    assert stubs_of(project) == sorted(STUBS)
    for name in NAMES:
        source = (paths.source_folder() / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = source.partition("\n---\n")[0]
        for folder in FOLDERS:
            stub = (project.root / folder / name / "SKILL.md").read_text(encoding="utf-8")
            assert stub.startswith(f"{frontmatter}\n---\n{skills.MARK}\n")
            assert f"`skills/{name}/SKILL.md`" in stub
            assert str(paths.source_folder()) not in stub
    # The default providers claude and agents, one stub of each skill.
    kept = 2 * len(NAMES) + 2  # the stubs, the block of AGENTS.md and the record
    assert sync(project, capsys, "--check") == (0, f"summary: checked {kept}, differing 0\n")
    assert sync(project, capsys) == (0, f"summary: written 0, removed 0, unchanged {kept}\n")


def test_drift_is_reported(project, capsys):
    sync(project, capsys)
    project.edit(STUB, "Source skill", "My skill")
    code, printed = sync(project, capsys, "--check")
    assert code == 1
    assert f"changed {STUB}" in printed
    assert "My skill" in (project.root / STUB).read_text(encoding="utf-8")
    assert sync(project, capsys)[0] == 0
    assert sync(project, capsys, "--check")[0] == 0


def test_foreign_file_refused(project, capsys):
    project.write(STUB, "---\nname: azvedi-library\n---\nmine\n")
    code, printed = sync(project, capsys)
    assert code == 2
    assert STUB in printed
    assert stubs_of(project) == [STUB]
    assert (project.root / STUB).read_text(encoding="utf-8").endswith("mine\n")
    code, printed = sync(project, capsys, "--check")
    assert code == 1
    assert f"foreign {STUB}" in printed


def test_stale_stub_removed(project, capsys):
    configure(project, "claude", "agents", "qwen")
    sync(project, capsys)
    old = f"---\nname: azvedi-old\n---\n{skills.MARK}\n"
    gone = project.write(".claude/skills/azvedi-old/SKILL.md", old)
    mine = project.write(".claude/skills/azvedi-mine/SKILL.md", "---\nname: azvedi-mine\n---\nmine\n")
    other = project.write(".claude/skills/other/SKILL.md", old)
    note = project.write(".qwen/skills/azvedi-review/notes.md", "keep me\n")
    configure(project, "claude")
    code, printed = sync(project, capsys, "--check")
    assert code == 1
    assert "stale   .claude/skills/azvedi-old/SKILL.md" in printed
    assert "stale   .qwen/skills/azvedi-review/SKILL.md" in printed
    assert gone.exists()
    code, printed = sync(project, capsys)
    assert code == 0, printed
    # The old stub in claude, plus the stubs of the two providers no longer declared.
    assert f"removed {1 + 2 * len(NAMES)}" in printed
    assert not gone.parent.exists()
    assert not (project.root / ".agents/skills/azvedi-library").exists()
    assert note.exists()
    assert mine.exists()
    assert other.exists()
    assert sync(project, capsys, "--check")[0] == 0


def test_no_provider_means_no_stubs(project, capsys):
    sync(project, capsys)
    configure(project)
    assert sync(project, capsys)[0] == 0
    assert stubs_of(project) == []


def test_linked_provider_folders_keep_the_declared_stub(project, capsys):
    configure(project, "claude")
    (project.root / ".claude/skills").mkdir(parents=True)
    (project.root / ".agents").mkdir()
    (project.root / ".agents/skills").symlink_to(project.root / ".claude/skills")
    assert sync(project, capsys)[0] == 0
    assert sync(project, capsys, "--check") == (0, f"summary: checked {len(NAMES) + 2}, differing 0\n")


def test_file_in_place_of_a_folder_is_foreign(project, capsys):
    project.write(".agents", "a file")
    code, printed = sync(project, capsys)
    assert code == 2, printed
    assert STUB in printed


@pytest.mark.parametrize("attach", ['providers = ["cursor"]', 'skills = [".claude/skills"]'])
def test_unknown_provider_or_old_key_is_refused(project, capsys, attach):
    project.write("study.toml", f"{CONTRACT}\n[attach]\n{attach}\n")
    code, printed = sync(project, capsys)
    assert code == 2
    assert "attach." in printed


def test_every_skill_is_well_formed():
    sources = sorted((paths.source_folder() / "skills").iterdir())
    assert tuple(source.name for source in sources) == NAMES
    for source in sources:
        text = (source / "SKILL.md").read_text(encoding="utf-8")
        assert text.startswith(f"---\nname: {source.name}\ndescription: ")
        assert "\n---\n" in text
        assert len(text.splitlines()) <= 45
