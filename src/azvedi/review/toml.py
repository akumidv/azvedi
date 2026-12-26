"""Writing TOML records; the standard library only reads them."""

from __future__ import annotations

import datetime
import json
from collections.abc import Mapping
from typing import Any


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
