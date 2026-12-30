"""Load the three preset cases and resolve their terms sources."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from terms_court.consenti import (
    BLOCKSEE_DID,
    FetchError,
    load_source,
    parse_json_bytes,
    verify_blocksee,
)
from terms_court.hashes import format_terms_hash, sha256_hex

ROOT = Path(__file__).resolve().parents[1]
CASE_IDS = ("case-a", "case-b", "case-c")


def load_case(case_id: str) -> dict[str, Any]:
    path = ROOT / "fixtures" / "cases" / f"{case_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Unknown case {case_id}")
    return json.loads(path.read_text(encoding="utf-8"))


def list_cases() -> list[dict[str, Any]]:
    return [load_case(case_id) for case_id in CASE_IDS]


def resolve_case_material(case: dict[str, Any], *, live_blocksee: bool = True) -> dict[str, Any]:
    accepted_raw = _load_terms(case["accepted_terms_url"], case, live_blocksee=live_blocksee, role="accepted")
    claimed_raw = _load_terms(case["claimed_terms_url"], case, live_blocksee=live_blocksee, role="claimed")
    directory_raw, directory_mode = _load_directory(case, live_blocksee=live_blocksee)
    blocksee = None
    if case.get("live"):
        blocksee = verify_blocksee(live=live_blocksee)
    return {
        "accepted_raw": accepted_raw,
        "claimed_raw": claimed_raw,
        "directory_raw": directory_raw,
        "directory_mode": directory_mode,
        "accepted_doc": parse_json_bytes(accepted_raw),
        "claimed_doc": parse_json_bytes(claimed_raw),
        "accepted_hash": format_terms_hash(sha256_hex(accepted_raw)),
        "claimed_hash": format_terms_hash(sha256_hex(claimed_raw)),
        "blocksee": blocksee,
    }


def _load_terms(source: str, case: dict[str, Any], *, live_blocksee: bool, role: str) -> bytes:
    if source.startswith("http") and case.get("live"):
        if live_blocksee:
            try:
                return load_source(source)
            except FetchError:
                recorded = case.get("recorded_terms_path")
                if recorded:
                    return load_source(recorded)
                raise
        return load_source(case["recorded_terms_path"])
    return load_source(source)


def _load_directory(case: dict[str, Any], *, live_blocksee: bool) -> tuple[bytes, str]:
    source = case["directory_url"]
    if source.startswith("http") and case.get("live"):
        if live_blocksee:
            try:
                return load_source(source), "live"
            except FetchError:
                return load_source(case["recorded_directory_path"]), "recorded"
        return load_source(case["recorded_directory_path"]), "recorded"
    return load_source(source), "fixture"
