from azvedi.contract import markers

ALIASES = {
    "prerequisites": ["**Prerequisites:**", "**Пререквизиты:**"],
    "explanation": ["## Идея"],
    "practice": ["## Задачи"],
    "self-check": ["## Задачи для самопроверки"],
}


def found(text):
    return [(part.marker, part.line, part.is_empty) for part in markers.parts(text, ALIASES)]


def test_marker_aliases_equivalent():
    assert found("**Prerequisites:** a")[0][0] == found("**пререквизиты:** a")[0][0] == "prerequisites"


def test_alias_collision_fails():
    assert markers.collisions({"example": ["## Код"], "practice": ["## КОД"]}) == [
        "markers.example and markers.practice share the alias '## КОД'"
    ]


def test_longest_alias_wins_and_word_boundary_holds():
    assert found("## Задачи для самопроверки\nx\n## Задачи (две)\nx\n## Задачища\nx") == [
        ("self-check", 1, False),
        ("practice", 3, False),
    ]


def test_code_fence_holds_no_marker():
    assert found("````text\n```\n## Идея\n````\n") == []


def test_heading_part_ends_at_the_next_heading_of_its_level():
    assert found("## 2.1 Идея\n### Деталь\nтекст\n") == [("explanation", 1, False)]
    assert found("## Идея\n### Деталь\n## Другое\nтекст\n") == [("explanation", 1, True)]


def test_line_part_is_its_own_paragraph():
    assert found("**Пререквизиты:**\nссылка") == [("prerequisites", 1, False)]
    assert found("**Пререквизиты:**\n\nдругой абзац") == [("prerequisites", 1, True)]
    assert found("**Пререквизиты:** <!-- заполнить -->") == [("prerequisites", 1, True)]
