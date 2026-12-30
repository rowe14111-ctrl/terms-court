import json
from pathlib import Path

from terms_court.canonical import canonicalize
from terms_court.consenti import (
    BLOCKSEE_V3_HASH,
    parse_json_bytes,
    verify_blocksee,
    verify_directory_bundle,
    verify_directory_signature,
    verify_terms_bytes,
)
from terms_court.hashes import sha256_hex

ROOT = Path(__file__).resolve().parents[1]


def test_blocksee_recorded_hash_matches_published_pin():
    raw = (ROOT / "fixtures/recorded/blocksee/agent-terms-v3.json").read_bytes()
    check = verify_terms_bytes(raw, BLOCKSEE_V3_HASH)
    assert check["raw_match"] is True
    assert check["served_canonical_form"] is True
    assert check["sha256"] == BLOCKSEE_V3_HASH
    assert sha256_hex(raw) == "d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56"


def test_blocksee_recorded_es256_and_did():
    result = verify_blocksee(live=False)
    assert result["ok"] is True
    assert result["mode"] == "recorded"
    assert result["signature"]["status"] == "verified"
    assert result["signature"]["tamper_rejected"] is True
    assert result["terms_version"] == "v3"


def test_blocksee_live_or_recorded_verification():
    result = verify_blocksee(live=True)
    assert result["ok"] is True
    assert result["pinned_hash_match"] is True
    assert result["signature"]["verified"] is True
    assert result["computed_hash"] == BLOCKSEE_V3_HASH


def test_tampered_directory_signature_fails():
    directory = parse_json_bytes((ROOT / "fixtures/recorded/blocksee/agreements.json").read_bytes())
    did = parse_json_bytes((ROOT / "fixtures/recorded/blocksee/did.json").read_bytes())
    directory["updated_at"] = "1970-01-01T00:00:00Z"
    result = verify_directory_signature(
        directory,
        did,
        directory_url="https://blocksee.co/.well-known/agreements.json",
    )
    assert result["verified"] is False
    assert result["status"] == "failed"


def test_demo_v1_v2_hashes_differ_and_directories_verify():
    v1 = verify_directory_bundle(
        directory_source="fixtures/demo/agreements-v1.json",
        terms_source="fixtures/demo/agent-terms-v1.json",
        did_source="fixtures/demo/did.json",
    )
    v2 = verify_directory_bundle(
        directory_source="fixtures/demo/agreements-v2.json",
        terms_source="fixtures/demo/agent-terms-v2.json",
        did_source="fixtures/demo/did.json",
    )
    assert v1["ok"] is True
    assert v2["ok"] is True
    assert v1["computed_hash"] != v2["computed_hash"]
    v1_doc = json.loads((ROOT / "fixtures/demo/agent-terms-v1.json").read_text())
    v2_doc = json.loads((ROOT / "fixtures/demo/agent-terms-v2.json").read_text())
    v1_delivery = next(c["text"] for c in v1_doc["clauses"] if c["id"] == "delivery")
    v2_delivery = next(c["text"] for c in v2_doc["clauses"] if c["id"] == "delivery")
    assert "plain text dump is not delivery" in v1_delivery
    assert "Best-effort plain text is sufficient" in v2_delivery
    # Fixtures are stored in canonical form.
    assert canonicalize(v1_doc).encode() == (ROOT / "fixtures/demo/agent-terms-v1.json").read_bytes()
