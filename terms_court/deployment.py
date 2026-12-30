"""Studionet deployment metadata and on-chain hearing reads."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from terms_court.cases import load_case, resolve_case_material
from terms_court.genlayer_rpc import read_contract
from terms_court.simulator import _steps

ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENT_PATH = ROOT / "deployments" / "studionet.json"


def load_deployment() -> dict[str, Any]:
    return json.loads(DEPLOYMENT_PATH.read_text(encoding="utf-8"))


def _parse_view(payload: dict[str, Any]) -> Any:
    if not payload.get("ok"):
        raise RuntimeError(payload.get("error") or "; ".join(payload.get("errors") or ["contract read failed"]))
    result = payload.get("result")
    if isinstance(result, str):
        text = result.strip()
        if text.startswith("{") or text.startswith("["):
            return json.loads(text)
    return result


def read_onchain_hearing(case_id: str, *, network: str = "studionet", address: str | None = None) -> dict[str, Any]:
    deployment = load_deployment()
    case_meta = (deployment.get("cases") or {}).get(case_id)
    if not case_meta or not case_meta.get("agreement_id"):
        raise ValueError(f"No on-chain agreement is recorded for {case_id}")
    contract = address or deployment["contract_address"]
    agreement_id = str(case_meta["agreement_id"])
    verdict_view = _parse_view(read_contract(network, contract, "get_verdict", [agreement_id]))
    hashes_view = _parse_view(read_contract(network, contract, "get_evidence_hashes", [agreement_id]))
    chain_verdict = verdict_view.get("verdict") or {}
    if verdict_view.get("status") != "resolved" or not chain_verdict.get("outcome"):
        raise RuntimeError(f"Agreement {agreement_id} is not resolved on {network}")

    case = load_case(case_id)
    material = resolve_case_material(case, live_blocksee=case_id == "case-c")
    verdict = {
        "outcome": chain_verdict.get("outcome"),
        "refund_to_agent": chain_verdict.get("refund_to_agent"),
        "release_to_provider": chain_verdict.get("release_to_provider"),
        "accepted_hash_valid": chain_verdict.get("accepted_hash_valid"),
        "terms_swapped": chain_verdict.get("terms_swapped"),
        "jury": {
            "breached_clause_id": chain_verdict.get("breached_clause_id") or "",
            "verbatim_quote": chain_verdict.get("verbatim_quote") or "",
            "reasoning": chain_verdict.get("reasoning") or "",
        },
        "settlement_reasons": [
            chain_verdict.get("reasoning") or "Settled by the deployed Terms Court contract.",
        ],
    }
    return {
        "case": case,
        "mode": "studionet",
        "mode_label": (
            f"Studionet on-chain verdict from {contract} · agreement {agreement_id}. "
            "Validators fetched the terms and ran the jury."
        ),
        "material": {
            "accepted_hash": chain_verdict.get("fetched_accepted_hash") or material["accepted_hash"],
            "claimed_hash": chain_verdict.get("claimed_terms_hash") or material["claimed_hash"],
            "pinned_hash": case["accepted_terms_hash"],
            "directory_mode": "onchain",
            "accepted_terms": material["accepted_doc"],
            "claimed_terms": material["claimed_doc"],
            "blocksee": None,
        },
        "verdict": verdict,
        "steps": _steps(case, material, verdict, None),
        "expected_outcome": case["expected_outcome"],
        "matched_expectation": verdict["outcome"] == case["expected_outcome"],
        "onchain": {
            "network": network,
            "contract_address": contract,
            "agreement_id": agreement_id,
            "status": verdict_view.get("status"),
            "evidence_hashes": hashes_view,
            "transactions": case_meta,
            "chain_verdict": chain_verdict,
        },
    }
