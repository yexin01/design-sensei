"""A small JSON Schema (draft-07 subset) validator using only the standard library.

It implements the keywords the Design Sensei schemas use and refuses to run a
schema that uses a validation keyword, ``type`` or ``format`` it does not
implement (or a malformed keyword value, or a circular ``$ref``), raising
``SchemaError``, so a constraint is never silently skipped. The same ``*.schema.json`` files remain valid for any
full JSON Schema implementation (editors, CI, third-party tools).
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Dict, List, Optional, Tuple, Union

# Keywords that only annotate and never constrain.
_ANNOTATIONS = {
    "$schema", "$id", "$comment", "title", "description", "default", "examples",
    "definitions", "$defs", "deprecated", "readOnly", "writeOnly",
}
_VALIDATION = {
    "$ref", "type", "enum", "const", "pattern", "minLength", "maxLength", "format",
    "minimum", "maximum", "minItems", "maxItems", "uniqueItems", "items",
    "required", "properties", "additionalProperties", "patternProperties",
    "allOf", "anyOf", "oneOf",
}

_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}

_FORMATS = ("uri", "date")
_URI_RE = re.compile(r"^https?://[^\s/$.?#][^\s]*\Z")
# Expected Python type of the keyword values that are checked for shape.
_SHAPES: Dict[str, Union[type, Tuple[type, ...]]] = {
    "required": list, "enum": list, "allOf": list, "anyOf": list, "oneOf": list,
    "properties": dict, "patternProperties": dict, "definitions": dict, "$defs": dict,
    "minLength": int, "maxLength": int, "minItems": int, "maxItems": int,
    "minimum": (int, float), "maximum": (int, float),
    "items": (dict, bool), "additionalProperties": (dict, bool), "pattern": str, "$ref": str,
}


class SchemaError(ValueError):
    """The schema itself is unsupported or malformed."""


def _resolve_ref(ref: str, root: Dict[str, Any]) -> Any:
    if not ref.startswith("#"):
        raise SchemaError("only local $ref values are supported: %s" % ref)
    node = root  # type: Any
    for part in [p for p in ref[1:].split("/") if p != ""]:
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise SchemaError("unresolvable $ref %s" % ref)
        node = node[part]
    return node


def _type_name(value: Any) -> str:
    for name in ("null", "boolean", "integer", "number", "string", "array", "object"):
        if _TYPE_CHECKS[name](value):
            return name
    return type(value).__name__


def _compile(pattern: str) -> "re.Pattern[str]":
    """Compile a schema pattern. A final ``$`` means end of string, as in ECMA-262 (not "before a last newline")."""
    head = pattern[:-1]
    if pattern.endswith("$") and (len(head) - len(head.rstrip("\\"))) % 2 == 0:
        pattern = head + r"\Z"
    return re.compile(pattern)


def _same(a: Any, b: Any) -> bool:
    """JSON equality: unlike ``==``, ``true`` is not ``1``."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, list) or isinstance(b, list):
        return isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and all(map(_same, a, b))
    if isinstance(a, dict) or isinstance(b, dict):
        return isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return bool(a == b)


def _key(value: Any) -> Any:
    """A hashable stand-in for a JSON value, equal to another exactly when ``_same`` says so."""
    if isinstance(value, bool):
        return ("boolean", value)
    if isinstance(value, (int, float)):
        return ("number", value)
    if isinstance(value, list):
        return ("array", tuple(map(_key, value)))
    if isinstance(value, dict):
        return ("object", frozenset((k, _key(v)) for k, v in value.items()))
    return (type(value).__name__, value)


def _keyword_problems(schema: Dict[str, Any]) -> List[str]:
    """Everything about one schema node (not its children) that this validator cannot honour."""
    problems = ["unsupported keyword '%s'" % k for k in schema if k not in _ANNOTATIONS and k not in _VALIDATION]
    for key, shape in _SHAPES.items():
        if key in schema and not isinstance(schema[key], shape):
            problems.append("keyword '%s' has an invalid value %r" % (key, schema[key]))
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not types:
            problems.append("'type' is an empty list")
        problems.extend("unsupported type %r" % t for t in types if not (isinstance(t, str) and t in _TYPE_CHECKS))
    if "format" in schema and schema["format"] not in _FORMATS:
        problems.append("unsupported format %r (supported: %s)" % (schema["format"], ", ".join(_FORMATS)))
    patterns = [schema["pattern"]] if isinstance(schema.get("pattern"), str) else []
    if isinstance(schema.get("patternProperties"), dict):
        patterns += list(schema["patternProperties"])
    for pattern in patterns:
        try:
            _compile(pattern)
        except re.error as exc:
            problems.append("invalid regular expression %r (%s)" % (pattern, exc))
    return problems


def _check_format(fmt: str, value: str) -> Optional[str]:
    if fmt == "uri":
        return None if _URI_RE.match(value) else "is not a valid http(s) URL"
    if fmt == "date":
        try:
            datetime.datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            return "is not a valid YYYY-MM-DD date"
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            return "is not a valid YYYY-MM-DD date"
    return None


