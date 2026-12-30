import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = (ROOT / "contracts/terms_court.py").read_text(encoding="utf-8")


def test_contract_uses_genlayer_web_hash_and_jury_consensus():
    assert "class TermsCourt(gl.Contract)" in CONTRACT
    assert "gl.nondet.web.get" in CONTRACT
    assert "hashlib.sha256" in CONTRACT
    assert "gl.eq_principle.strict_eq" in CONTRACT
    assert "gl.eq_principle.prompt_comparative" in CONTRACT
    assert "gl.nondet.exec_prompt" in CONTRACT
    assert "REFUND_AGENT" in CONTRACT
    assert "RELEASE_PROVIDER" in CONTRACT
    assert "UNDETERMINED" in CONTRACT
    assert "def create_agreement" in CONTRACT
    assert "def file_dispute" in CONTRACT
    assert "def adjudicate" in CONTRACT
    assert "def get_verdict" in CONTRACT
    assert "A revision does not alter" in CONTRACT or "later revision does not alter" in CONTRACT
    # Settlement is contract code, after the jury returns.
    adjudicate = CONTRACT.split("def adjudicate", 1)[1]
    assert adjudicate.index("prompt_comparative") < adjudicate.index('outcome = "REFUND_AGENT"')


def test_cli_pin_and_offline_cases():
    pin = subprocess.run(
        [sys.executable, "scripts/terms_court_cli.py", "pin", "--terms", "fixtures/demo/agent-terms-v1.json"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    pinned = json.loads(pin.stdout)
    manifest = json.loads((ROOT / "fixtures/manifest.json").read_text())
    assert pinned["accepted_terms_hash"] == manifest["demo_v1_hash"]

    for case_id, outcome in (("case-a", "RELEASE_PROVIDER"), ("case-b", "REFUND_AGENT"), ("case-c", "REFUND_AGENT")):
        run = subprocess.run(
            [sys.executable, "scripts/terms_court_cli.py", "run-case", case_id, "--offline"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        summary = json.loads(run.stdout)
        assert summary["outcome"] == outcome
        assert summary["matched_expectation"] is True

    verify = subprocess.run(
        [sys.executable, "scripts/terms_court_cli.py", "verify-blocksee", "--offline"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(verify.stdout)
    assert report["ok"] is True
    assert report["signature"]["verified"] is True
