# Terms Court contract

Deploy `terms_court.py` to Studionet or Studio Next.

```bash
genlayer network set studionet
genlayer deploy --contract contracts/terms_court.py
```

Public methods:

- `create_agreement(buyer, provider, accepted_terms_url, consenti_directory_url, accepted_terms_hash, accepted_terms_body, escrow_amount, statement)`
- `file_dispute(agreement_id, claimed_terms_url, claimed_terms_body, evidence)`
- `adjudicate(agreement_id)`
- `get_agreement(agreement_id)`
- `get_accepted_terms(agreement_id)`
- `get_verdict(agreement_id)`
- `get_evidence_hashes(agreement_id)`
- `list_agreements()`
