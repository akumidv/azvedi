"""Writing TOML records; the standard library only reads them."""

from __future__ import annotations

import datetime
import json
import re
from collections.abc import Mapping
from typing import Any

# A table header line: `[name]` or `[[name]]`, the name bare or quoted; a line `[review]` inside a multi-line
# string never reaches this match, the scan below knows the strings.
_HEADER = re.compile(r"[ \t]*\[(?!\[)[ \t]*([^\]]*?)[ \t]*\][ \t]*(?:#.*)?$")
_ARRAY_HEADER = re.compile(r"[ \t]*\[\[([^\]]*?)\]\][ \t]*(?:#.*)?$")


def dumps(record: Mapping[str, Any], heading: str = "") -> str:
    """Render a record: plain fields first, then tables and arrays of tables, nested ones under dotted names."""
    lines = [f"# {heading}"] if heading else []
    lines += _fields(_plain(record))
    _tables(lines, record, "")
    return "\n".join(lines) + "\n"


def _plain(record: Mapping[str, Any]) -> Mapping[str, Any]:
    return {key: value for key, value in record.items() if not (isinstance(value, Mapping) or _is_tables(value))}


def _tables(lines: list[str], record: Mapping[str, Any], prefix: str) -> None:
    """Append the tables of `record` to `lines`: each as `[name]`, arrays of tables as `[[name]]`."""
    for key, value in record.items():
        if isinstance(value, Mapping):
            name = f"{prefix}{_key(key)}"
            lines += ["", f"[{name}]", *_fields(_plain(value))]
            _tables(lines, value, f"{name}.")
    for key, value in record.items():
        if _is_tables(value):
            for row in value:
                name = f"{prefix}{_key(key)}"
                lines += ["", f"[[{name}]]", *_fields(_plain(row))]
                _tables(lines, row, f"{name}.")


def _is_tables(value: object) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(row, Mapping) for row in value)


def _fields(record: Mapping[str, Any]) -> list[str]:
    return [f"{_key(key)} = {_value(value)}" for key, value in record.items()]


def _key(key: str) -> str:
    is_bare = key.isascii() and key.replace("_", "").replace("-", "").isalnum()
    return key if is_bare else _value(key)


def _value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")  # a JSON string is a TOML one
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return "{ " + ", ".join(_fields(value)) + " }"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(map(_value, value)) + "]"
    raise TypeError(f"{value!r} has no TOML form here")


def table_text(name: str, record: Mapping[str, Any]) -> list[str]:
    """One table as lines: its header, its plain fields, then its nested tables and arrays of tables."""
    lines = [f"[{_key(name)}]"]
    lines += _fields(_plain(record))
    _tables(lines, record, f"{_key(name)}.")
    return lines


def table_span(text: str, name: str) -> tuple[int, int] | None:
    """The line span of a top-level table: from its header to its last line, up to the next header not its own.

    Blank lines and comments at the end are not its own: they introduce the next table or close the file.
    Zero-based, `end` excluded; None when the file holds no such table. The scan knows the strings and the comments:
    a line `[review]` inside a multi-line string is no header.
    """
    lines = text.split("\n")
    start, end, state = -1, len(lines), "normal"
    for number, line in enumerate(lines):
        if state == "normal" and (header := header_name(line)) is not None:
            if start < 0:
                if header == name:
                    start = number
            elif not header.startswith(f"{name}."):
                end = number
                break
        state = _advance(state, line)
    if start < 0:
        return None
    while not lines[end - 1].strip() or lines[end - 1].lstrip().startswith("#"):
        end -= 1
    return start, end


def header_name(line: str) -> str | None:
    """The table name of a header line, its quotes taken off; None when the line is no header."""
    hit = _HEADER.match(line) or _ARRAY_HEADER.match(line)
    if hit is None:
        return None
    name = hit[1].strip()
    return name[1:-1] if len(name) > 1 and name[0] == name[-1] and name[0] in "\"'" else name


def _advance(state: str, line: str) -> str:
    """Walk a line through the TOML string states and return the state left at its end."""
    number = 0
    while number < len(line):
        if state == "normal":
            if line[number] == "#":
                return state  # a comment runs to the line's end
            state = _opening(line, number) or state
        elif state == "basic":
            if line[number] == "\\":
                number += 1
            elif line[number] == '"':
                state = "normal"
        elif state == "literal":
            if line[number] == "'":
                state = "normal"
        elif line.startswith('"""' if state == "ml_basic" else "'''", number):  # a multi-line string, closed here
            number += 2
            state = "normal"
        number += 1
    return state


def _opening(line: str, number: int) -> str | None:
    """The state a quote at `number` opens; None when it opens none."""
    if line.startswith('"""', number):
        return _multiline(line, number, '"""')
    if line.startswith("'''", number):
        return _multiline(line, number, "'''")
    if line[number] == '"':
        return "basic"
    if line[number] == "'":
        return "literal"
    return None


def _multiline(line: str, number: int, delim: str) -> str:
    """The state a line opening a multi-line string at `number` ends in: closed on the line, or still open."""
    return "normal" if line.find(delim, number + len(delim)) >= 0 else ("ml_basic" if delim == '"""' else "ml_literal")