def check_schema(schema: Any, path: str = "$") -> List[str]:
    """Walk a whole schema and report keywords and values this validator does not implement."""
    if schema is True or not isinstance(schema, dict):
        return []
    problems = ["%s: %s" % (path, p) for p in _keyword_problems(schema)]
    for key, value in schema.items():
        if key in ("properties", "patternProperties", "definitions", "$defs") and isinstance(value, dict):
            for name, sub in value.items():
                problems.extend(check_schema(sub, "%s.%s.%s" % (path, key, name)))
        elif key in ("items", "additionalProperties") and isinstance(value, dict):
            problems.extend(check_schema(value, "%s.%s" % (path, key)))
        elif key in ("allOf", "anyOf", "oneOf") and isinstance(value, list):
            for idx, sub in enumerate(value):
                problems.extend(check_schema(sub, "%s.%s[%d]" % (path, key, idx)))
    return problems


def validate(instance: Any, schema: Union[Dict[str, Any], bool], root: Optional[Dict[str, Any]] = None, path: str = "$",
             _refs: "frozenset[Tuple[str, str]]" = frozenset()) -> List[str]:
    """Return a list of human-readable error strings (empty when valid)."""
    if schema is True or schema == {}:
        return []
    if schema is False:
        return ["%s: no value is allowed here" % path]
    if not isinstance(schema, dict):
        raise SchemaError("schema at %s must be an object" % path)
    root = root if root is not None else schema
    unsupported = _keyword_problems(schema)
    if unsupported:
        raise SchemaError("unsupported schema at %s: %s" % (path, "; ".join(sorted(unsupported))))

    def check(value: Any, sub: Any, where: str) -> List[str]:
        return validate(value, sub, root, where, _refs)

    if "$ref" in schema:
        ref = schema["$ref"]
        if (ref, path) in _refs:  # the same reference again without moving into the instance
            raise SchemaError("circular $ref %s at %s" % (ref, path))
        return validate(instance, _resolve_ref(ref, root), root, path, _refs | {(ref, path)})

    errors = []  # type: List[str]

    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_TYPE_CHECKS[t](instance) for t in types):
            return ["%s: expected %s, got %s" % (path, " or ".join(types), _type_name(instance))]
    if "enum" in schema and not any(_same(instance, e) for e in schema["enum"]):
        errors.append("%s: %r is not one of %s" % (path, instance, ", ".join(repr(e) for e in schema["enum"])))
    if "const" in schema and not _same(instance, schema["const"]):
        errors.append("%s: must equal %r" % (path, schema["const"]))

    if isinstance(instance, str):
        if "pattern" in schema and not _compile(schema["pattern"]).search(instance):
            errors.append("%s: %r does not match pattern %s" % (path, instance, schema["pattern"]))
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append("%s: must be at least %d characters" % (path, schema["minLength"]))
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append("%s: must be at most %d characters" % (path, schema["maxLength"]))
        if "format" in schema:
            problem = _check_format(schema["format"], instance)
            if problem:
                errors.append("%s: %r %s" % (path, instance, problem))

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append("%s: must be >= %s" % (path, schema["minimum"]))
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append("%s: must be <= %s" % (path, schema["maximum"]))

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append("%s: needs at least %d item(s)" % (path, schema["minItems"]))
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append("%s: allows at most %d item(s)" % (path, schema["maxItems"]))
        if schema.get("uniqueItems"):
            seen = set()  # type: set
            for item in instance:  # a set, not pairwise: an untrusted config can hold a very long list
                key = _key(item)
                if key in seen:
                    errors.append("%s: duplicate item %r" % (path, item))
                seen.add(key)
        if "items" in schema:
            for idx, item in enumerate(instance):
                errors.extend(check(item, schema["items"], "%s[%d]" % (path, idx)))

    if isinstance(instance, dict):
        for name in schema.get("required", []):
            if name not in instance:
                errors.append("%s: missing required field '%s'" % (path, name))
        props = schema.get("properties", {})
        patterns = schema.get("patternProperties", {})
        for key, value in instance.items():
            child = "%s.%s" % (path, key)
            matched = False
            if key in props:
                matched = True
                errors.extend(check(value, props[key], child))
            for pattern, sub in patterns.items():
                if _compile(pattern).search(key):
                    matched = True
                    errors.extend(check(value, sub, child))
            if not matched:
                extra = schema.get("additionalProperties", True)
                if extra is False:
                    errors.append("%s: unknown field '%s'" % (path, key))
                elif isinstance(extra, dict):
                    errors.extend(check(value, extra, child))

    if "allOf" in schema:
        for sub in schema["allOf"]:
            errors.extend(check(instance, sub, path))
    if "anyOf" in schema:
        if not any(not check(instance, sub, path) for sub in schema["anyOf"]):
            errors.append("%s: does not match any allowed shape" % path)
    if "oneOf" in schema:
        matches = sum(1 for sub in schema["oneOf"] if not check(instance, sub, path))
        if matches != 1:
            errors.append("%s: must match exactly one allowed shape (matched %d)" % (path, matches))
    return errors
