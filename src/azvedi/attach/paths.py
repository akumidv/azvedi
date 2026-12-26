"""Where the package's skills and method texts are on this machine."""

from __future__ import annotations

from importlib import resources
from pathlib import Path


def source_folder() -> Path:
    """Return the folder that holds `skills/`: the tree in the installed wheel, else the root of the checkout."""
    package = Path(str(resources.files("azvedi")))
    for folder in (package / "_tree", package.parents[1]):
        if (folder / "skills").is_dir():
            return folder
    raise ValueError(f"no `skills/` folder for the package at {package}; reinstall azvedi")


def method_folder() -> Path:
    """Return the folder of the method texts."""
    return Path(str(resources.files("azvedi"))) / "method"
