"""A documented subset of JSON Schema for capability arguments and structured output.

Supported dialects (``$schema``, optional): draft 2020-12 and draft-07; the subset below
behaves the same in both. Any other ``$schema`` value is refused at load time.

Validation keywords: ``type`` (string or list of: object, array, string, integer, number,
boolean, null), ``properties``, ``required``, ``additionalProperties`` (boolean or schema),
``items`` (one schema), ``enum``, ``const``, ``minimum``, ``maximum``, ``exclusiveMinimum``,
``exclusiveMaximum`` (numbers), ``minLength``, ``maxLength``, ``pattern`` (Python ``re``
search), ``minItems``, ``maxItems``.

Annotations accepted and ignored: ``title``, ``description``, ``examples``, ``default``.
Every other keyword raises :class:`SchemaError` before anything runs.
"""
from __future__ import annotations

import re
from typing import Any, Mapping

from .errors import SchemaError

DIALECTS = {
    "https://json-schema.org/draft/2020-12/schema",
    "http://json-schema.org/draft-07/schema#",
    "http://json-schema.org/draft-07/schema",
}
TYPES = {"object", "array", "string", "integer", "number", "boolean", "null"}
VALIDATION = {"type", "properties", "required", "additionalProperties", "items", "enum", "const",
              "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "minLength",
              "maxLength", "pattern", "minItems", "maxItems"}
ANNOTATIONS = {"title", "description", "examples", "default"}


def check_schema(schema: Any, *, where: str = "schema", root: bool = True) -> None:
    if not isinstance(schema, Mapping):
        raise SchemaError(f"{where}: must be an object")
    for key, val in schema.items():
        if key == "$schema":
            if not root:
                raise SchemaError(f"{where}: $schema is allowed only at the root")
            if val not in DIALECTS:
                raise SchemaError(f"{where}: unsupported $schema {val!r}; supported: {sorted(DIALECTS)}")
            continue
        if key in ANNOTATIONS:
            continue
        if key not in VALIDATION:
            raise SchemaError(f"{where}: unsupported keyword {key!r}")
    t = schema.get("type")
    if t is not None:
        ts = [t] if isinstance(t, str) else t
        if not isinstance(ts, list) or not ts or any(x not in TYPES for x in ts):
            raise SchemaError(f"{where}.type: must be one of {sorted(TYPES)} or a list of them")
    props = schema.get("properties")
    if props is not None:
        if not isinstance(props, Mapping):
            raise SchemaError(f"{where}.properties: must be an object")
        for k, sub in props.items():
            check_schema(sub, where=f"{where}.properties.{k}", root=False)
    req = schema.get("required")
    if req is not None and (not isinstance(req, list) or not all(isinstance(x, str) for x in req)):
        raise SchemaError(f"{where}.required: must be a list of strings")
    ap = schema.get("additionalProperties")
    if ap is not None and not isinstance(ap, bool):
        check_schema(ap, where=f"{where}.additionalProperties", root=False)
    if "items" in schema:
        check_schema(schema["items"], where=f"{where}.items", root=False)
    if "enum" in schema and not isinstance(schema["enum"], list):
        raise SchemaError(f"{where}.enum: must be a list")
    for k in ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum"):
        if k in schema and (isinstance(schema[k], bool) or not isinstance(schema[k], (int, float))):
            raise SchemaError(f"{where}.{k}: must be a number")
    for k in ("minLength", "maxLength", "minItems", "maxItems"):
        if k in schema and (isinstance(schema[k], bool) or not isinstance(schema[k], int) or schema[k] < 0):
            raise SchemaError(f"{where}.{k}: must be a non-negative integer")
    if "pattern" in schema:
        try:
            re.compile(schema["pattern"])
        except (re.error, TypeError) as e:
            raise SchemaError(f"{where}.pattern: invalid regular expression ({e})") from None


def _type_ok(value: Any, t: str) -> bool:
    if t == "null":
        return value is None
    if t == "boolean":
        return isinstance(value, bool)
    if t == "integer":
        return isinstance(value, int) and not isinstance(value, bool) or (
            isinstance(value, float) and value.is_integer())
    if t == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if t == "string":
        return isinstance(value, str)
    if t == "array":
        return isinstance(value, list)
    if t == "object":
        return isinstance(value, dict)
    return False


def validate(value: Any, schema: Mapping, path: str = "$") -> list[str]:
    """Return a list of human-readable problems (empty when valid)."""
    errs: list[str] = []
    t = schema.get("type")
    if t is not None:
        ts = [t] if isinstance(t, str) else t
        if not any(_type_ok(value, x) for x in ts):
            return [f"{path}: expected {' or '.join(ts)}, got {type(value).__name__}"]
    if "const" in schema and value != schema["const"]:
        errs.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: must be one of {schema['enum']!r}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{path}: must be >= {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{path}: must be <= {schema['maximum']}")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            errs.append(f"{path}: must be > {schema['exclusiveMinimum']}")
        if "exclusiveMaximum" in schema and value >= schema["exclusiveMaximum"]:
            errs.append(f"{path}: must be < {schema['exclusiveMaximum']}")
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errs.append(f"{path}: shorter than {schema['minLength']} characters")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errs.append(f"{path}: longer than {schema['maxLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: does not match pattern {schema['pattern']!r}")
    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for i, item in enumerate(value):
                errs.extend(validate(item, schema["items"], f"{path}[{i}]"))
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in value:
                errs.append(f"{path}: missing required property {k!r}")
        ap = schema.get("additionalProperties", True)
        for k, v in value.items():
            if k in props:
                errs.extend(validate(v, props[k], f"{path}.{k}"))
            elif ap is False:
                errs.append(f"{path}: unexpected property {k!r}")
            elif isinstance(ap, Mapping):
                errs.extend(validate(v, ap, f"{path}.{k}"))
    return errs
