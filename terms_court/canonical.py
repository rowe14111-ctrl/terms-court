"""RFC 8785 JSON Canonicalization Scheme (JCS) for Consenti documents.

Consenti hashes the canonical form of a terms document. A conforming publisher
serves that canonical form, so SHA-256 over the bytes as fetched is enough.
Directory signatures cover the canonical form of the directory with the
``signature`` member removed.
"""

from __future__ import annotations

import json
from typing import Any


def canonicalize(value: Any) -> str:
    """Return the RFC 8785 canonical JSON serialization of ``value``."""
    return _serialize(value)


def canonical_bytes(value: Any) -> bytes:
    return canonicalize(value).encode("utf-8")


def _serialize(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        return _serialize_float(value)
    if isinstance(value, list):
        return "[" + ",".join(_serialize(item) for item in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value.keys(), key=_utf16_key)
        parts = [
            json.dumps(key, ensure_ascii=False) + ":" + _serialize(value[key])
            for key in keys
        ]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"Cannot canonicalize value of type {type(value).__name__}")


def _utf16_key(key: str) -> bytes:
    if not isinstance(key, str):
        raise TypeError("JSON object keys must be strings")
    return key.encode("utf-16-be")


def _serialize_float(value: float) -> str:
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("NaN and Infinity are not valid JSON numbers")
    # Match ECMAScript NumberToString closely enough for Consenti documents,
    # which use integers, strings, booleans, and null rather than floats.
    rendered = json.dumps(value, ensure_ascii=False)
    if rendered.endswith(".0"):
        return rendered[:-2]
    return rendered
