"""Local Terms Court runner that mirrors the Intelligent Contract lifecycle."""

from __future__ import annotations

import json
from typing import Any

from terms_court.cases import load_case, resolve_case_material
from terms_court.consenti import parse_json_bytes, verify_directory_signature, load_source
from terms_court.hashes import format_terms_hash, hashes_equal, sha256_hex
from terms_court.jury import simulate_jury
from terms_court.settlement import settle

_STORE: dict[str, dict[str, Any]] = {}
_NEXT_ID = 1


def reset_store() -> None:
    global _NEXT_ID
    _STORE.clear()
    _NEXT_ID = 1


def create_agreement(payload: dict[str, Any]) -> dict[str, Any]:
    global _NEXT_ID
    accepted_body = payload["accepted_terms_body"]
    if isinstance(accepted_body, dict):
        accepted_body = json.dumps(accepted_body, separators=(",", ":"), sort_keys=True)
    computed = format_terms_hash(sha256_hex(accepted_body.encode("utf-8")))
    pinned = payload["accepted_terms_hash"]
    if not hashes_equal(computed, pinned):
        raise ValueError(
            f"accepted_terms_body hash {computed} does not match pinned hash {pinned}"
        )
    agreement_id = str(_NEXT_ID)
    _NEXT_ID += 1
    record = {
        "agreement_id": agreement_id,
        "status": "active",
        "buyer": payload["buyer"],
        "provider": payload["provider"],
        "accepted_terms_url": payload["accepted_terms_url"],
        "consenti_directory_url": payload["consenti_directory_url"],
        "accepted_terms_hash": pinned if pinned.startswith("sha256:") else "sha256:" + pinned,
        "accepted_terms_body": accepted_body,
        "accepted_body_hash": computed,
        "escrow_amount": int(payload["escrow_amount"]),
        "statement": payload.get("statement") or "",
        "claimed_terms_url": "",
        "claimed_terms_body": "",
        "evidence": "",
        "evidence_hash": "",
        "verdict": None,
    }
    _STORE[agreement_id] = record
    return _public(record)


def file_dispute(payload: dict[str, Any]) -> dict[str, Any]:
    record = _require(payload["agreement_id"])
    if record["status"] not in ("active", "disputed"):
        raise ValueError("Agreement is not open for dispute")
    claimed_body = payload.get("claimed_terms_body") or ""
    if isinstance(claimed_body, dict):
        claimed_body = json.dumps(claimed_body, separators=(",", ":"), sort_keys=True)
    record["claimed_terms_url"] = payload.get("claimed_terms_url") or record["accepted_terms_url"]
    record["claimed_terms_body"] = claimed_body
    record["evidence"] = payload["evidence"]
    record["evidence_hash"] = format_terms_hash(sha256_hex(payload["evidence"]))
    record["status"] = "disputed"
    return _public(record)


def adjudicate(agreement_id: str, *, fetched_accepted_body: str | None = None) -> dict[str, Any]:
    record = _require(agreement_id)
    if record["status"] != "disputed":
        raise ValueError("No dispute to adjudicate")

    stored_hash = format_terms_hash(sha256_hex(record["accepted_terms_body"].encode("utf-8")))
    stored_valid = hashes_equal(stored_hash, record["accepted_terms_hash"])

    live_body = fetched_accepted_body if fetched_accepted_body is not None else record["accepted_terms_body"]
    live_hash = format_terms_hash(sha256_hex(live_body.encode("utf-8")))
    accepted_hash_valid = hashes_equal(live_hash, record["accepted_terms_hash"]) and stored_valid

    claimed_body = record["claimed_terms_body"] or live_body
    claimed_hash = format_terms_hash(sha256_hex(claimed_body.encode("utf-8")))
    terms_swapped = not hashes_equal(claimed_hash, record["accepted_terms_hash"])

    accepted_doc = parse_json_bytes(record["accepted_terms_body"].encode("utf-8"))
    jury = simulate_jury(
        accepted_terms_doc=accepted_doc,
        evidence=record["evidence"],
        terms_swapped=terms_swapped or not accepted_hash_valid,
    )
    money = settle(
        escrow_amount=record["escrow_amount"],
        accepted_hash_valid=accepted_hash_valid,
        terms_swapped=terms_swapped,
        jury=jury,
        accepted_terms_body=record["accepted_terms_body"],
        accepted_terms_doc=accepted_doc,
    )
    verdict = {
        "agreement_id": agreement_id,
        "mode": "local_simulation",
        "jury": jury,
        "accepted_terms_hash": record["accepted_terms_hash"],
        "fetched_accepted_hash": live_hash,
        "claimed_terms_hash": claimed_hash,
        "evidence_hash": record["evidence_hash"],
        "accepted_hash_valid": accepted_hash_valid,
        "terms_swapped": terms_swapped,
        **money,
    }
    record["verdict"] = verdict
    record["status"] = "resolved"
    record["settlement"] = money["outcome"]
    return verdict


