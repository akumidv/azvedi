"""The `azvedi sources` commands; they need the project's contract, manifest and access file."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
import urllib.parse
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from azvedi.checks.run import select
from azvedi.contract import schema, skeleton, study, units
from azvedi.library import catalogue, keys
from azvedi.sources import access, grammar, library, numbered

ADDABLE = ("doi", "arxiv", "ssrn", "web", "git")
MARKUP_SUFFIXES = (".html", ".htm", ".xml")
TEXT_SUFFIXES = (*MARKUP_SUFFIXES, ".txt", ".md")
THIN_WORDS = 1500  # a text copy with fewer readable words may not be the work itself
ORDERS = ("needs-human", "untried", "received", "missing", "differs", "paywalled", "dead")
NAME_LIMIT = 200
PLACES_SHOWN = 3
# The link text and the address of an entry, for the title `sources links` gives (R44.4).
_LINK_TEXT = re.compile(r"\[([^\[\]]*)\]\(\s*https?://[^)]*\)")
_ADDRESS = re.compile(r"<\s*https?://[^>]*>|https?://\S+")


def add_parser(commands: argparse._SubParsersAction) -> None:
    """Add `sources` and its commands to the command line."""
    text = "track the sources a plain request does not open, gathered with the learner"
    sources = commands.add_parser("sources", help=text, description=text)
    actions = sources.add_subparsers(dest="action", required=True)

    def add(name: str, function: object, text: str) -> argparse.ArgumentParser:
        parser = actions.add_parser(name, help=text, description=text)
        parser.add_argument("--root", type=Path, default=Path(), help="project root (default: current folder)")
        parser.set_defaults(sources_run=function)
        return parser

    todo = add("todo", _todo, "list every cited source that is not read yet, and recorded keys no article cites")
    todo.add_argument("unit", nargs="*", metavar="UNIT", help="unit ids or folders above them; default: all of them")
    mark = add("mark", _mark, "record an obstacle of a source, or a place of its copy that was read")
    mark.add_argument("key", metavar="KEY", help="a source key as the articles write it")
    states = mark.add_mutually_exclusive_group(required=True)
    states.add_argument("--state", choices=access.STATES, help="the obstacle standing before the source")
    states.add_argument("--read", metavar="PLACE", help="a place of the registered copy that was read, e.g. p. 105-110")
    mark.add_argument("--note", help="free text about the source")
    added = add("add", _add, "copy a file beside the manifest and add its row; of a git: key, one file at its commit")
    added.add_argument("key", metavar="KEY", help="a source key as the articles write it")
    added.add_argument("file", type=Path, metavar="FILE", help="the copy to register; it is copied, never moved")
    added.add_argument(
        "--via", choices=("browser", "download", "user", "excerpt"), default="user", help="how the copy arrived"
    )
    added.add_argument("--url", help="the address of the source; built from the key without it")
    added.add_argument(
        "--partial",
        help="what a fragment holds; an excerpt needs it, a git: key names the file's path in the repository",
    )
    added.add_argument(
        "--mirror", metavar="URL", help="where the copy came from when not from the source's own address"
    )
    added.add_argument("--replace", action="store_true", help="replace the row of a key that already has one")
    opening = add("open", _open, "open a source's copy, or name its address when there is no copy here")
    opening.add_argument("key", metavar="KEY", help="a source key as the articles write it")
    opening.add_argument("--print", action="store_true", help="print the address only; open nothing")
    listing = add("links", _links, "list a unit's numbered sources for a reader: number, key, title, address, copy")
    listing.add_argument("unit", metavar="UNIT", help="unit id or folder above it")
    listing.add_argument("--json", action="store_true", help="print one JSON document")


def run(args: argparse.Namespace) -> int:
    """Run the chosen command with the project's folders taken from the contract."""
    try:
        return args.sources_run(args)
    except OSError as error:
        raise ValueError(f"{error.filename}: {error.strerror}") from error


def _project(args: argparse.Namespace) -> tuple[Path, study.Contract]:
    """Return the project root and its contract."""
    root = args.root.resolve()
    return root, study.load(root / study.FILE_NAME)


def _manifest(root: Path, contract: study.Contract) -> Path:
    return root / contract.sources.manifest


def _rows(manifest: Path) -> list[object]:
    """Return the rows of a manifest; an absent one holds nothing."""
    if not manifest.is_file():
        return []
    raw = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{manifest} is not a list of rows")
    return raw


