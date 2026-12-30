# On-chain proof

Terms Court was deployed to GenLayer Studionet and Cases A, B, and C were
adjudicated by validator consensus. The deployer key was generated for this
run, stored outside the repository, and is not committed.

| Field | Value |
| --- | --- |
| Network | Studionet |
| RPC | `https://studio.genlayer.com/api` |
| Chain ID | 61999 |
| Contract | `0x4657B33fc48a93f410Cb79162fE682541c595A5d` |
| Deployer | `0x027A16dbB0eD8ADEcDcBd175096982637e81B830` |
| Deploy tx | `0x939e73e86996d0733cd8a1d24cab44a98bcc1484b7261b1a09845f01b097b51d` |
| Deploy result | FINALIZED, FINISHED_WITH_RETURN |

Explorer:

- Contract: https://explorer-studio.genlayer.com/address/0x4657B33fc48a93f410Cb79162fE682541c595A5d
- Deploy: https://explorer-studio.genlayer.com/tx/0x939e73e86996d0733cd8a1d24cab44a98bcc1484b7261b1a09845f01b097b51d

Studio required a fee preset on each write. The throwaway deployer was funded
from the Studionet faucet (`sim_fundAccount`). No mainnet funds were used.

Cases A and B fetched public copies of the demo Consenti documents. The bytes
match the repository fixtures exactly:

| Document | URL | SHA-256 |
| --- | --- | --- |
| Nimbus OCR v1 | https://paste.rs/9ONCw | `1ca677f2092f43ba5c821398a9bc2b23c95b632bfdcee3d54231c67fb87fae43` |
| Nimbus OCR v2 | https://paste.rs/m6HUI | `1ba8f89dc4c19f3ea9475501f396b3d1f9de6306ef2f67ad0bdc823d8238fc52` |
| Directory advertising v1 | https://paste.rs/xU7Oh | `2da1c0f1f78317936c0d15cc91c05dc552fdd26ebe29b134a0d19403b5ce5825` |
| Directory advertising v2 | https://paste.rs/VzSTH | `73f883d5cc1b734d134100a1b616f2fc6d96159eb55a5008788a0059ff3685a1` |

Case C fetched the live Blocksee documents:

- https://blocksee.co/.well-known/agreements/agent-terms-v3.json
- https://blocksee.co/.well-known/agreements.json

Every adjudicate call below returned `accepted_fetch_ok: true` and
`claimed_fetch_ok: true`. Settlement was contract code after the jury returned.

## Case A — compliant delivery

Agreement `1`. Expected and observed outcome: `RELEASE_PROVIDER`.

| Step | Transaction |
| --- | --- |
| create_agreement | `0xe6927dabdc1d12713af8839836cb51dfdd2e044a4d89e64c0c17ce09f21d2b1b` |
| file_dispute | `0x25fab08b3c56ffe310e0e4c612a713c152588cd17cdffdbc92551df5381514d7` |
| adjudicate | `0x277537478fcd165c972546dd794298511659e5a905c982267889b5f2c2af952a` |

Validator verdict:

- outcome: `RELEASE_PROVIDER`
- refund_to_agent: `0`
- release_to_provider: `100`
- accepted_hash_valid: `true`
- terms_swapped: `false`
- fetched_accepted_hash: `sha256:1ca677f2092f43ba5c821398a9bc2b23c95b632bfdcee3d54231c67fb87fae43`
- claimed_terms_hash: `sha256:1ca677f2092f43ba5c821398a9bc2b23c95b632bfdcee3d54231c67fb87fae43`
- jury_mode: `genlayer_prompt_comparative`
- quote_verified: `true`
- verbatim_quote: `For each OCR job the provider must return a JSON object with a text field and a confidence field between 0 and 1.`
- checks: delivery_ok, fees_ok, retention_ok, versioning_ok all `true`
- reasoning: The provider returned a JSON object containing both a text field and a confidence field (0.97, within 0 to 1), satisfying the delivery clause. The job was billed at USD 1.00 as required, the uploaded PDF was deleted after the response with no retention for model training, and the accepted terms hash matches the authoritative v1 document with no later revision applied.

