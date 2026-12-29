"""The reader's web application: read-only addresses over one project (R56)."""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Awaitable, Callable, Collection
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from azvedi.contract import study
from azvedi.reader import chart, command, document, files, render, tree

PAGE_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
)
CHART_POLICY = "sandbox allow-scripts"
_HOST = re.compile(r"(\[[^\]]*\]|[^:\[\]]*)(?::\d*)?")
_METHODS = ["GET", "HEAD"]
_TEXT = "text/plain; charset=utf-8"
_PICTURES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


def create(root: Path, contract: study.Contract, hosts: Collection[str]) -> FastAPI:
    """Return the application for a project; `hosts` are the names it answers to beside the loopback ones."""
    root = root.resolve()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    _protect(app, {_bare(name) for name in (*command.LOOPBACK, *hosts)})
    _pages(app, contract)
    _project(app, root, contract)
    app.mount("/static", StaticFiles(directory=chart.STATIC), name="static")
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)
    return app


def words(language: str) -> dict[str, str]:
    """Return the page's own words: the English ones, replaced by those of the language's catalogue."""
    return {**study.catalogue("en")["reader"], **study.catalogue(language).get("reader", {})}


def _bare(name: str) -> str:
    return name.lower().removeprefix("[").removesuffix("]")


def _protect(app: FastAPI, hosts: set[str]) -> None:
    """Refuse a foreign `Host` and every method that could write; put the security headers on each reply."""

    @app.middleware("http")
    async def protect(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        host = _HOST.fullmatch(request.headers.get("host", ""))
        if host is None or _bare(host[1]) not in hosts:
            response = Response("unknown host", status_code=400, media_type=_TEXT)
        elif request.method not in _METHODS:
            response = Response("read only", status_code=405, media_type=_TEXT, headers={"Allow": "GET, HEAD"})
        else:
            response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", PAGE_POLICY)
        response.headers.setdefault("Cache-Control", "no-cache")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(files.RefusedError)
    @app.exception_handler(OSError)
    def refused(_request: Request, _error: Exception) -> Response:
        return JSONResponse({"detail": "not found"}, status_code=404)


def _pages(app: FastAPI, contract: study.Contract) -> None:
    """Add what does not depend on the project's files: the page, its words and the colours of code."""
    colours = render.stylesheet()

    @app.api_route("/", methods=_METHODS)
    @app.api_route("/doc/{path:path}", methods=_METHODS)
    def shell() -> Response:
        return FileResponse(chart.STATIC / "index.html", media_type="text/html; charset=utf-8")

    @app.api_route("/api/words", methods=_METHODS)
    def page_words() -> dict[str, object]:
        return {"language": contract.language, "words": words(contract.language)}

    @app.api_route("/assets/pygments.css", methods=_METHODS)
    def pygments_css() -> Response:
        return Response(colours, media_type="text/css; charset=utf-8")

    @app.api_route("/favicon.ico", methods=_METHODS)
    def favicon() -> Response:
        return Response(status_code=204)


def _project(app: FastAPI, root: Path, contract: study.Contract) -> None:
    """Add the addresses that read the project; each request discovers it anew, so an edit shows on reload."""

    @app.api_route("/api/tree", methods=_METHODS)
    def units() -> list[dict[str, object]]:
        return [dataclasses.asdict(node) for node in tree.nodes(tree.scan(root, contract))]

    @app.api_route("/api/doc", methods=_METHODS)
    def doc(path: str = "") -> dict[str, object]:
        return document.payload(path, tree.scan(root, contract))

    @app.api_route("/raw/{path:path}", methods=_METHODS)
    def raw(path: str, embed: str = "") -> Response:
        # Only a data file needs the unit folders, so a picture or a chart costs no discovery.
        data = files.kind_of(files.resolve(path, root).name) == "data"
        file = files.served(path, root, tree.scan(root, contract).folders if data else ())
        if file.kind == "chart":
            page = chart.prepare(file.path.read_bytes(), embed=embed == "1")
            return Response(page, media_type="text/html; charset=utf-8", headers=_policy(CHART_POLICY))
        if file.kind == "picture":
            suffix = file.path.suffix.lower()
            # A picture that is a document may hold scripts: opened by its own address it runs none.
            return FileResponse(
                file.path, media_type=_PICTURES[suffix], headers=_policy("sandbox") if suffix == ".svg" else None
            )
        return FileResponse(file.path, media_type="application/pdf" if file.kind == "pdf" else _TEXT)


def _policy(policy: str) -> dict[str, str]:
    return {"Content-Security-Policy": policy}
