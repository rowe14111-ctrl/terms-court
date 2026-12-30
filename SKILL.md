---
name: terms-court
description: Decide which terms an agent actually accepted, then settle the dispute. Use when a user mentions terms acceptance, Consenti, Blocksee, `.well-known/agreements.json`, a terms hash, a silent terms swap, bait-and-switch terms, Internet Court, GenLayer adjudication, escrow refund, or "which terms did I agree to" — even if they never say Terms Court. Pins a Consenti SHA-256 at acceptance, verifies Blocksee's live directory and ES256 signature, files a dispute, and reads a Terms Court verdict. Not legal advice, not a payment rail, and not a substitute for the Consenti acceptance skill.
---

# Terms Court

Payment rails move value. Consenti records which terms were accepted.
Terms Court answers the question that remains when a provider later points at a
different document:

```text
Which terms did I actually accept, and did the provider breach that version?
```

A later Consenti revision does not alter an acceptance already recorded against
an earlier hash. Terms Court pins that hash, fetches the documents, and lets
GenLayer settle the escrow.

This skill is compatible with the Internet Court package at
`https://github.com/internet-court/internet-court-skill`. Load
`vendored/blocksee/consenti-agreements/SKILL.md` for acceptance mechanics and
`integrations/genlayer-intelligent-contracts/SKILL.md` for the judgment layer.
Terms Court is the dispute path that binds those two records together.

## Trust level

Run this flow at Internet Court's **Adjudicated** level:

- **Guarded**: the agent pins `accepted_terms_hash` and the test escrow is locked
  in the Intelligent Contract before delivery.
- **Adjudicated**: GenLayer is the named judge. The contract fetches the terms,
  recomputes SHA-256, asks validators to read the accepted clauses, and only
  then releases or refunds the escrow.

Do not treat a provider's current website copy as the accepted terms.

## Guardrails

- Never invent a terms hash. Compute SHA-256 over the bytes you fetched.
- Never treat a later revision as binding on an earlier acceptance.
- A missing directory signature is a finding. A present signature that fails
  verification is a stop.
- Local simulation is labeled as simulation. Do not report it as a Studionet
  transaction.
- No mainnet funds. No paid API keys. Test units only.
- Do not give legal conclusions about enforceability.

## Reproduce the demo

From the repository root:

```bash
python3 -m pip install -r requirements.txt
python3 scripts/terms_court_cli.py verify-blocksee
python3 scripts/terms_court_cli.py pin --terms fixtures/demo/agent-terms-v1.json
python3 scripts/terms_court_cli.py run-case case-a --offline
python3 scripts/terms_court_cli.py run-case case-b --offline
python3 scripts/terms_court_cli.py run-case case-c
```

Interactive UI, including the same three cases:

```bash
./scripts/run.sh
```

Then open `http://127.0.0.1:8787`.

## 1. Verify a Consenti directory

Live Blocksee endpoints, free and unauthenticated:

```text
https://blocksee.co/.well-known/agreements.json
https://blocksee.co/.well-known/agreements/agent-terms-v3.json
https://blocksee.co/.well-known/did.json
```

```bash
python3 scripts/terms_court_cli.py verify-blocksee
```

The verifier:

1. Fetches the directory, the terms document, and the DID.
2. Recomputes raw SHA-256 of the terms bytes and checks `terms_hash`.
3. Canonicalizes the directory with the `signature` member removed (RFC 8785).
4. Verifies ES256 over that payload with the P-256 key in `did.json`.
5. Rejects a tampered copy of the directory.

If the live host is unreachable, use the recorded fixture:

```bash
python3 scripts/terms_court_cli.py verify-blocksee --offline
```

Any other publisher:

```bash
python3 scripts/terms_court_cli.py verify-directory \
  --directory https://example.com/.well-known/agreements.json \
  --did https://example.com/.well-known/did.json
```

## 2. Pin an acceptance hash

```bash
python3 scripts/terms_court_cli.py pin --terms fixtures/demo/agent-terms-v1.json
```

Store the returned `accepted_terms_hash`. That pin is the document the court
will read later, even if the publisher advertises a new version.

On a deployed contract, call `create_agreement` with:

- buyer / agent id
- provider id
- accepted terms URL
- Consenti directory URL
- pinned `accepted_terms_hash`
- the accepted terms body whose SHA-256 matches that pin
- test escrow amount
- a short statement of the job

## 3. File a dispute

Call `file_dispute` with:

- `agreement_id`
- the provider's claimed terms URL, if it differs from the accepted URL
- the claimed terms body when you already fetched it
- delivery or behavior evidence

Case B evidence is a silent v1 to v2 swap plus a plain-text dump.
Case C evidence is a charge for submitting a Blocksee acceptance, which the
accepted fees clause says is free.

## 4. Adjudicate and inspect the verdict

On GenLayer, `adjudicate(agreement_id)`:

1. Fetches the accepted terms, claimed terms, and directory inside GenVM.
2. Recomputes raw SHA-256.
3. Sets `accepted_hash_valid` and `terms_swapped`.
4. Asks validators, under `prompt_comparative`, to judge only the accepted
   clauses and to quote one sentence verbatim.
5. Settles in contract code: `REFUND_AGENT`, `RELEASE_PROVIDER`, or
   `UNDETERMINED`.

View methods: `get_agreement`, `get_accepted_terms`, `get_verdict`,
`get_evidence_hashes`, `list_agreements`.

Local inspection of the same three cases:

```bash
python3 scripts/terms_court_cli.py run-case case-b --offline
```

Expected local outcomes:

| Case | What happened | Outcome |
| --- | --- | --- |
| A | v1 hash matches, JSON delivery with confidence, document deleted | `RELEASE_PROVIDER` |
| B | Provider claims v2; v1 delivery clause quoted | `REFUND_AGENT` |
| C | Live or recorded Blocksee v3 hash matches; fees clause quoted | `REFUND_AGENT` |

## Networks

| Network | RPC | Chain ID |
| --- | --- | --- |
| Studionet | `https://studio.genlayer.com/api` | 61999 |
| Studio Next | `https://studio-next.genlayer.com/api` | 61997 |

Deploy `contracts/terms_court.py` with the GenLayer CLI. The web UI can read a
configured contract address. Reviewers who have no Studio account should stay
in local simulation.
