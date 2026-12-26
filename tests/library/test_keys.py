from azvedi.library import catalogue, keys


def test_file_with_text_goes_before_the_scan():
    work = catalogue.Work(key="knots", state="accepted", kind="book", title="Knots")
    scan = catalogue.File(work="knots", sha256="0" * 64, bytes=9, format="pdf", text="scan")
    copy = catalogue.File(work="knots", sha256="f" * 64, bytes=9, format="pdf", text="ok")
    found = keys.lookup(catalogue.Catalogue(works=(work,), files=(scan, copy)), "lib:knots")
    assert found is not None
    assert found.files == (copy, scan)
