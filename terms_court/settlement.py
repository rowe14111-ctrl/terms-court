"""Deterministic escrow settlement.

The AI jury reports findings. This module, not the model, decides who is paid.
The same rules are implemented inside ``contracts/terms_court.py``.
"""

from __future__ import annotations

from typing import Any


REFUND_AGENT = "REFUND_AGENT"
RELEASE_PROVIDER = "RELEASE_PROVIDER"
UNDETERMINED = "UNDETERMINED"


def quote_appears_in_terms(quote: str, terms_body: str) -> bool:
    needle = (quote or "").strip()
    if len(needle) < 12:
        return False
    return needle in (terms_body or "")


def clause_ids(terms_doc: dict[str, Any] | None) -> set[str]:
    if not terms_doc:
        return set()
    ids: set[str] = set()
    for clause in terms_doc.get("clauses") or []:
        clause_id = clause.get("id")
        if isinstance(clause_id, str) and clause_id:
            ids.add(clause_id)
    return ids


def settle(
    *,
    escrow_amount: int,
    accepted_hash_valid: bool,
    terms_swapped: bool,
    jury: dict[str, Any],
    accepted_terms_body: str,
    accepted_terms_doc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Derive the money decision from hash facts and a structured jury report."""
    if escrow_amount < 0:
        raise ValueError("escrow_amount must be non-negative")

    provider_breached = bool(jury.get("provider_breached"))
    jury_undetermined = bool(jury.get("undetermined"))
    clause_id = str(jury.get("breached_clause_id") or "")
    quote = str(jury.get("verbatim_quote") or "")
    quote_ok = quote_appears_in_terms(quote, accepted_terms_body)
    known_ids = clause_ids(accepted_terms_doc)
    clause_ok = (not clause_id) or (not known_ids) or (clause_id in known_ids)

    fabrication = False
    if provider_breached and (not quote_ok or not clause_ok):
        fabrication = True
        provider_breached = False
        jury_undetermined = True

    # A silent swap is a deterministic breach of the pinned acceptance.
    # Consenti versioning: a later revision does not rewrite an earlier acceptance.
    swap_breach = bool(terms_swapped) or (not accepted_hash_valid)

    if swap_breach or provider_breached:
        outcome = REFUND_AGENT
        refund = escrow_amount
        release = 0
    elif jury_undetermined:
        outcome = UNDETERMINED
        refund = 0
        release = 0
    else:
        outcome = RELEASE_PROVIDER
        refund = 0
        release = escrow_amount

    reasons: list[str] = []
    if not accepted_hash_valid:
        reasons.append(
            "The document now served at the accepted terms URL does not match the pinned SHA-256."
        )
    if terms_swapped:
        reasons.append(
            "The provider's claimed terms hash differs from the hash the agent accepted."
        )
    if fabrication:
        reasons.append(
            "The jury cited a quote or clause that is not in the accepted terms, so the breach finding was discarded."
        )
    if outcome == REFUND_AGENT and provider_breached and quote_ok:
        reasons.append(f"Accepted clause {clause_id or '(unspecified)'} was breached.")
    if outcome == RELEASE_PROVIDER:
        reasons.append("Hashes match the pinned acceptance and the jury found no breach.")
    if outcome == UNDETERMINED:
        reasons.append("The escrow stays locked because the record does not support a payout.")

    return {
        "outcome": outcome,
        "refund_to_agent": refund,
        "release_to_provider": release,
        "escrow_held": escrow_amount - refund - release,
        "accepted_hash_valid": accepted_hash_valid,
        "terms_swapped": terms_swapped,
        "provider_breached": provider_breached or swap_breach,
        "quote_verified": quote_ok if quote else False,
        "fabrication_blocked": fabrication,
        "settlement_reasons": reasons,
    }
