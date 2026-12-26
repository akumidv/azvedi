"""The text of the books, page by page, and its full-text index: one SQLite file in the cache."""

from __future__ import annotations

import concurrent.futures
import contextlib
import dataclasses
import json
import sqlite3
import subprocess
import tempfile
import unicodedata
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

from azvedi.contract import schema, study
from azvedi.library import scan

DATABASE = "library-text.sqlite"
PROCESSES = 4
TIMEOUT = 900
PART_FORMATS = frozenset({"epub", "fb2"})
FRAGMENT_WORDS = 25
_TABLES = (
    "CREATE TABLE IF NOT EXISTS file (sha256 TEXT PRIMARY KEY, extractor TEXT NOT NULL, pages INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS page (id INTEGER PRIMARY KEY, sha256 TEXT NOT NULL, page INTEGER NOT NULL,"
    " text TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS page_of_file ON page (sha256, page)",
    "CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5 (text, content='page', content_rowid='id',"
    " tokenize='porter unicode61 remove_diacritics 2')",
)
# Ligatures hide words from the search, soft hyphens split them; control characters must not reach a terminal.
_CLEAN = str.maketrans(
    {
        **{code: " " for code in (*range(32), *range(127, 160)) if chr(code) not in "\n\t"},
        **{code: unicodedata.normalize("NFKC", chr(code)) for code in range(0xFB00, 0xFB07)},
        0xAD: None,
    }
)


@dataclasses.dataclass(frozen=True)
class Job:
    """A file to index: the name shown, its sha256 and the paths of its copies on this machine."""

    name: str
    sha256: str
    paths: tuple[Path, ...]


@dataclasses.dataclass(frozen=True)
class Outcome:
    """What happened to one file: the pages with text, or why it failed."""

    job: Job
    pages: int = 0
    error: str = ""


@dataclasses.dataclass(frozen=True)
class PageHit:
    """A page that holds every word, with a fragment of its text."""

    sha256: str
    page: int
    fragment: str


def unit_of(form: str) -> str:
    """Return what a page number of this format counts."""
    return "part" if form in PART_FORMATS else "page"


def indexed(database: Path) -> dict[str, int]:
    """Return the number of pages with text of every indexed sha256."""
    if not database.is_file():
        return {}
    with _open(database) as connection:
        return dict(connection.execute("SELECT sha256, pages FROM file"))


@contextlib.contextmanager
def _open(database: Path) -> Iterator[sqlite3.Connection]:
    try:
        database.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.closing(sqlite3.connect(database, timeout=60, isolation_level=None)) as connection:
            _create(connection)
            yield connection
    except (sqlite3.Error, OSError) as error:
        raise schema.RecordError(f"the text index {database}: {error}") from error


def _create(connection: sqlite3.Connection) -> None:
    try:
        for statement in _TABLES:
            connection.execute(statement)
    except sqlite3.OperationalError as error:
        if "fts5" not in str(error):
            raise
        raise schema.RecordError("this Python's SQLite has no FTS5, which the text index needs") from error


def index(database: Path, jobs: Sequence[Job], command: Sequence[str], *, again: bool = False) -> Iterator[Outcome]:
    """Extract the files, a few at a time, and commit each on its own; yield them as they finish.

    With `again`, the pages already indexed for a file are replaced by its new extraction, all or none.
    """
    with _open(database) as connection, tempfile.TemporaryDirectory(prefix="azvedi-text-") as scratch:
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=PROCESSES)
        try:
            running = {
                pool.submit(_extract, job, command, Path(scratch) / f"{number}.jsonl"): job
                for number, job in enumerate(jobs)
            }
            for future in concurrent.futures.as_completed(running):
                job = running[future]
                try:
                    printed = future.result()
                    pages = _store(connection, job.sha256, printed, command, again=again)
                    printed.unlink()
                except (ValueError, KeyError, TypeError, OSError, subprocess.TimeoutExpired) as error:
                    yield Outcome(job, error=str(error))
                    continue
                yield Outcome(job, pages)
        finally:
            pool.shutdown(cancel_futures=True)


def pick(paths: Sequence[Path], sha256: str) -> Path:
    """Return the first path whose bytes are the sha256's; ValueError names every path passed over and why."""
    tried = []
    differs = False
    for path in paths:
        try:
            if scan.sha256_of(path) == sha256:
                return path
        except OSError as error:
            tried.append(f"{path} cannot be read: {error.strerror}")
            continue
        differs = True
        tried.append(f"{path} differs from the catalogue")
    raise ValueError("; ".join(tried) + ("; run `azvedi library update`" if differs else ""))


def _extract(job: Job, command: Sequence[str], target: Path) -> Path:
    """Run the `page_text` command on one file, its output going to a scratch file."""
    path = pick(job.paths, job.sha256)
    # An empty working folder: the command must not pick up configuration from whatever folder we are in.
    with target.open("wb") as printed, tempfile.TemporaryDirectory(prefix="azvedi-books-") as folder:
        done = subprocess.run(
            [*study.adapter_command(command), str(path)],
            stdin=subprocess.DEVNULL,
            stdout=printed,
            stderr=subprocess.PIPE,
            cwd=folder,
            timeout=TIMEOUT,
            check=False,
        )
    if done.returncode:
        tail = done.stderr.decode("utf-8", errors="replace").strip().splitlines()[-3:]
        raise ValueError(f"page_text failed with exit code {done.returncode}: {' | '.join(tail)}")
    return target


