"""Validation of machine records against the JSON Schema subset used by `templates/schemas/`."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Iterator, Mapping
from importlib import resources
from typing import Any

TYPES: Mapping[str, type | tuple[type, ...]] = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
}


class RecordError(Exception):
    """A record does not match its schema; the message lists every invalid field."""


def load_schema(name: str) -> dict[str, Any]:
    """Read a schema shipped with the package, for example `study`."""
    path = resources.files("azvedi") / "templates" / "schemas" / f"{name}.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))


def validated(record: Mapping[str, Any], name: str, source: str) -> dict[str, Any]:
    """Return the record with schema defaults filled in, or raise an error naming every invalid field."""
    schema = load_schema(name)
    problems = list(_problems(record, schema, ""))
    if problems:
        lines = "\n".join(f"  {problem}" for problem in problems)
        raise RecordError(f"{source} does not match {name}.schema.json:\n{lines}")
    return _with_defaults(record, schema)


def _problems(value: Any, schema: Mapping[str, Any], key: str) -> Iterator[str]:
    label = key or "the record"
    if "const" in schema and value != schema["const"]:
        yield f"{label} = {value!r}: expected {schema['const']!r}"
        return
    if "enum" in schema and value not in schema["enum"]:
        yield f"{label} = {value!r}: expected one of {'|'.join(schema['enum'])}"
        return
    expected = schema.get("type")
    if expected and not _is_type(value, expected):
        yield f"{label} = {value!r}: expected {expected}"
        return
    checker = _BY_TYPE.get(expected or "")
    if checker:
        yield from checker(value, schema, key)


def _is_type(value: Any, expected: str) -> bool:
    if isinstance(value, bool):
        return expected == "boolean"
    return isinstance(value, TYPES[expected])


def _object_problems(value: Mapping[str, Any], schema: Mapping[str, Any], key: str) -> Iterator[str]:
    for name in schema.get("required", ()):
        if name not in value:
            yield f"{_join(key, name)}: required field is missing"
    for name, item in value.items():
        item_schema = _property_schema(name, schema)
        if item_schema is None:
            yield f"{_join(key, name)}: unknown field"
        else:
            yield from _problems(item, item_schema, _join(key, name))


def _property_schema(name: str, schema: Mapping[str, Any]) -> Mapping[str, Any] | None:
    if name in schema.get("properties", {}):
        return schema["properties"][name]
    for pattern, item_schema in schema.get("patternProperties", {}).items():
        if re.search(pattern, name):
            return item_schema
    extra = schema.get("additionalProperties", True)
    if extra is False:
        return None
    return {} if extra is True else extra


def _array_problems(value: list[Any], schema: Mapping[str, Any], key: str) -> Iterator[str]:
    if len(value) < schema.get("minItems", 0):
        yield f"{key}: needs at least {schema['minItems']} item(s)"
    for number, item in enumerate(value):
        yield from _problems(item, schema.get("items", {}), f"{key}[{number}]")


def _string_problems(value: str, schema: Mapping[str, Any], key: str) -> Iterator[str]:
    if len(value) < schema.get("minLength", 0):
        yield f"{key}: must not be empty"
    elif "pattern" in schema and not re.search(schema["pattern"], value):
        yield f"{key} = {value!r}: does not match {schema['pattern']}"


def _number_problems(value: float, schema: Mapping[str, Any], key: str) -> Iterator[str]:
    if "minimum" in schema and value < schema["minimum"]:
        yield f"{key} = {value}: must be at least {schema['minimum']}"


_BY_TYPE: Mapping[str, Callable[[Any, Mapping[str, Any], str], Iterator[str]]] = {
    "object": _object_problems,
    "array": _array_problems,
    "string": _string_problems,
    "integer": _number_problems,
    "number": _number_problems,
}


def _with_defaults(value: Any, schema: Mapping[str, Any]) -> Any:
    if isinstance(value, dict):
        filled = dict(value)
        for name, item_schema in schema.get("properties", {}).items():
            if name not in filled and "default" in item_schema:
                filled[name] = copy.deepcopy(item_schema["default"])
        return {name: _with_defaults(item, _property_schema(name, schema) or {}) for name, item in filled.items()}
    if isinstance(value, list):
        return [_with_defaults(item, schema.get("items", {})) for item in value]
    return value


def _join(key: str, name: str) -> str:
    return f"{key}.{name}" if key else name
