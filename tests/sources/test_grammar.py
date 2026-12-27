"""The one source-key grammar: the schemes and the form of each (spec R8.1, R8.2)."""

import pytest

from azvedi import cli
from azvedi.sources import grammar, library

ARTICLE = "units/bowline/README.md"


def errors(project, capsys):
    code = cli.main(["check", "--root", str(project.root)])
    return code, [line for line in capsys.readouterr().out.splitlines() if line.startswith("ERROR")]


def test_malformed_keys_reported(project, capsys):
    project.edit(ARTICLE, "It holds.", "It holds. `doi:abc` and `git:org/repo` and `wiki:abc`.")
    code, found = errors(project, capsys)
    assert code == 1 and len(found) == 3
    assert all(line.startswith(f"ERROR {ARTICLE}:") for line in found)
    for key in ("doi:abc", "git:org/repo", "wiki:abc"):
        assert any(key in line and "does not match the" in line for line in found)


def test_unknown_schemes_and_fences_give_nothing(project, capsys):
    project.edit(
        ARTICLE,
        "It holds. <!-- azvedi:claim holds -->",
        "It holds. `http:x` `font:bold` `std:vector`. <!-- azvedi:claim holds -->\n\n```text\n`doi:abc`\n```",
    )
    code, found = errors(project, capsys)
    assert (code, found) == (0, [])


def test_one_grammar_shared():
    """checks, library and sources (which review asks) cite keys through the one grammar object."""
    from azvedi.checks import library_keys
    from azvedi.library import keys, update
    from azvedi.sources import commands

    for module in (library_keys, keys, update, commands, library):
        assert module.grammar is grammar


@pytest.mark.parametrize(
    ("key", "malformed"),
    [
        ("doi:10.1016/0304-405X(76)90024-6", False),
        ("doi:abc", True),
        ("doi:10.1016/0304-405X(76", True),  # a broken tail is no key
        ("arxiv:1204.0646", False),
        ("arxiv:1204.0646v2", False),
        ("arxiv:math/0211156", False),  # the form before April 2007
        ("arxiv:cond-mat.stat/0211156", True),
        ("arxiv:math.PR/0211156v2", False),
        ("arxiv:1204.06", True),
        ("ssrn:3334272", False),
        ("ssrn:3334", True),
        ("git:askbudi/tinyagent@1b85dc3", False),
        ("git:org/repo", True),  # without a commit
        ("git:rebase", False),  # a word of prose, no repository named
        ("web:newsletter.maartengrootendorst.com/p/a-visual-guide-to-agent-harnesses", False),
        ("web:www.stat.example.edu/~name/paper.pdf", False),  # `~` is an ordinary character of an address
        ("web:example", False),  # no host dot, no path: it names nothing, as in the reference
        ("web:example.c/x", True),  # a host dot and a path, but the TLD is one letter
        ("web:vectorbt.dev", False),  # a bare domain names a site; the reference accepts it
        ("lib:hilpisch-python_for_algorithmic_trading@ru", False),
        ("wiki:5918949382", False),
        ("wiki:abc", True),  # numeric id only
    ],
)
def test_key_forms(key, malformed):
    assert grammar.malformed(key) is malformed


def test_backtick_finds_only_known_schemes():
    found = grammar.BACKTICK.findall("`doi:10.1/x` `http:x` `std:vector` `git:org/repo`")
    assert found == ["doi:10.1/x", "git:org/repo"]


def test_citations_skip_code_fences():
    assert library.citations("A `doi:abc`.\n\n```text\n`doi:abc`\n```\n") == [(1, "doi:abc")]
