import hashlib

from azvedi.library import scan


def test_walk_lists_supported_extensions(tmp_path):
    for name in ("a.pdf", "b.DJV", "c.txt", "~$d.docx", "e.azw3"):
        (tmp_path / name).write_text(name)
    walked = scan.walk(tmp_path, "p")
    assert [f.at for f in walked.files] == ["p:a.pdf", "p:b.DJV", "p:e.azw3"]
    assert walked.problems == ()


def test_damaged_cache_is_empty(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"x")
    (tmp_path / scan.STAT_CACHE).write_text("{not json")
    shas, failed = scan.hashes(scan.walk(tmp_path, "p").files, tmp_path)
    assert (shas, failed) == ({"p:a.pdf": hashlib.sha256(b"x").hexdigest()}, [])