def _row_of(rows: Sequence[object], key: str) -> int:
    """Return the index of the row of a key, matched case-insensitively as the manifest readers do; -1 when none."""
    folded = key.casefold()
    for index, row in enumerate(rows):
        if isinstance(row, dict) and str(row.get("key", "")).casefold() == folded:
            return index
    return -1


def _stored_key(records: Mapping[str, access.Record], key: str) -> str:
    """Return the spelling a key already has in the records; "" when it has none."""
    folded = key.casefold()
    return next((stored for stored in records if stored.casefold() == folded), "")


def _save(rows: Sequence[object], manifest: Path) -> None:
    catalogue.write_atomic(json.dumps(list(rows), indent=2, ensure_ascii=False) + "\n", manifest)


def _safe(ident: str) -> str:
    """Return a key id as file-name letters: lower case, `_` and `-` for `/` and spaces, the rest dropped."""
    folded = ident.lower().replace("/", "_").replace(" ", "-")
    return "".join(char for char in folded if char in "abcdefghijklmnopqrstuvwxyz0123456789._-")


def _name(key: str, suffix: str, extra: str = "") -> str:
    """Return the file name of a copy: `<safe(id)>-<sha8><ext>`, under 200 characters.

    `extra` goes between the key's sha8 and the extension, naming a copy that must not land on an existing one.
    """
    # The sha8 is a name, not a security choice: it distinguishes copies of keys that safe() folds together.
    sha8 = hashlib.sha1(key.encode("utf-8"), usedforsecurity=False).hexdigest()[:8]
    safe = _safe(key.partition(":")[2]) or "source"
    ext = suffix.lower()
    middle = f"-{sha8}" + (f"-{extra}" if extra else "")
    return f"{safe[: NAME_LIMIT - 1 - len(middle) - len(ext)]}{middle}{ext}"


def _plain(value: str) -> str:
    """Return a value without control or format characters and without line separators, safe on one line."""
    return "".join(
        char for char in value if unicodedata.category(char) not in ("Cc", "Cf") and char not in "\u2028\u2029"
    )


def _row(key: str, source: Path, data: bytes, args: argparse.Namespace, record: access.Record) -> dict[str, object]:
    """Return the manifest row of the copy in `data`, as the reference manifest has its rows."""
    row: dict[str, object] = {
        "key": key,
        "origin": "mirror" if args.mirror else "original",
        "url": args.url or grammar.address(key),
        "source": args.mirror,
        "availability": "bot-filtered" if record.state == "needs-human" else "unknown",
        "path": f"{key.partition(':')[0]}/{_name(key, source.suffix)}",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "retrieved": datetime.datetime.now().astimezone().date().isoformat(),
        "via": args.via,
    }
    if args.partial:
        row["partial"] = args.partial
    return row


def _copy_path(manifest: Path, key: str, source: Path, row: dict[str, object], data: bytes) -> Path:
    """Return the target of a copy; one that would land on other bytes gains the file's own sha8."""
    target = manifest.parent / str(row["path"])
    if target.exists() and target.read_bytes() != data:
        # The name carries the key's sha8, so another file of the same key and extension would land on it.
        extra = hashlib.sha256(data).hexdigest()[:8]
        row["path"] = f"{key.partition(':')[0]}/{_name(key, source.suffix, extra=extra)}"
        target = manifest.parent / str(row["path"])
    return target


def _refusals(key: str, args: argparse.Namespace) -> None:
    """Raise when the key or the way the copy arrived cannot be registered."""
    if not grammar.KEY.fullmatch(key):
        raise ValueError(f"{key!r} is not a source key of the grammar doi:, arxiv:, ssrn:, web:, git:, lib:, wiki:")
    scheme = key.partition(":")[0]
    if scheme not in ADDABLE:
        raise ValueError(f"{key!r}: sources add registers {', '.join(ADDABLE)} keys; {scheme}: is not one of them")
    if args.via == "excerpt" and not args.partial:
        raise ValueError("--via excerpt needs --partial: say what the fragment holds")
    if scheme == "git" and not args.partial:
        raise ValueError(
            f"{key!r}: a git: copy is one file at the commit; name its path in the repository by --partial"
        )
    if args.mirror is not None:
        _refuse_mirror(args.mirror, args.url or str(grammar.address(key)))


def _refuse_mirror(mirror: str, url: str) -> None:
    """Raise when the address of a mirror names no host, or the host of the source's own address."""
    host = _host(mirror)
    if not host:
        raise ValueError(f"--mirror {mirror!r} is not an address with a host, such as https://example.org/paper.pdf")
    if host == _host(url):
        raise ValueError(f"--mirror {mirror!r} has the host of the source's own address {url}; leave --mirror out")


