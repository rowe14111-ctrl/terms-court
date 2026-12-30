# Terms Court

**Which terms did I actually accept?**

Terms Court is an Internet Court Partner Demo Lab entry. An agent pins the
Consenti hash of the terms it accepted. If the provider later swaps in a quieter
revision, or breaches a clause in the accepted document, the court reads the
document that was accepted. A GenLayer Intelligent Contract fetches the terms,
recomputes SHA-256, and asks a validator jury to quote the clause that was
actually in force. Contract code, not the model, then refunds the agent or
releases the provider.

## Why GenLayer is essential

The dispute turns on two facts a normal server cannot settle alone. First, the
accepted terms and the provider's claimed terms are public documents whose bytes
can change after acceptance, so the court has to fetch them and hash them inside
consensus. Second, whether a delivery, fee, or retention clause was breached is
a reading of that accepted text, including the rule that a later revision does
not alter an earlier acceptance. GenLayer validators fetch the documents in
GenVM, agree on the hashes with strict equality, and re-run the jury under
comparative consensus. The quote is rejected unless it appears in the pinned
accepted body. Without that shared fetch and jury, the demo would be a local
opinion about a hash the provider could still replace.

## Reproduction

Repository: [https://github.com/rowe14111-ctrl/terms-court](https://github.com/rowe14111-ctrl/terms-court)

```bash
git clone https://github.com/rowe14111-ctrl/terms-court.git
cd terms-court
./scripts/run.sh
```

Open http://127.0.0.1:8787. Local simulation is the labeled fallback and needs
no key. Studionet mode reads the deployed contract
`0x4657B33fc48a93f410Cb79162fE682541c595A5d`.

```bash
python3 -m pytest -q
node scripts/genlayer_read.mjs studionet 0x4657B33fc48a93f410Cb79162fE682541c595A5d get_verdict '["2"]'
```

Case B on Studionet returns `REFUND_AGENT` and the quote
`A plain text dump is not delivery.`

## Evidence

- Contract: `0x4657B33fc48a93f410Cb79162fE682541c595A5d` on Studionet, chain 61999
- Explorer: https://explorer-studio.genlayer.com/address/0x4657B33fc48a93f410Cb79162fE682541c595A5d
- Deploy tx: `0x939e73e86996d0733cd8a1d24cab44a98bcc1484b7261b1a09845f01b097b51d`
- Case A adjudicate: `0x277537478fcd165c972546dd794298511659e5a905c982267889b5f2c2af952a` → `RELEASE_PROVIDER`
- Case B adjudicate: `0x81e7b291b0cd09352c2b0a8fac3675e6ae22bd2a282357e2f49808d4573d72f2` → `REFUND_AGENT`
- Case C adjudicate: `0x86276b62256347816a903beab0c9dacd1ebd71a8a9508edde94e95ab04a8ed38` → `REFUND_AGENT`
- Full hashes and validator output: [ONCHAIN_PROOF.md](https://github.com/rowe14111-ctrl/terms-court/blob/main/ONCHAIN_PROOF.md)
- Repository: [https://github.com/rowe14111-ctrl/terms-court](https://github.com/rowe14111-ctrl/terms-court)
- Contract source: [contracts/terms_court.py](https://github.com/rowe14111-ctrl/terms-court/blob/main/contracts/terms_court.py)
- Deployment record: [deployments/studionet.json](https://github.com/rowe14111-ctrl/terms-court/blob/main/deployments/studionet.json)
- Demo script: [video/SCRIPT.md](https://github.com/rowe14111-ctrl/terms-court/blob/main/video/SCRIPT.md)
- Landscape video: [video/terms-court-case-b-1920x1080.mp4](video/terms-court-case-b-1920x1080.mp4) · [GitHub](https://github.com/rowe14111-ctrl/terms-court/blob/main/video/terms-court-case-b-1920x1080.mp4)
- Vertical video: [video/terms-court-case-b-1080x1920.mp4](video/terms-court-case-b-1080x1920.mp4) · [GitHub](https://github.com/rowe14111-ctrl/terms-court/blob/main/video/terms-court-case-b-1080x1920.mp4)

Nothing has been submitted to the Partner Demo Lab portal. The owner reviews first.