def get_agreement(agreement_id: str) -> dict[str, Any]:
    return _public(_require(agreement_id))


def run_case(case_id: str, *, live_blocksee: bool = True) -> dict[str, Any]:
    case = load_case(case_id)
    material = resolve_case_material(case, live_blocksee=live_blocksee)
    reset_store()
    agreement = create_agreement(
        {
            "buyer": case["buyer"],
            "provider": case["provider"],
            "accepted_terms_url": case["accepted_terms_url"],
            "consenti_directory_url": case["directory_url"],
            "accepted_terms_hash": case["accepted_terms_hash"],
            "accepted_terms_body": material["accepted_raw"].decode("utf-8"),
            "escrow_amount": case["escrow_amount"],
            "statement": case["statement"],
        }
    )
    file_dispute(
        {
            "agreement_id": agreement["agreement_id"],
            "claimed_terms_url": case["claimed_terms_url"],
            "claimed_terms_body": material["claimed_raw"].decode("utf-8"),
            "evidence": case["evidence"],
        }
    )
    # Hash check uses the bytes currently served at the accepted URL.
    # For Cases A and B that is the pinned fixture. For Case B the claimed
    # document is v2, which is the swap. The accepted fixture itself is unchanged.
    verdict = adjudicate(
        agreement["agreement_id"],
        fetched_accepted_body=material["accepted_raw"].decode("utf-8"),
    )

    signature = None
    if case.get("live") and material.get("blocksee"):
        signature = material["blocksee"].get("signature")
    elif case["directory_url"].startswith("fixtures/"):
        directory = parse_json_bytes(material["directory_raw"])
        did_doc = parse_json_bytes(load_source("fixtures/demo/did.json"))
        signature = verify_directory_signature(directory, did_doc)

    steps = _steps(case, material, verdict, signature)
    return {
        "case": case,
        "mode": "local_simulation",
        "mode_label": "Deterministic local simulation — not a Studionet transaction",
        "material": {
            "accepted_hash": material["accepted_hash"],
            "claimed_hash": material["claimed_hash"],
            "pinned_hash": case["accepted_terms_hash"],
            "directory_mode": material["directory_mode"],
            "accepted_terms": material["accepted_doc"],
            "claimed_terms": material["claimed_doc"],
            "blocksee": _public_blocksee(material.get("blocksee")),
        },
        "agreement": get_agreement(agreement["agreement_id"]),
        "verdict": verdict,
        "signature": signature,
        "steps": steps,
        "expected_outcome": case["expected_outcome"],
        "matched_expectation": verdict["outcome"] == case["expected_outcome"],
    }


