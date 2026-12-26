"""`azvedi check` notes each engine that lacks a level or a model (R12.13); a note never fails the check."""

from azvedi import cli


def test_engine_without_level_or_model_is_a_note(project, capsys):
    command = '["python", "engine.py"]'
    project.write(
        "study.toml",
        'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
        f'[engines.lens]\nfamily = "y"\ncommand = {command}\n'
        '[engines.half]\nfamily = "z"\nlevel = "verifier"\ncommand = ["python", "e2"]\n'
        '[engines.full]\nfamily = "w"\nlevel = "worker"\nmodel = "m"\ncommand = ["python", "e3"]\n',
    )
    assert cli.main(["check", "--root", str(project.root)]) == 0  # a note does not fail the check
    printed = capsys.readouterr().out
    assert "note  study.toml: engine lens lacks level and model" in printed
    assert "note  study.toml: engine half lacks model" in printed
    assert "engine full" not in printed


def test_engines_with_level_and_model_get_no_note(project, capsys):
    command = '["python", "engine.py"]'
    project.write(
        "study.toml",
        'schema = 1\ngoal = { kind = "learn" }\nlanguage = { texts = "en" }\n'
        f'[engines.full]\nfamily = "w"\nlevel = "verifier"\nmodel = "m"\ncommand = {command}\n',
    )
    assert cli.main(["check", "--root", str(project.root)]) == 0
    printed = capsys.readouterr().out
    assert "engine" not in printed