def _host(url: str) -> str:
    """The host of an address, lower case and without `www.`."""
    return urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")


def _thin_words(source: Path, data: bytes) -> int | None:
    """The count of readable words of a text copy that holds few of them; None for any other copy."""
    suffix = source.suffix.lower()
    if suffix not in TEXT_SUFFIXES or data.startswith(b"%PDF"):
        return None
    text = data.decode("utf-8", errors="replace")
    if suffix in MARKUP_SUFFIXES or library.is_page(text):
        text = library.visible(text)
    words = len(text.split())
    return words if words < THIN_WORDS else None


def _unreadable(copy: library.Copy, data: bytes, contract: study.Contract) -> str:
    """Why the contract's command reads no text from a PDF copy; empty when it reads some or is not asked."""
    if not data.startswith(b"%PDF") or not contract.sources.pdf_text:
        return ""
    try:
        library.text_of(copy, contract.sources.pdf_text)
    except (schema.RecordError, OSError, subprocess.SubprocessError) as error:
        return " ".join(str(error).split())
    return ""


def _source(args: argparse.Namespace) -> tuple[Path, bytes]:
    """Return the file to register, refusing what cannot be a copy of a source."""
    source = args.file
    if not source.is_file():
        raise ValueError(f"{source} is not a file")
    data = source.read_bytes()
    if not data:
        raise ValueError(f"{source} is empty")
    if source.suffix.lower() in (".pdf", ".epub") and data.lstrip()[:1] == b"<":
        raise ValueError(f"{source}: it is likely a check page")
    return source, data


def _add(args: argparse.Namespace) -> int:
    """Copy a file beside the manifest and add its row."""
    root, contract = _project(args)
    key = args.key
    _refusals(key, args)
    source, data = _source(args)
    manifest = _manifest(root, contract)
    rows = _rows(manifest)
    index = _row_of(rows, key)
    old = rows[index].get("path") if index >= 0 else None
    if index >= 0 and not args.replace:
        raise ValueError(f"{key} already has a row at {old}; add --replace to replace it")
    if index >= 0:
        key = str(rows[index].get("key") or key)  # the spelling already stored stays the one
    access_path = access.path_of(manifest)
    records = access.load(access_path)
    stored = _stored_key(records, key)
    record = records[stored] if stored else access.Record()
    row = _row(key, source, data, args, record)
    target = _copy_path(manifest, key, source, row, data)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if index >= 0:
        rows[index] = row
    else:
        rows.append(row)
    _save(rows, manifest)
    if stored:
        records[stored] = access.Record(state="", note=record.note, read=() if args.replace else record.read)
        access.save(records, access_path)
    what = "replaced" if index >= 0 else "added"
    print(f"{what:<9} {_plain(key)}  {row['path']}" + (f"  (old file kept: {old})" if index >= 0 else ""))
    whole = not args.partial and grammar.scheme(key) != "git"
    if whole and (words := _thin_words(source, data)) is not None:
        print(
            f"note      {_plain(key)}: the copy holds {words} words of readable text, under {THIN_WORDS}; "
            "it may be an announcement or an abstract, not the work"
        )
    if reason := _unreadable(library.Copy(key, target, str(row["sha256"])), data, contract):
        print(f"note      {_plain(key)}: {_plain(reason)}; a review that needs this copy will stop")
    print(f"summary: {len(rows)} row(s)")
    return 0


def _mark(args: argparse.Namespace) -> int:
    """Record an obstacle of a key, or a place of its copy that was read."""
    root, contract = _project(args)
    key = args.key
    if not grammar.KEY.fullmatch(key):
        raise ValueError(f"{key!r} is not a source key of the grammar doi:, arxiv:, ssrn:, web:, git:, lib:, wiki:")
    manifest = _manifest(root, contract)
    records = access.load(access.path_of(manifest))
    stored = _stored_key(records, key)
    record = records[stored] if stored else access.Record()
    if args.read is not None:
        if not args.read.strip():
            raise ValueError("--read needs a place, such as p. 105-110")
        rows = _rows(manifest)
        index = _row_of(rows, key)
        if index < 0:
            raise ValueError(f"{key} has no registered copy; add one first (`azvedi sources add {key} FILE`)")
        state = _copy_state(manifest, rows[index])
        if state != "received":
            raise ValueError(f"{key}: its copy is {state}; only a received copy can be marked read")
        if args.read in record.read:
            raise ValueError(f"{key} is already marked read at {args.read!r}")
        records[stored or key] = access.Record(state=record.state, note=record.note, read=(*record.read, args.read))
        access.save(records, access.path_of(manifest))
        print(f"read      {_plain(key)}: {_plain(args.read)}")
        print(f"summary: {len(records[stored or key].read)} place(s) read for {_plain(key)}")
        return 0
    note = record.note if args.note is None else args.note
    records[stored or key] = access.Record(state=str(args.state), note=note, read=record.read)
    access.save(records, access.path_of(manifest))
    print(f"marked    {_plain(key)}: {args.state}" + (f"  ({_plain(note)})" if note else ""))
    print(f"summary: {args.state} recorded")
    return 0


