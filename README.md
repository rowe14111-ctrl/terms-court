# Terms Court

**Which terms did I actually accept?**

Repository: [https://github.com/rowe14111-ctrl/terms-court](https://github.com/rowe14111-ctrl/terms-court)

Demo videos:

- Landscape: [video/terms-court-case-b-1920x1080.mp4](video/terms-court-case-b-1920x1080.mp4) · [GitHub](https://github.com/rowe14111-ctrl/terms-court/blob/main/video/terms-court-case-b-1920x1080.mp4)
- Vertical: [video/terms-court-case-b-1080x1920.mp4](video/terms-court-case-b-1080x1920.mp4) · [GitHub](https://github.com/rowe14111-ctrl/terms-court/blob/main/video/terms-court-case-b-1080x1920.mp4)

Terms Court is an Internet Court Partner Demo Lab entry (mission 101) that
binds three layers:

- **Blocksee / Consenti** publishes hash-addressed agent terms and a signed
  discovery directory.
- **Internet Court** supplies the Adjudicated trust level: escrow plus a named
  judge chosen before funds move.
- **GenLayer** fetches those documents inside GenVM, recomputes SHA-256, and
  runs an LLM validator jury that must quote the accepted clause.

The demo question is concrete. An agent accepts a pinned terms hash. The
provider later swaps to a quieter revision, or breaches a clause in the
accepted version. The court reads the document that was accepted, not the
document the provider prefers now.

## Architecture

```text
Agent                         Provider                      Terms Court
  |                              |                               |
  |-- GET /.well-known/agreements.json                           |
  |-- GET terms document                                         |
  |-- SHA-256 pin accepted_terms_hash                            |
  |-- create_agreement(pin, escrow) ---------------------------->|
  |                              |-- deliver / swap terms        |
  |-- file_dispute(claimed URL, evidence) ---------------------->|
  |                              |                               |
  |                              |     GenVM fetch + SHA-256     |
  |                              |     AI jury on accepted text  |
  |                              |     contract settlement       |
  |<-- REFUND_AGENT / RELEASE_PROVIDER / UNDETERMINED -----------|
```

```text
fixtures/          Consenti demo v1/v2 + recorded Blocksee v3
contracts/         GenLayer Intelligent Contract
terms_court/       verifier, local simulator, HTTP API
web/               interactive demo
scripts/           CLI and one-command runner
SKILL.md           agent procedure
```

### What the contract actually does

`contracts/terms_court.py` is a GenLayer Intelligent Contract:

1. `create_agreement` stores the buyer, provider, accepted terms URL, Consenti
   directory URL, pinned hash, accepted body, and test escrow.
2. `file_dispute` stores the provider's claimed terms URL and the evidence.
3. `adjudicate`:
   - **Deterministic:** `gl.nondet.web.get` fetches the accepted document,
     claimed document, and directory. The contract recomputes raw SHA-256 and
     sets `accepted_hash_valid` and `terms_swapped`. Validators agree on those
     hashes with `gl.eq_principle.strict_eq`.
   - **Subjective:** validators re-run the jury prompt under
     `gl.eq_principle.prompt_comparative`. The jury may read only the accepted
     clauses. Consenti's versioning rule is in the prompt: a revision does not
     alter an acceptance already recorded against an earlier version. The
     output names the breached clause and quotes it verbatim.
   - **Deterministic settlement:** contract code, not the model, checks that
     the quote appears in the accepted body and then pays `REFUND_AGENT`,
     `RELEASE_PROVIDER`, or `UNDETERMINED`.

A hash mismatch or a silent swap refunds the agent even if the provider cites
the newer document.

## One-command local run

```bash
./scripts/run.sh
```

Open [http://127.0.0.1:8787](http://127.0.0.1:8787).

The default mode is **deterministic local simulation**. It needs no wallet, no
API key, and no test GEN. The UI says so on every verdict.

Studionet mode reads the deployed contract
`0x4657B33fc48a93f410Cb79162fE682541c595A5d` by default. Transaction hashes and
validator verdicts are in [ONCHAIN_PROOF.md](https://github.com/rowe14111-ctrl/terms-court/blob/main/ONCHAIN_PROOF.md).

Preset cases:

| Case | Story | Expected settlement |
| --- | --- | --- |
| A | Agent accepts Nimbus OCR v1. Delivery is JSON with confidence. Document deleted. | Release provider |
| B | Agent accepted v1. Provider claims v2 and delivers a plain text dump. | Refund agent |
| C | Agent accepted live Blocksee agent-terms v3. Provider charged for submitting the acceptance. | Refund agent |

Case C first tries Blocksee's live endpoints. If the network blocks that fetch,
the recorded fixture is used and labeled as recorded.

## Agent CLI

```bash
python3 -m pip install -r requirements.txt
python3 scripts/terms_court_cli.py verify-blocksee
python3 scripts/terms_court_cli.py pin --terms fixtures/demo/agent-terms-v1.json
python3 scripts/terms_court_cli.py run-case case-b --offline
```

See [SKILL.md](https://github.com/rowe14111-ctrl/terms-court/blob/main/SKILL.md) for the agent procedure.

## Tests

```bash
python3 -m pip install -r requirements.txt
python3 -m pytest tests/ -v
cd web && npm install && npm run build
```

The suite checks:

- raw SHA-256 of Blocksee `agent-terms-v3.json`
- ES256 / DID verification against the live Blocksee endpoints, with the
  recorded fixture as the offline path
- rejection of a tampered directory
- Case A release, Case B swap + v1 quote, Case C fees-clause refund
- contract source uses GenVM web fetch, strict hash consensus, and comparative
  jury consensus

## Studionet deployment

Networks:

| Network | RPC | Chain ID |
| --- | --- | --- |
| Studionet | `https://studio.genlayer.com/api` | 61999 |
| Studio Next | `https://studio-next.genlayer.com/api` | 61997 |

```bash
npm install -g genlayer
genlayer network set studionet
genlayer deploy --contract contracts/terms_court.py
```

Studio Next uses the same contract. Point the CLI at
`studio-next` / chain `61997` if that is the environment you are validating.

The Studionet deployment is
`0x4657B33fc48a93f410Cb79162fE682541c595A5d`. The UI fills that address in by
default. Switch the mode to Studionet to read the finalized Case A, B, and C
verdicts. Local simulation remains the labeled fallback and needs no Studio
account.

On-chain Case C can use the live Blocksee URLs directly, because GenVM can
fetch them. Cases A and B use the demo fixtures; host those JSON files at
public HTTPS URLs before submitting them to `create_agreement`, or pass the
fixture bodies and keep the hash pin.

Constructor: none. The contract starts empty.

## Internet Court Adjudicated level

Internet Court defines three trust levels. Terms Court implements
**Adjudicated**:

- The deal is guarded up front: the agent pins a Consenti hash and the test
  escrow is locked in the Intelligent Contract.
- The parties name the judge before delivery: GenLayer.
- A contested outcome produces a verdict from signed, hash-addressed evidence.
- The verdict moves the escrow. The model does not.

Basic trust would accept whatever terms URL the provider shows after the fact.
Guarded trust would pin the hash and stop. Adjudicated trust is the pin plus
an independent court that can still read the accepted document after a swap.

## Blocksee / Consenti facts used here

Verified against the live publisher on 26 Dec 2026:

- Directory: `https://blocksee.co/.well-known/agreements.json`
- Terms: `https://blocksee.co/.well-known/agreements/agent-terms-v3.json`
- Hash: `sha256:d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56`
- DID: `did:web:blocksee.co#terms-key-1` (P-256, ES256)
- Versioning clause: a revision does not alter any acceptance already recorded
  against an earlier version

The demo v1/v2 Nimbus OCR documents are Consenti-format fixtures. They exist so
the bait-and-switch stays reproducible if Blocksee publishes a later version.

## Logos

- Internet Court: `https://internetcourt.org/logos/tic-logo-red.svg`
- Blocksee: `https://internetcourt.org/partners/blocksee.svg`
- GenLayer: GenLayer Foundation brand kit, white logotype

## Safety

No hardcoded secrets. No paid API keys. No mainnet funds. Escrow amounts are
test units. The demo signing key used to generate the offline Nimbus
directories is discarded after fixture generation; only the public DID remains.
