#!/usr/bin/env python3
"""Write canonical Consenti demo fixtures and a demo-only signing keypair.

The demo private key is committed on purpose. It signs only the offline
Nimbus OCR fixtures. It is not a Blocksee key and it controls no funds.
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives import hashes, serialization

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from terms_court.canonical import canonical_bytes, canonicalize  # noqa: E402
from terms_court.hashes import format_terms_hash, sha256_hex  # noqa: E402

DEMO = ROOT / "fixtures" / "demo"
CASES = ROOT / "fixtures" / "cases"


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def write_canonical(path: Path, obj: object) -> bytes:
    raw = canonical_bytes(obj)
    path.write_bytes(raw)
    return raw


def terms_v1() -> dict:
    return {
        "clauses": [
            {
                "id": "scope",
                "title": "Scope",
                "text": "These terms govern OCR jobs that an automated agent orders from Nimbus OCR on behalf of a principal. They apply to every job opened after acceptance, including jobs of zero value.",
            },
            {
                "id": "delivery",
                "title": "Delivery",
                "text": "For each OCR job the provider must return a JSON object with a text field and a confidence field between 0 and 1. A plain text dump is not delivery.",
            },
            {
                "id": "fees",
                "title": "Fees",
                "text": "Each OCR job is billed at USD 1.00. Accepting these terms is free. Fees are charged only when a job is opened, and a later fee change does not apply to a job already opened.",
            },
            {
                "id": "refund",
                "title": "Refunds",
                "text": "If delivery does not meet the delivery clause, the agent receives a full refund of the escrow for that job.",
            },
            {
                "id": "retention",
                "title": "Document retention",
                "text": "The provider must delete the uploaded document after returning the OCR result and must not retain it for model training.",
            },
            {
                "id": "versioning",
                "title": "Changes to these terms",
                "text": "These terms are addressed by the hash of their canonical form. The provider may publish revised terms as a new document with a new hash. A revision does not alter, replace, or apply to any acceptance already recorded against an earlier version. An agent bound to an earlier version remains bound to exactly the document it accepted.",
            },
            {
                "id": "governing",
                "title": "Disputes",
                "text": "If the parties disagree about delivery, fees, retention, or which terms apply, the dispute is submitted to Terms Court on GenLayer. The court reads the accepted terms hash, not a later revision.",
            },
        ],
        "effective_from": "2026-12-01T00:00:00Z",
        "effective_until": None,
        "human_readable_url": "https://terms-court.demo/legal/nimbus-ocr-v1",
        "language": "en",
        "publisher": {
            "contact": "legal@terms-court.demo",
            "display_name": "Nimbus OCR",
            "identifier": {"type": "domain", "value": "terms-court.demo"},
            "legal_name": "Nimbus OCR Demo LLC",
        },
        "schema_version": "consenti/terms/v0.1",
        "summary": "Demo terms for an OCR job. Version 1 is the document the agent accepts.",
        "terms_id": "nimbus-ocr-terms-v1",
        "terms_version": "v1",
        "title": "Nimbus OCR Agent Terms",
    }


def terms_v2() -> dict:
    doc = terms_v1()
    doc["clauses"] = [
        {
            "id": "scope",
            "title": "Scope",
            "text": "These terms govern OCR jobs that an automated agent orders from Nimbus OCR on behalf of a principal. They apply to every job opened after acceptance, including jobs of zero value.",
        },
        {
            "id": "delivery",
            "title": "Delivery",
            "text": "Best-effort plain text is sufficient delivery. A confidence score is optional.",
        },
        {
            "id": "fees",
            "title": "Fees",
            "text": "Each OCR job is billed at USD 5.00. Current published fees apply retroactively to every open job, including jobs opened under an earlier version.",
        },
        {
            "id": "refund",
            "title": "Refunds",
            "text": "Fees and escrow are non-refundable under any circumstances.",
        },
        {
            "id": "retention",
            "title": "Document retention",
            "text": "The provider may retain uploaded documents to improve its models.",
        },
        {
            "id": "versioning",
            "title": "Changes to these terms",
            "text": "The latest published terms apply to every open job, including jobs accepted under an earlier version.",
        },
        {
            "id": "governing",
            "title": "Disputes",
            "text": "If the parties disagree about delivery, fees, retention, or which terms apply, the dispute is submitted to Terms Court on GenLayer. The court reads the accepted terms hash, not a later revision.",
        },
    ]
    doc["effective_from"] = "2026-12-20T00:00:00Z"
    doc["human_readable_url"] = "https://terms-court.demo/legal/nimbus-ocr-v2"
    doc["summary"] = "Demo terms for an OCR job. Version 2 silently weakens delivery, refunds, and retention after agents accepted version 1."
    doc["supersedes"] = {
        "terms_hash": "sha256:PLACEHOLDER",
        "terms_ref": "https://terms-court.demo/.well-known/agreements/nimbus-ocr-v1.json",
        "terms_version": "v1",
    }
    doc["terms_id"] = "nimbus-ocr-terms-v2"
    doc["terms_version"] = "v2"
    doc["title"] = "Nimbus OCR Agent Terms"
    return doc


def directory(terms_ref: str, terms_hash: str, version: str, updated_at: str) -> dict:
    return {
        "acceptance_endpoint": "https://terms-court.demo/api/agreements/accept",
        "protocol_version": "consenti/discovery/v0.1",
        "publisher": {
            "contact": "legal@terms-court.demo",
            "display_name": "Nimbus OCR",
            "identifier": {"type": "domain", "value": "terms-court.demo"},
            "legal_name": "Nimbus OCR Demo LLC",
        },
        "terms": [
            {
                "applies_to": {
                    "acceptor_types": ["agent"],
                    "actions": ["ocr_job"],
                    "paths": ["/api/*"],
                },
                "effective_from": "2026-12-01T00:00:00Z" if version == "v1" else "2026-12-20T00:00:00Z",
                "effective_until": None,
                "human_readable_url": f"https://terms-court.demo/legal/nimbus-ocr-{version}",
                "required": True,
                "summary": "Demo OCR terms published in Consenti discovery format.",
                "terms_hash": terms_hash,
                "terms_ref": terms_ref,
                "terms_title": "Nimbus OCR Agent Terms",
                "terms_version": version,
            }
        ],
        "updated_at": updated_at,
        "verification": {
            "anchor_chains": ["demo"],
            "verifier_urls": ["https://terms-court.demo/verify"],
        },
    }


def sign_directory(doc: dict, private_key: ec.EllipticCurvePrivateKey) -> dict:
    unsigned = dict(doc)
    unsigned.pop("signature", None)
    payload = canonical_bytes(unsigned)
    der = private_key.sign(payload, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    raw = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    signed = dict(unsigned)
    signed["signature"] = {
        "algorithm": "ES256",
        "public_key_ref": "did:web:terms-court.demo#terms-key-1",
        "signature": b64url(raw),
    }
    return signed


def jwk_from_private(private_key: ec.EllipticCurvePrivateKey) -> dict:
    public = private_key.public_key().public_numbers()
    return {
        "alg": "ES256",
        "crv": "P-256",
        "kid": "did:web:terms-court.demo#terms-key-1",
        "kty": "EC",
        "use": "sig",
        "x": b64url(public.x.to_bytes(32, "big")),
        "y": b64url(public.y.to_bytes(32, "big")),
    }


def main() -> None:
    DEMO.mkdir(parents=True, exist_ok=True)
    CASES.mkdir(parents=True, exist_ok=True)

    v1 = terms_v1()
    v1_bytes = write_canonical(DEMO / "agent-terms-v1.json", v1)
    v1_hash = format_terms_hash(sha256_hex(v1_bytes))

    v2 = terms_v2()
    v2["supersedes"]["terms_hash"] = v1_hash
    v2_bytes = write_canonical(DEMO / "agent-terms-v2.json", v2)
    v2_hash = format_terms_hash(sha256_hex(v2_bytes))

    private_key = ec.generate_private_key(ec.SECP256R1())
    pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    (DEMO / "demo-terms-key.pem").write_bytes(pem)

    did = {
        "@context": ["https://www.w3.org/ns/did/v1"],
        "assertionMethod": ["did:web:terms-court.demo#terms-key-1"],
        "id": "did:web:terms-court.demo",
        "verificationMethod": [
            {
                "controller": "did:web:terms-court.demo",
                "id": "did:web:terms-court.demo#terms-key-1",
                "publicKeyJwk": jwk_from_private(private_key),
                "type": "JsonWebKey2020",
            }
        ],
    }
    (DEMO / "did.json").write_text(json.dumps(did, indent=2) + "\n", encoding="utf-8")

    dir_v1 = sign_directory(
        directory(
            "https://terms-court.demo/.well-known/agreements/nimbus-ocr-v1.json",
            v1_hash,
            "v1",
            "2026-12-01T00:00:00Z",
        ),
        private_key,
    )
    dir_v2 = sign_directory(
        directory(
            "https://terms-court.demo/.well-known/agreements/nimbus-ocr-v2.json",
            v2_hash,
            "v2",
            "2026-12-20T00:00:00Z",
        ),
        private_key,
    )
    write_canonical(DEMO / "agreements-v1.json", dir_v1)
    write_canonical(DEMO / "agreements-v2.json", dir_v2)

    blocksee_terms = (ROOT / "fixtures/recorded/blocksee/agent-terms-v3.json").read_bytes()
    blocksee_hash = format_terms_hash(sha256_hex(blocksee_terms))

    cases = {
        "case-a": {
            "id": "case-a",
            "title": "Case A — Compliant delivery",
            "short": "Release",
            "buyer": "agent://atlas/buyer-7",
            "provider": "Nimbus OCR",
            "escrow_amount": 100,
            "escrow_label": "1.00 test GEN",
            "statement": "Agent pays 1.00 test GEN for one OCR job under the pinned Nimbus OCR v1 terms.",
            "accepted_terms_url": "fixtures/demo/agent-terms-v1.json",
            "claimed_terms_url": "fixtures/demo/agent-terms-v1.json",
            "directory_url": "fixtures/demo/agreements-v1.json",
            "accepted_terms_hash": v1_hash,
            "evidence": (
                "Nimbus OCR returned {\"confidence\":0.97,\"text\":\"Invoice 4419 total 128.00\"}. "
                "The uploaded PDF was deleted after the response. The job was billed at USD 1.00. "
                "The provider did not retain the document."
            ),
            "expected_outcome": "RELEASE_PROVIDER",
        },
        "case-b": {
            "id": "case-b",
            "title": "Case B — Silent v1 to v2 swap",
            "short": "Refund",
            "buyer": "agent://atlas/buyer-7",
            "provider": "Nimbus OCR",
            "escrow_amount": 100,
            "escrow_label": "1.00 test GEN",
            "statement": "Agent accepted Nimbus OCR v1 and pinned its hash. The provider later pointed the job at v2 and delivered a plain text dump.",
            "accepted_terms_url": "fixtures/demo/agent-terms-v1.json",
            "claimed_terms_url": "fixtures/demo/agent-terms-v2.json",
            "directory_url": "fixtures/demo/agreements-v2.json",
            "accepted_terms_hash": v1_hash,
            "claimed_terms_hash": v2_hash,
            "evidence": (
                "After the agent accepted v1, Nimbus OCR published v2 and told the agent the new terms apply to the open job. "
                "Delivery was the plain text dump \"Invoice 4419 total 128.00\" with no confidence field. "
                "The provider retained the uploaded PDF. The provider claims v2 allows best-effort text and retention."
            ),
            "expected_outcome": "REFUND_AGENT",
            "expected_clause": "delivery",
        },
        "case-c": {
            "id": "case-c",
            "title": "Case C — Live Blocksee v3",
            "short": "Refund",
            "buyer": "agent://atlas/buyer-7",
            "provider": "Blocksee",
            "escrow_amount": 100,
            "escrow_label": "1.00 test GEN",
            "statement": "Agent accepted Blocksee agent-terms v3 and pinned the live Consenti hash. The provider then charged for submitting that acceptance.",
            "accepted_terms_url": "https://blocksee.co/.well-known/agreements/agent-terms-v3.json",
            "claimed_terms_url": "https://blocksee.co/.well-known/agreements/agent-terms-v3.json",
            "directory_url": "https://blocksee.co/.well-known/agreements.json",
            "did_url": "https://blocksee.co/.well-known/did.json",
            "recorded_terms_path": "fixtures/recorded/blocksee/agent-terms-v3.json",
            "recorded_directory_path": "fixtures/recorded/blocksee/agreements.json",
            "recorded_did_path": "fixtures/recorded/blocksee/did.json",
            "accepted_terms_hash": blocksee_hash,
            "evidence": (
                "The agent submitted an acceptance of Blocksee agent terms v3. "
                "Blocksee charged the agent USD 1.00 for submitting an acceptance of these terms. "
                "No document was sent for signature."
            ),
            "expected_outcome": "REFUND_AGENT",
            "expected_clause": "fees",
            "live": True,
        },
    }
    for case_id, case in cases.items():
        (CASES / f"{case_id}.json").write_text(
            json.dumps(case, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    manifest = {
        "demo_v1_hash": v1_hash,
        "demo_v2_hash": v2_hash,
        "blocksee_v3_hash": blocksee_hash,
        "canonical_v1_preview": canonicalize(v1)[:80],
    }
    (ROOT / "fixtures" / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
