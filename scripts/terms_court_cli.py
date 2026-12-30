#!/usr/bin/env python3
"""Agent CLI for Terms Court.

Examples
--------
  python3 scripts/terms_court_cli.py verify-blocksee
  python3 scripts/terms_court_cli.py pin --terms fixtures/demo/agent-terms-v1.json
  python3 scripts/terms_court_cli.py run-case case-b
  python3 scripts/terms_court_cli.py run-case case-c --offline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from terms_court.consenti import load_source, verify_blocksee, verify_directory_bundle  # noqa: E402
from terms_court.hashes import format_terms_hash, sha256_hex  # noqa: E402
from terms_court.simulator import run_case  # noqa: E402


def cmd_verify_blocksee(args: argparse.Namespace) -> int:
    result = verify_blocksee(live=not args.offline)
    print(json.dumps(_strip_docs(result), indent=2))
    return 0 if result.get("ok") else 1


def cmd_verify_directory(args: argparse.Namespace) -> int:
    result = verify_directory_bundle(
        directory_source=args.directory,
        terms_source=args.terms,
        did_source=args.did,
        expected_hash=args.hash,
    )
    print(json.dumps(_strip_docs(result), indent=2))
    return 0 if result.get("ok") else 1


def cmd_pin(args: argparse.Namespace) -> int:
    raw = load_source(args.terms)
    digest = format_terms_hash(sha256_hex(raw))
    print(
        json.dumps(
            {
                "terms": args.terms,
                "accepted_terms_hash": digest,
                "byte_length": len(raw),
                "note": "Pin this hash at acceptance. A later revision does not replace it.",
            },
            indent=2,
        )
    )
    return 0


def cmd_run_case(args: argparse.Namespace) -> int:
    result = run_case(args.case_id, live_blocksee=not args.offline)
    summary = {
        "case_id": args.case_id,
        "mode": result["mode"],
        "outcome": result["verdict"]["outcome"],
        "expected_outcome": result["expected_outcome"],
        "matched_expectation": result["matched_expectation"],
        "accepted_hash_valid": result["verdict"]["accepted_hash_valid"],
        "terms_swapped": result["verdict"]["terms_swapped"],
        "breached_clause_id": result["verdict"]["jury"].get("breached_clause_id"),
        "verbatim_quote": result["verdict"]["jury"].get("verbatim_quote"),
        "refund_to_agent": result["verdict"]["refund_to_agent"],
        "release_to_provider": result["verdict"]["release_to_provider"],
    }
    print(json.dumps(summary, indent=2))
    return 0 if result["matched_expectation"] else 1


def _strip_docs(result: dict) -> dict:
    cleaned = dict(result)
    cleaned.pop("terms_document", None)
    cleaned.pop("directory", None)
    return cleaned


def main() -> int:
    parser = argparse.ArgumentParser(description="Terms Court agent CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    verify = sub.add_parser("verify-blocksee", help="Verify live Blocksee Consenti directory, hash, and ES256 signature")
    verify.add_argument("--offline", action="store_true", help="Use the recorded Blocksee fixture")
    verify.set_defaults(func=cmd_verify_blocksee)

    directory = sub.add_parser("verify-directory", help="Verify any Consenti directory")
    directory.add_argument("--directory", required=True)
    directory.add_argument("--terms")
    directory.add_argument("--did")
    directory.add_argument("--hash")
    directory.set_defaults(func=cmd_verify_directory)

    pin = sub.add_parser("pin", help="Compute and pin a terms SHA-256")
    pin.add_argument("--terms", required=True)
    pin.set_defaults(func=cmd_pin)

    run = sub.add_parser("run-case", help="Run a preset case in local simulation")
    run.add_argument("case_id", choices=["case-a", "case-b", "case-c"])
    run.add_argument("--offline", action="store_true")
    run.set_defaults(func=cmd_run_case)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