def _todo(args: argparse.Namespace) -> int:
    """List every cited source that is not read yet, the obstacles first.

    With no UNIT, also the recorded keys that no article cites (R43.5), and the shared browser window when a
    source waits for the learner (R43.6).
    """
    root, contract = _project(args)
    chosen = select(units.discover(root, contract), args.unit)
    cites: dict[str, list[str]] = {}
    spellings: dict[str, str] = {}
    for unit in chosen:
        for number, key in library.citations(unit.article.read_text(encoding="utf-8")):
            folded = key.casefold()  # keys differing only in case are one source
            cites.setdefault(folded, []).append(f"{unit.id}:{number}")
            spellings.setdefault(folded, key)
    manifest = _manifest(root, contract)
    rows = _rows(manifest)
    records = access.load(access.path_of(manifest))
    shelf = keys.shelf(os.environ)
    waiting = _waiting(chosen)
    entries = []
    for folded, places in cites.items():
        spelling = spellings[folded]
        if not _cited(spelling, shelf):
            continue
        state, key, address = _state_of(manifest, rows, records, spelling)
        record = _record_of(records, spelling)
        if record.read and state == "received":
            continue  # a read copy serves; a read mark on a copy that no longer serves does not
        claims = list(dict.fromkeys(waiting.get(folded, [])))
        entries.append((state, key, address, list(dict.fromkeys(places)), record.note, claims))
    if not args.unit:  # R43.5: keys recorded for the whole project that no article cites
        entries += _uncited(records, rows, cites, shelf, manifest)
    entries.sort(key=lambda entry: (ORDERS.index(entry[0]), entry[1]))
    for state, key, address, places, note, claims in entries:
        shown = ", ".join(places[:PLACES_SHOWN]) + (
            f" +{len(places) - PLACES_SHOWN} more" if len(places) > PLACES_SHOWN else ""
        )
        head = f"{state:<11} {_plain(key)}  {_plain(address)}  {_plain(shown)}"
        if claims:
            head += f"  claims: {_plain(', '.join(claims))}"
        print(head + (f"  ({_plain(note)})" if note else ""))
    counts = {state: sum(1 for entry in entries if entry[0] == state) for state in ORDERS}
    listed = ", ".join(f"{state} {count}" for state, count in counts.items() if count)
    print(f"summary: {listed}" if listed else "summary: nothing to do")
    if contract.sources.browser and any(entry[0] in ("needs-human", "untried") for entry in entries):  # R43.6
        print(f"browser: {contract.sources.browser}")
    return 0


def _record_of(records: Mapping[str, access.Record], key: str) -> access.Record:
    """The access record of a key as it is stored; an empty record when the key has none."""
    stored = _stored_key(records, key)
    return records[stored] if stored else access.Record()


def _state_of(manifest: Path, rows: Sequence[object], records: Mapping[str, access.Record], key: str) -> tuple:
    """The state, the spelling and the address of a key, from its manifest row or its access record."""
    index = _row_of(rows, key)
    if index < 0:
        return (
            _record_of(records, key).state or "untried",
            _stored_key(records, key) or key,
            grammar.address(key) or "",  # a `lib:` or `wiki:` key has no address; the column stays empty
        )
    row = rows[index]
    spelling = str(row.get("key") or key)
    return _copy_state(manifest, row), spelling, str(row.get("url") or "") or grammar.address(spelling) or ""


def _uncited(
    records: Mapping[str, access.Record],
    rows: Sequence[object],
    cites: Mapping[str, list[str]],
    shelf: keys.Shelf | None,
    manifest: Path,
) -> list[tuple]:
    """R43.5: the entries of the recorded keys that no article cites, for a whole-project `todo`."""
    entries = []
    for key in _recorded(records, rows):
        folded = key.casefold()
        if folded in cites or not _cited(key, shelf):
            continue
        state, spelling, address = _state_of(manifest, rows, records, key)
        record = _record_of(records, key)
        if not (record.read and state == "received"):  # as for the cited ones: a read copy waits for nothing
            entries.append((state, spelling, address, ["not cited"], record.note, ()))
    return entries


