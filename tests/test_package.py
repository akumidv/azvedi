import azvedi


def test_package_imports() -> None:
    assert azvedi.__version__ == "0.0.0"


def test_core_is_importable_without_extras() -> None:
    # The stdlib-core contract (design §3): importing the package must not pull third-party modules.
    import sys

    banned = {"plotly", "numpy", "fastapi", "uvicorn", "markdown", "pymdownx", "pandas"}
    assert banned.isdisjoint(sys.modules)
