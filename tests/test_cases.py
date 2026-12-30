from terms_court.settlement import REFUND_AGENT, RELEASE_PROVIDER, UNDETERMINED, settle
from terms_court.simulator import run_case, run_custom


def test_case_a_releases_provider():
    result = run_case("case-a", live_blocksee=False)
    verdict = result["verdict"]
    assert verdict["outcome"] == RELEASE_PROVIDER
    assert verdict["terms_swapped"] is False
    assert verdict["accepted_hash_valid"] is True
    assert verdict["release_to_provider"] == 100
    assert verdict["refund_to_agent"] == 0
    assert result["matched_expectation"] is True


def test_case_b_detects_swap_and_quotes_v1_delivery_clause():
    result = run_case("case-b", live_blocksee=False)
    verdict = result["verdict"]
    assert verdict["outcome"] == REFUND_AGENT
    assert verdict["terms_swapped"] is True
    assert verdict["refund_to_agent"] == 100
    assert verdict["release_to_provider"] == 0
    assert verdict["jury"]["breached_clause_id"] == "delivery"
    assert verdict["jury"]["verbatim_quote"] == "A plain text dump is not delivery."
    accepted = result["material"]["accepted_terms"]
    delivery = next(c["text"] for c in accepted["clauses"] if c["id"] == "delivery")
    assert verdict["jury"]["verbatim_quote"] in delivery
    # v2 must not be the document the jury quotes.
    claimed = result["material"]["claimed_terms"]
    claimed_delivery = next(c["text"] for c in claimed["clauses"] if c["id"] == "delivery")
    assert verdict["jury"]["verbatim_quote"] not in claimed_delivery
    assert result["matched_expectation"] is True


def test_case_c_live_or_recorded_blocksee_fee_breach():
    result = run_case("case-c", live_blocksee=True)
    verdict = result["verdict"]
    assert verdict["outcome"] == REFUND_AGENT
    assert verdict["terms_swapped"] is False
    assert verdict["accepted_hash_valid"] is True
    assert verdict["jury"]["breached_clause_id"] == "fees"
    assert (
        verdict["jury"]["verbatim_quote"]
        == "Signing, verifying, and submitting an acceptance of these terms are free."
    )
    assert result["material"]["blocksee"]["ok"] is True
    assert result["matched_expectation"] is True


def test_settlement_blocks_fabricated_quote():
    terms = '{"clauses":[{"id":"delivery","text":"A plain text dump is not delivery."}]}'
    jury = {
        "provider_breached": True,
        "undetermined": False,
        "breached_clause_id": "delivery",
        "verbatim_quote": "This sentence was never in the accepted terms.",
    }
    money = settle(
        escrow_amount=100,
        accepted_hash_valid=True,
        terms_swapped=False,
        jury=jury,
        accepted_terms_body=terms,
        accepted_terms_doc={"clauses": [{"id": "delivery", "text": "A plain text dump is not delivery."}]},
    )
    assert money["fabrication_blocked"] is True
    assert money["outcome"] == UNDETERMINED
    assert money["escrow_held"] == 100


def test_custom_compliant_path():
    body = ( __import__("pathlib").Path(__file__).resolve().parents[1] / "fixtures/demo/agent-terms-v1.json").read_text()
    result = run_custom(
        {
            "accepted_terms_body": body,
            "claimed_terms_body": body,
            "evidence": 'Returned {"confidence":0.91,"text":"ok"}. Document deleted. No retention.',
            "escrow_amount": 50,
        }
    )
    assert result["verdict"]["outcome"] == RELEASE_PROVIDER
    assert result["verdict"]["release_to_provider"] == 50
