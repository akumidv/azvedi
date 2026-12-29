"""`azvedi reader`: its options, the check for the extra and the start of the server."""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

from azvedi.contract import study

LOOPBACK = ("127.0.0.1", "localhost", "::1")
_EXTRA = ("fastapi", "uvicorn", "markdown", "pymdownx", "pygments")


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Add the `reader` command."""
    text = "serve the units, their articles, code and charts to a browser; writes nothing"
    reading = commands.add_parser("reader", help=text, description=text)
    reading.add_argument("--host", default="127.0.0.1", help="address to listen on (default: 127.0.0.1)")
    reading.add_argument("--port", type=int, default=8000, help="port to listen on (default: 8000)")
    reading.add_argument(
        "--allow-host",
        action="append",
        default=[],
        metavar="NAME",
        help="a name or address a browser may call the reader by, beside the loopback ones; repeatable",
    )
    reading.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
    reading.set_defaults(run=run)


def run(root: Path, contract: study.Contract, args: argparse.Namespace) -> int:
    """Start the server and return when it stops."""
    missing = [name for name in _EXTRA if importlib.util.find_spec(name) is None]
    if missing:
        raise ValueError(
            f"the reader needs its extra, missing: {', '.join(missing)}; "
            'install it with: uv add --dev "azvedi[reader]" (or: pip install "azvedi[reader]")'
        )
    import uvicorn  # noqa: PLC0415 — the extra is looked for first

    from azvedi.reader import app  # noqa: PLC0415

    if args.host not in LOOPBACK and not args.allow_host:
        print(f"note  only loopback names are answered; to reach the reader at {args.host} add --allow-host <name>")
    uvicorn.run(app.create(root, contract, tuple(args.allow_host)), host=args.host, port=args.port)
    return 0