def _store(connection: sqlite3.Connection, sha256: str, printed: Path, command: Sequence[str], *, again: bool) -> int:
    """Put the printed pages of one file into the index, all or none; return how many have text.

    With `again`, the pages already indexed for the file are replaced by these in the same transaction.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        if not again:
            if found := connection.execute("SELECT pages FROM file WHERE sha256 = ?", (sha256,)).fetchone():
                connection.execute("COMMIT")
                return found[0]
        else:
            # `words` holds no content of its own: an external-content table hears of each removal through the
            # FTS5 'delete' command, with the exact old text, while the page rows it points at are still there.
            old = connection.execute("SELECT id, text FROM page WHERE sha256 = ?", (sha256,)).fetchall()
            for rowid, words in old:
                if words.strip():
                    connection.execute("INSERT INTO words(words, rowid, text) VALUES('delete', ?, ?)", (rowid, words))
            connection.execute("DELETE FROM page WHERE sha256 = ?", (sha256,))
            connection.execute("DELETE FROM file WHERE sha256 = ?", (sha256,))
        extractor, with_text = Path(command[-1]).name, 0
        with printed.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                if not line.strip():
                    continue
                record = json.loads(line)
                page, words = int(record["page"]), _clean(record["text"])
                extractor = str(record.get("extractor") or extractor)
                row = connection.execute(
                    "INSERT INTO page (sha256, page, text) VALUES (?, ?, ?)", (sha256, page, words)
                )
                if words.strip():
                    with_text += 1
                    connection.execute("INSERT INTO words (rowid, text) VALUES (?, ?)", (row.lastrowid, words))
        connection.execute("INSERT INTO file VALUES (?, ?, ?)", (sha256, extractor, with_text))
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    return with_text


def _clean(value: str) -> str:
    # pypdf may return lone surrogates, which SQLite refuses.
    return value.encode("utf-8", errors="replace").decode("utf-8").replace("\r\n", "\n").translate(_CLEAN)


def ensure(database: Path, job: Job, command: Sequence[str]) -> None:
    """Index the file unless it is there; raise when it cannot be read or holds no text."""
    pages = indexed(database).get(job.sha256)
    if pages is None:
        [outcome] = index(database, [job], command)
        if outcome.error:
            raise schema.RecordError(f"no text from {job.name}: {outcome.error}")
        pages = outcome.pages
    if not pages:
        raise schema.RecordError(f"no text in {job.name}: it may be a scan")


def pages(database: Path, sha256: str, first: int = 0, last: int | None = None) -> list[tuple[int, str]]:
    """Return `(page, text)` of an indexed file, all of it or the pages from `first` to `last`."""
    with _open(database) as connection:
        return connection.execute(
            "SELECT page, text FROM page WHERE sha256 = ? AND page >= ? AND page <= ? ORDER BY page",
            (sha256, first, 2**62 if last is None else last),
        ).fetchall()


def last_page(database: Path, sha256: str) -> int:
    """Return the highest page number of an indexed file."""
    with _open(database) as connection:
        return connection.execute("SELECT coalesce(max(page), 0) FROM page WHERE sha256 = ?", (sha256,)).fetchone()[0]


def marked(found: Sequence[tuple[int, str]], unit: str) -> str:
    """Return the pages as one text, each after a line with its number."""
    return "".join(f"=== {unit} {number} ===\n{words.rstrip()}\n" for number, words in found)


def query(words: Sequence[str]) -> str:
    """Return the FTS5 query for pages that hold every word; a word ending in `*` matches by its beginning.

    Every word is quoted, so nothing a user types is read as query syntax. Empty when no word has a letter or digit.
    """
    terms = []
    for word in words:
        stem = "".join(char for char in word.rstrip("*") if char.isprintable())
        if any(char.isalnum() for char in stem):
            quoted = stem.replace('"', '""')
            terms.append(f'"{quoted}"' + ("*" if word.endswith("*") else ""))
    return " ".join(terms)


def search(
    database: Path,
    words: Sequence[str],
    groups: Mapping[str, str],
    limit: int,
    per_group: int,
) -> dict[str, list[PageHit]]:
    """Return the best pages of up to `limit` groups, the group with the best page first.

    `groups` maps each sha256 to search to the group it belongs to; other files of the index are left out.
    """
    wanted = query(words)
    if not wanted or not database.is_file():
        return {}
    chosen: dict[str, list[tuple[int, str, int]]] = {}
    with _open(database) as connection:
        ranked = connection.execute(
            "SELECT page.id, page.sha256, page.page FROM words JOIN page ON page.id = words.rowid"
            " WHERE words MATCH ? ORDER BY words.rank, page.id",
            (wanted,),
        )
        for row, sha256, page in ranked:
            group = groups.get(sha256)
            if group is None or (group not in chosen and len(chosen) >= limit):
                continue
            hits = chosen.setdefault(group, [])
            if len(hits) < per_group:
                hits.append((row, sha256, page))
        return {
            group: [PageHit(sha256, page, _fragment(connection, wanted, row)) for row, sha256, page in hits]
            for group, hits in chosen.items()
        }


def _fragment(connection: sqlite3.Connection, wanted: str, row: int) -> str:
    found = connection.execute(
        "SELECT snippet(words, 0, '', '', '...', ?) FROM words WHERE words MATCH ? AND rowid = ?",
        (FRAGMENT_WORDS, wanted, row),
    ).fetchone()
    return " ".join(found[0].split())
