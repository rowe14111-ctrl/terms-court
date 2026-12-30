"""Live and offline Consenti verification for Blocksee and demo fixtures."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

from terms_court.canonical import canonical_bytes
from terms_court.hashes import format_terms_hash, hashes_equal, sha256_hex

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "TermsCourt/1.0 (+https://internetcourt.org; Consenti verifier)"

BLOCKSEE_DIRECTORY = "https://blocksee.co/.well-known/agreements.json"
BLOCKSEE_TERMS_V3 = "https://blocksee.co/.well-known/agreements/agent-terms-v3.json"
BLOCKSEE_DID = "https://blocksee.co/.well-known/did.json"
BLOCKSEE_V3_HASH = "sha256:d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56"


class FetchError(RuntimeError):
    pass


def fetch_bytes(url: str, timeout: float = 20.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise FetchError(f"Failed to fetch {url}: {exc}") from exc


def load_source(source: str, timeout: float = 20.0) -> bytes:
    if source.startswith("http://") or source.startswith("https://"):
        return fetch_bytes(source, timeout=timeout)
    path = Path(source)
    if not path.is_absolute():
        path = ROOT / source
    return path.read_bytes()


def parse_json_bytes(raw: bytes) -> Any:
    return json.loads(raw.decode("utf-8"))


def b64url_decode(value: str) -> bytes:
    padding = "=" * ((4 - len(value) % 4) % 4)
    return base64.urlsafe_b64decode(value + padding)


def verify_terms_bytes(raw: bytes, expected_hash: str) -> dict[str, Any]:
    digest = sha256_hex(raw)
    canonical_digest = None
    canonical_match = False
    parsed = None
    parse_error = None
    try:
        parsed = parse_json_bytes(raw)
        canonical_digest = sha256_hex(canonical_bytes(parsed))
        canonical_match = canonical_digest == digest
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
        parse_error = str(exc)
    return {
        "sha256": format_terms_hash(digest),
        "expected_hash": format_terms_hash(expected_hash) if expected_hash else "",
        "raw_match": hashes_equal(digest, expected_hash) if expected_hash else False,
        "canonical_sha256": format_terms_hash(canonical_digest) if canonical_digest else "",
        "served_canonical_form": canonical_match,
        "byte_length": len(raw),
        "parse_error": parse_error,
        "document": parsed,
    }


def _public_key_from_jwk(jwk: dict[str, Any]) -> ec.EllipticCurvePublicKey:
    if jwk.get("kty") != "EC" or jwk.get("crv") != "P-256":
        raise ValueError("DID key must be an EC P-256 JWK")
    x = int.from_bytes(b64url_decode(jwk["x"]), "big")
    y = int.from_bytes(b64url_decode(jwk["y"]), "big")
    return ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()


def find_verification_method(did_doc: dict[str, Any], key_ref: str) -> dict[str, Any]:
    for method in did_doc.get("verificationMethod") or []:
        if method.get("id") == key_ref:
            return method
    raise ValueError(f"DID document has no verification method {key_ref}")


def verify_directory_signature(
    directory: dict[str, Any],
    did_doc: dict[str, Any],
    *,
    directory_url: str = "",
) -> dict[str, Any]:
    signature = directory.get("signature")
    if not signature:
        return {
            "status": "absent",
            "verified": False,
            "reason": "Directory has no signature block.",
        }
    if signature.get("algorithm") != "ES256":
        return {
            "status": "failed",
            "verified": False,
            "reason": f"Unsupported signature algorithm {signature.get('algorithm')!r}.",
        }

    key_ref = str(signature.get("public_key_ref") or "")
    did_id = str(did_doc.get("id") or "")
    if directory_url:
        host = urlparse(directory_url).hostname or ""
        expected_did = f"did:web:{host}"
        if did_id != expected_did:
            return {
                "status": "failed",
                "verified": False,
                "reason": f"DID id {did_id!r} does not match directory host {host!r}.",
            }
        if not key_ref.startswith(expected_did + "#"):
            return {
                "status": "failed",
                "verified": False,
                "reason": "public_key_ref is not bound to the directory domain.",
            }

    try:
        method = find_verification_method(did_doc, key_ref)
        public_key = _public_key_from_jwk(method["publicKeyJwk"])
        raw_sig = b64url_decode(signature["signature"])
        if len(raw_sig) != 64:
            raise ValueError("ES256 signature must be 64-byte raw r||s")
        r = int.from_bytes(raw_sig[:32], "big")
        s = int.from_bytes(raw_sig[32:], "big")
        unsigned = dict(directory)
        unsigned.pop("signature", None)
        payload = canonical_bytes(unsigned)
        public_key.verify(encode_dss_signature(r, s), payload, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError, KeyError, TypeError) as exc:
        return {
            "status": "failed",
            "verified": False,
            "reason": f"ES256 verification failed: {exc}",
            "public_key_ref": key_ref,
        }

    # Negative check: a verifier that accepts a tampered directory is not a verifier.
    tampered = dict(directory)
    tampered["updated_at"] = "1970-01-01T00:00:00Z"
    tampered_unsigned = dict(tampered)
    tampered_unsigned.pop("signature", None)
    tamper_rejected = False
    try:
        public_key.verify(
            encode_dss_signature(r, s),
            canonical_bytes(tampered_unsigned),
            ec.ECDSA(hashes.SHA256()),
        )
    except InvalidSignature:
        tamper_rejected = True

    if not tamper_rejected:
        return {
            "status": "failed",
            "verified": False,
            "reason": "Tampered directory was not rejected.",
            "public_key_ref": key_ref,
        }

    return {
        "status": "verified",
        "verified": True,
        "reason": "ES256 signature matches the DID P-256 key over the canonical directory.",
        "public_key_ref": key_ref,
        "did": did_id,
        "tamper_rejected": True,
        "canonical_sha256": format_terms_hash(sha256_hex(payload)),
    }


def verify_directory_bundle(
    *,
    directory_source: str,
    terms_source: str | None = None,
    did_source: str | None = None,
    expected_hash: str | None = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    directory_raw = load_source(directory_source, timeout=timeout)
    directory = parse_json_bytes(directory_raw)
    entry = (directory.get("terms") or [None])[0]
    if not entry:
        raise ValueError("Directory lists no terms")

    terms_url = terms_source or entry["terms_ref"]
    advertised_hash = entry["terms_hash"]
    pinned = expected_hash or advertised_hash
    terms_raw = load_source(terms_url, timeout=timeout)
    terms_check = verify_terms_bytes(terms_raw, pinned)

    did_check = None
    if did_source:
        did_raw = load_source(did_source, timeout=timeout)
        did_doc = parse_json_bytes(did_raw)
        did_check = verify_directory_signature(
            directory,
            did_doc,
            directory_url=directory_source if directory_source.startswith("http") else "",
        )

    advertised_match = hashes_equal(terms_check["sha256"], advertised_hash)
    pinned_match = hashes_equal(terms_check["sha256"], pinned)
    return {
        "directory_source": directory_source,
        "terms_source": terms_url,
        "did_source": did_source,
        "publisher": directory.get("publisher"),
        "protocol_version": directory.get("protocol_version"),
        "terms_version": entry.get("terms_version"),
        "terms_title": entry.get("terms_title"),
        "advertised_hash": advertised_hash,
        "pinned_hash": format_terms_hash(pinned),
        "computed_hash": terms_check["sha256"],
        "advertised_hash_match": advertised_match,
        "pinned_hash_match": pinned_match,
        "served_canonical_form": terms_check["served_canonical_form"],
        "signature": did_check,
        "terms_document": terms_check["document"],
        "directory": directory,
        "ok": bool(advertised_match and pinned_match and (did_check is None or did_check["verified"])),
    }


def verify_blocksee(*, live: bool = True, timeout: float = 20.0) -> dict[str, Any]:
    if live:
        try:
            result = verify_directory_bundle(
                directory_source=BLOCKSEE_DIRECTORY,
                terms_source=BLOCKSEE_TERMS_V3,
                did_source=BLOCKSEE_DID,
                expected_hash=BLOCKSEE_V3_HASH,
                timeout=timeout,
            )
            result["mode"] = "live"
            result["recorded_fallback"] = False
            return result
        except FetchError as exc:
            fallback_reason = str(exc)
    else:
        fallback_reason = "live fetch disabled"

    result = verify_directory_bundle(
        directory_source="fixtures/recorded/blocksee/agreements.json",
        terms_source="fixtures/recorded/blocksee/agent-terms-v3.json",
        did_source="fixtures/recorded/blocksee/did.json",
        expected_hash=BLOCKSEE_V3_HASH,
        timeout=timeout,
    )
    # Recorded files were fetched from blocksee.co; bind the DID check to that host.
    directory = result["directory"]
    did_doc = parse_json_bytes(load_source("fixtures/recorded/blocksee/did.json"))
    result["signature"] = verify_directory_signature(
        directory,
        did_doc,
        directory_url=BLOCKSEE_DIRECTORY,
    )
    result["ok"] = bool(
        result["advertised_hash_match"]
        and result["pinned_hash_match"]
        and result["signature"]["verified"]
    )
    result["mode"] = "recorded"
    result["recorded_fallback"] = True
    result["fallback_reason"] = fallback_reason
    result["directory_source"] = BLOCKSEE_DIRECTORY
    result["terms_source"] = BLOCKSEE_TERMS_V3
    result["did_source"] = BLOCKSEE_DID
    return result
