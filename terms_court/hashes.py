"""SHA-256 helpers shared by the verifier, simulator, and tests."""

from __future__ import annotations

import hashlib


def sha256_hex(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def normalize_terms_hash(value: str) -> str:
    text = (value or "").strip().lower()
    if text.startswith("sha256:"):
        text = text[7:]
    if len(text) != 64 or any(ch not in "0123456789abcdef" for ch in text):
        raise ValueError(f"Not a SHA-256 terms hash: {value!r}")
    return text


def format_terms_hash(digest_hex: str) -> str:
    return "sha256:" + normalize_terms_hash(digest_hex)


def hashes_equal(left: str, right: str) -> bool:
    try:
        return normalize_terms_hash(left) == normalize_terms_hash(right)
    except ValueError:
        return False