def run_custom(payload: dict[str, Any]) -> dict[str, Any]:
    accepted_body = payload["accepted_terms_body"]
    claimed_body = payload.get("claimed_terms_body") or accepted_body
    pinned = payload.get("accepted_terms_hash") or format_terms_hash(sha256_hex(accepted_body))
    reset_store()
    agreement = create_agreement(
        {
            "buyer": payload.get("buyer") or "agent://custom/buyer",
            "provider": payload.get("provider") or "custom-provider",
            "accepted_terms_url": payload.get("accepted_terms_url") or "custom://accepted",
            "consenti_directory_url": payload.get("consenti_directory_url") or "custom://directory",
            "accepted_terms_hash": pinned,
            "accepted_terms_body": accepted_body,
            "escrow_amount": int(payload.get("escrow_amount") or 100),
            "statement": payload.get("statement") or "Custom Terms Court dispute",
        }
    )
    file_dispute(
        {
            "agreement_id": agreement["agreement_id"],
            "claimed_terms_url": payload.get("claimed_terms_url") or "custom://claimed",
            "claimed_terms_body": claimed_body,
            "evidence": payload["evidence"],
        }
    )
    verdict = adjudicate(agreement["agreement_id"], fetched_accepted_body=accepted_body)
    return {
        "mode": "local_simulation",
        "mode_label": "Deterministic local simulation — not a Studionet transaction",
        "agreement": get_agreement(agreement["agreement_id"]),
        "verdict": verdict,
    }


def _steps(case, material, verdict, signature) -> list[dict[str, Any]]:
    pinned = case["accepted_terms_hash"]
    return [
        {
            "n": 1,
            "title": "Agent accepts pinned terms hash",
            "detail": f"{case['buyer']} pins {pinned}",
            "ok": hashes_equal(material["accepted_hash"], pinned),
        },
        {
            "n": 2,
            "title": "Provider swaps terms or breaches a clause",
            "detail": case["evidence"],
            "ok": True,
        },
        {
            "n": 3,
            "title": "SHA-256 check",
            "detail": (
                "Hash mismatch: claimed terms are not the accepted document."
                if verdict["terms_swapped"] or not verdict["accepted_hash_valid"]
                else "Fetched terms match the pinned acceptance hash."
            ),
            "ok": not verdict["terms_swapped"] and verdict["accepted_hash_valid"],
            "alert": verdict["terms_swapped"] or not verdict["accepted_hash_valid"],
        },
        {
            "n": 4,
            "title": "AI jury quotes the accepted clause",
            "detail": verdict["jury"].get("verbatim_quote")
            or verdict["jury"].get("reasoning"),
            "ok": True,
        },
        {
            "n": 5,
            "title": "Escrow settlement",
            "detail": (
                f"{verdict['outcome']}: refund {verdict['refund_to_agent']} / "
                f"release {verdict['release_to_provider']}"
            ),
            "ok": verdict["outcome"] == case["expected_outcome"],
        },
    ]


def _public(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "agreement_id": record["agreement_id"],
        "status": record["status"],
        "buyer": record["buyer"],
        "provider": record["provider"],
        "accepted_terms_url": record["accepted_terms_url"],
        "consenti_directory_url": record["consenti_directory_url"],
        "accepted_terms_hash": record["accepted_terms_hash"],
        "escrow_amount": record["escrow_amount"],
        "statement": record["statement"],
        "claimed_terms_url": record["claimed_terms_url"],
        "evidence": record["evidence"],
        "evidence_hash": record["evidence_hash"],
        "verdict": record["verdict"],
    }


def _public_blocksee(result: dict[str, Any] | None) -> dict[str, Any] | None:
    if not result:
        return None
    return {
        "mode": result.get("mode"),
        "ok": result.get("ok"),
        "computed_hash": result.get("computed_hash"),
        "advertised_hash": result.get("advertised_hash"),
        "pinned_hash_match": result.get("pinned_hash_match"),
        "signature": result.get("signature"),
        "terms_version": result.get("terms_version"),
        "recorded_fallback": result.get("recorded_fallback"),
    }


def _require(agreement_id: str) -> dict[str, Any]:
    record = _STORE.get(str(agreement_id))
    if not record:
        raise KeyError(f"Unknown agreement {agreement_id}")
    return record