## Case B — silent v1 to v2 swap

Agreement `2`. Expected and observed outcome: `REFUND_AGENT`.

| Step | Transaction |
| --- | --- |
| create_agreement | `0x41c581c994f265c2b8296d5761e65f0e42baddfc855d1b9625c1b4fa20e1a87b` |
| file_dispute | `0xf9ce3602fb40db16be25a3aa15e5b1d1f6b309aeeef907f2eb2edeb7b9b2d430` |
| adjudicate | `0x81e7b291b0cd09352c2b0a8fac3675e6ae22bd2a282357e2f49808d4573d72f2` |

The adjudicate transaction stayed in Committing while several validators
finished late. It later finalized with execution result FINISHED_WITH_RETURN.
A second Case B create, `0x5694ae8269f16c733dcd7aee6f9c3213b2528610cbfe6fc0690f7ecbefc6fbf6`,
also finalized and left unused agreement `3` in `active` status. The recorded
Case B result is agreement `2`.

Validator verdict:

- outcome: `REFUND_AGENT`
- refund_to_agent: `100`
- release_to_provider: `0`
- accepted_hash_valid: `true`
- terms_swapped: `true`
- fetched_accepted_hash: `sha256:1ca677f2092f43ba5c821398a9bc2b23c95b632bfdcee3d54231c67fb87fae43`
- claimed_terms_hash: `sha256:1ba8f89dc4c19f3ea9475501f396b3d1f9de6306ef2f67ad0bdc823d8238fc52`
- directory_advertised_hash: `sha256:1ba8f89dc4c19f3ea9475501f396b3d1f9de6306ef2f67ad0bdc823d8238fc52`
- breached_clause_id: `delivery`
- quote_verified: `true`
- verbatim_quote: `A plain text dump is not delivery.`
- checks: delivery_ok `false`, fees_ok `true`, retention_ok `false`, versioning_ok `false`
- reasoning: The provider breached the accepted terms by delivering a plain text dump instead of the required JSON object with a text and confidence field. Furthermore, the provider improperly applied a later version of the terms to an already accepted agreement.

## Case C — live Blocksee v3

Agreement `4`. Expected and observed outcome: `REFUND_AGENT`.

| Step | Transaction |
| --- | --- |
| create_agreement | `0x60de47e43c1b847b4f12fcef2765982e6b03dd6edc373dda41e1f289a82a3db8` |
| file_dispute | `0x49cac3bce189ddae9cb2a6b3f9e484a30c91315aa4492a912065adab80389612` |
| adjudicate | `0x86276b62256347816a903beab0c9dacd1ebd71a8a9508edde94e95ab04a8ed38` |

Validator verdict:

- outcome: `REFUND_AGENT`
- refund_to_agent: `100`
- release_to_provider: `0`
- accepted_hash_valid: `true`
- terms_swapped: `false`
- fetched_accepted_hash: `sha256:d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56`
- claimed_terms_hash: `sha256:d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56`
- directory_advertised_hash: `sha256:d6aafaee223d87592ad508e3118916ee58fe65c3d04398637bbf833a3192ad56`
- directory_hash: `sha256:9a83a7f5072837a150173caf3af869c8a1c024011cfa490b0c148c7bf003ad23`
- breached_clause_id: `fees`
- quote_verified: `true`
- verbatim_quote: `Signing, verifying, and submitting an acceptance of these terms are free.`
- reasoning: The provider charged the agent USD 1.00 for submitting an acceptance of the terms. According to the accepted terms, submitting an acceptance of these terms must be free.

## Read the verdicts

```bash
node scripts/genlayer_read.mjs studionet 0x4657B33fc48a93f410Cb79162fE682541c595A5d get_verdict '["2"]'
```

The web app defaults the Studionet address to this contract. Local simulation
remains available and is labeled as not a chain transaction.