def _recorded(records: Mapping[str, access.Record], rows: Sequence[object]) -> list[str]:
    """Every key recorded in access.json or in the manifest, in the spelling each first has."""
    found: dict[str, str] = {}
    stored = [*records, *(row["key"] for row in rows if isinstance(row, dict) and isinstance(row.get("key"), str))]
    for key in stored:
        found.setdefault(str(key).casefold(), str(key))
    return list(found.values())


def _open(args: argparse.Namespace, opener: Callable[[str], bool] | None = None) -> int:
    """R44.2, R44.3: print the copy's file:// address and ask the system to open it.

    `--print` prints only; without a copy, the key's address is named when it has one and the command fails.
    """
    root, contract = _project(args)
    key = args.key
    if not grammar.KEY.fullmatch(key):
        raise ValueError(f"{key!r} is not a source key of the grammar doi:, arxiv:, ssrn:, web:, git:, lib:, wiki:")
    copies = library.found([key], root, contract, os.environ)
    if key not in copies:
        address = grammar.address(key)
        raise ValueError(f"no local copy for {key}" + (f"; its address: {address}" if address else ""))
    url = copies[key].path.resolve().as_uri()
    print(url)
    if not args.print and not (opener or webbrowser.open)(url):
        raise ValueError(f"the system has nothing to open it with; the copy is at {copies[key].path}")
    return 0


def _links(args: argparse.Namespace) -> int:
    """R44.4: the machine-readable list of a unit's numbered sources: number, key, title, address and copy.

    A copy that differs from its record gives a null path and a reason.
    """
    root, contract = _project(args)
    chosen = select(units.discover(root, contract), [args.unit])
    if len(chosen) != 1:
        raise ValueError(f"{args.unit} is not one unit")
    unit = chosen[0]
    rows = []
    for entry in numbered.entries(unit.article.read_text(encoding="utf-8"), contract):
        key = entry.keys[0] if entry.keys else ""
        reason = ""
        try:
            copies = library.found([key], root, contract, os.environ)
        except schema.RecordError as error:
            copies, reason = {}, str(error)
        row = {
            "number": entry.number,
            "key": key,
            "title": _title(entry),
            "address": grammar.address(key) if key else None,
            "path": str(copies[key].path) if key in copies else None,
        }
        if reason:
            row["reason"] = reason
        rows.append(row)
    if not rows and not args.json:
        print(f"{unit.id} has no numbered list of sources")
    if args.json:
        print(json.dumps({"schema": 1, "unit": unit.id, "sources": rows}, indent=2, ensure_ascii=False))
    else:
        for row in rows:
            print(f"{row['number']}  {row['key']}  {row['title']}  {row['address'] or '-'}  {row['path'] or 'no copy'}")
    return 0


def _title(entry: numbered.Entry) -> str:
    """The entry's title: its link text, else its text without label, key and address."""
    if (hit := _LINK_TEXT.search(entry.text)) and hit[1].strip():
        return hit[1].strip()
    text = numbered.unlabelled_text(entry)
    for key in entry.keys:
        text = text.replace(f"`{key}`", "")
    text = _ADDRESS.sub("", text)
    return " ".join(text.split()).strip(" -—:*.,;")


def _waiting(chosen: Sequence[units.Unit]) -> dict[str, list[str]]:
    """Name the claims that rest on each key, by unit and claim id; a broken plan is `check`'s business."""
    waiting: dict[str, list[str]] = {}
    for unit in chosen:
        try:
            plan = skeleton.load(unit.data)
        except schema.RecordError:
            continue
        if plan is None:
            continue
        for claim in plan.claims:
            for source in claim.sources:
                waiting.setdefault(source.casefold(), []).append(f"{unit.id}#{claim.id}")
    return waiting


def _cited(key: str, shelf: keys.Shelf | None) -> bool:
    """Tell whether a cited key belongs on the list: wiki is left out, a lib book with a file here too."""
    scheme = grammar.scheme(key)
    if scheme == "wiki":
        return False
    if scheme == "lib" and shelf is not None:
        found = keys.lookup(shelf.listed, key)
        if found and any(keys.located(file, shelf.machine) for file in found.files):
            return False
    return True


def _copy_state(manifest: Path, row: object) -> str:
    """Return the state of a registered copy: received, or why the row does not serve."""
    if not isinstance(row, dict):
        return "missing"
    path = manifest.parent / str(row.get("path") or "")
    if not path.is_file():
        return "missing"
    return "received" if hashlib.sha256(path.read_bytes()).hexdigest() == row.get("sha256") else "differs"
