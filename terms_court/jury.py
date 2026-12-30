"""Deterministic local stand-in for the GenLayer AI jury.

Live Studionet adjudication uses the Intelligent Contract's LLM consensus.
Local simulation uses these rules so Cases A, B, and C stay reproducible
with zero keys. The settlement module still makes the money decision.
"""

from __future__ import annotations

import json
import re
from typing import Any


def _clause_map(terms_doc: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for clause in terms_doc.get("clauses") or []:
        clause_id = clause.get("id")
        if isinstance(clause_id, str):
            out[clause_id] = {
                "id": clause_id,
                "title": str(clause.get("title") or clause_id),
                "text": str(clause.get("text") or ""),
            }
    return out


def _first_sentence(text: str) -> str:
    parts = re.split(r"(?<=\.)\s+", text.strip())
    for part in parts:
        if len(part) >= 24:
            return part
    return text.strip()


def simulate_jury(
    *,
    accepted_terms_doc: dict[str, Any],
    evidence: str,
    terms_swapped: bool,
) -> dict[str, Any]:
    clauses = _clause_map(accepted_terms_doc)
    evidence_l = evidence.lower()
    checks = {
        "read_accepted_version_only": True,
        "ignored_later_revision": True,
        "delivery_checked": "delivery" in clauses,
        "fees_checked": "fees" in clauses,
        "retention_checked": "retention" in clauses,
        "versioning_checked": "versioning" in clauses,
    }

    findings: list[tuple[str, str]] = []

    delivery = clauses.get("delivery", {}).get("text", "")
    if "confidence" in delivery.lower() and "plain text dump is not delivery" in delivery.lower():
        has_confidence = "confidence" in evidence_l
        looks_like_json = "{" in evidence and "}" in evidence
        plain_dump = "plain text dump" in evidence_l or (
            "invoice" in evidence_l and not has_confidence
        )
        if plain_dump or not (has_confidence and looks_like_json):
            findings.append(("delivery", _quote_containing(delivery, "plain text dump is not delivery")))

    fees = clauses.get("fees", {}).get("text", "")
    if "submitting an acceptance of these terms are free" in fees.lower():
        charged_for_acceptance = (
            "charged" in evidence_l
            and "acceptance" in evidence_l
            and ("usd 1.00" in evidence_l or "$1" in evidence_l or "1.00" in evidence_l)
        )
        if charged_for_acceptance:
            findings.append(
                (
                    "fees",
                    "Signing, verifying, and submitting an acceptance of these terms are free.",
                )
            )

    retention = clauses.get("retention", {}).get("text", "")
    if "must delete" in retention.lower() or "must not retain" in retention.lower():
        retained = ("retained" in evidence_l or "retention" in evidence_l) and (
            "no retention" not in evidence_l and "did not retain" not in evidence_l
        )
        if retained:
            findings.append(("retention", _quote_containing(retention, "must not retain")))

    versioning = clauses.get("versioning", {}).get("text", "")
    if terms_swapped and versioning:
        findings.append(
            (
                "versioning",
                _quote_containing(
                    versioning,
                    "A revision does not alter, replace, or apply to any acceptance already recorded against an earlier version.",
                ),
            )
        )

    if not findings:
        compliant_delivery = "confidence" in evidence_l and "deleted" in evidence_l
        if compliant_delivery or "no retention" in evidence_l:
            return {
                "provider_breached": False,
                "undetermined": False,
                "breached_clause_id": "",
                "verbatim_quote": "",
                "checks": checks,
                "reasoning": "The delivery evidence matches the accepted clauses. No later revision was applied.",
                "jury_mode": "local_simulation",
            }
        return {
            "provider_breached": False,
            "undetermined": True,
            "breached_clause_id": "",
            "verbatim_quote": "",
            "checks": checks,
            "reasoning": "The evidence does not clearly show compliance or a breach of the accepted terms.",
            "jury_mode": "local_simulation",
        }

    clause_id, quote = findings[0]
    # Prefer the delivery breach for the demo quote when both swap and delivery fail.
    for preferred in ("delivery", "fees", "retention", "versioning"):
        for found_id, found_quote in findings:
            if found_id == preferred:
                clause_id, quote = found_id, found_quote
                break
        else:
            continue
        break

    return {
        "provider_breached": True,
        "undetermined": False,
        "breached_clause_id": clause_id,
        "verbatim_quote": quote,
        "checks": checks,
        "reasoning": (
            f"Judged only against the accepted terms. Clause {clause_id} was breached. "
            "A later revision cannot rewrite that acceptance."
        ),
        "findings": [{"clause_id": item[0], "quote": item[1]} for item in findings],
        "jury_mode": "local_simulation",
    }


def _quote_containing(text: str, snippet: str) -> str:
    if snippet and snippet in text:
        # Return the sentence that contains the snippet when possible.
        for sentence in re.split(r"(?<=\.)\s+", text):
            if snippet in sentence:
                return sentence.strip()
        return snippet
    return _first_sentence(text)


def parse_terms(body: str | bytes | dict[str, Any]) -> dict[str, Any]:
    if isinstance(body, dict):
        return body
    if isinstance(body, bytes):
        body = body.decode("utf-8")
    return json.loads(body)
