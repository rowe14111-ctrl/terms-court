"""Minimal GenLayer JSON-RPC helpers for Studionet and Studio Next reads."""

from __future__ import annotations

import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
READ_SCRIPT = ROOT / "scripts" / "genlayer_read.mjs"

NETWORKS = {
    "studionet": {
        "rpc": "https://studio.genlayer.com/api",
        "chain_id": 61999,
        "label": "Studionet",
    },
    "studio-next": {
        "rpc": "https://studio-next.genlayer.com/api",
        "chain_id": 61997,
        "label": "Studio Next",
    },
}


def rpc_call(rpc_url: str, method: str, params: list[Any] | None = None, timeout: float = 20.0) -> Any:
    payload = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or []}
    ).encode("utf-8")
    request = urllib.request.Request(
        rpc_url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "TermsCourt/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"GenLayer RPC {method} failed: {exc}") from exc
    if "error" in body:
        raise RuntimeError(f"GenLayer RPC {method} error: {body['error']}")
    return body.get("result")


def network_status(network: str) -> dict[str, Any]:
    info = NETWORKS[network]
    chain_hex = rpc_call(info["rpc"], "eth_chainId")
    chain_id = int(chain_hex, 16) if isinstance(chain_hex, str) else int(chain_hex)
    return {
        "network": network,
        "label": info["label"],
        "rpc": info["rpc"],
        "expected_chain_id": info["chain_id"],
        "chain_id": chain_id,
        "ok": chain_id == info["chain_id"],
    }


def read_contract(network: str, address: str, function_name: str, args: list[Any] | None = None) -> Any:
    """Read a contract view through genlayer-js.

    Studio `gen_call` expects ABI-encoded calldata. The Node helper uses the
    installed SDK so the demo does not reimplement that encoding.
    """
    if network not in NETWORKS:
        raise ValueError("network must be studionet or studio-next")
    if not READ_SCRIPT.is_file():
        return {"ok": False, "error": "scripts/genlayer_read.mjs is missing"}
    try:
        completed = subprocess.run(
            [
                "node",
                str(READ_SCRIPT),
                network,
                address,
                function_name,
                json.dumps(args or []),
            ],
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=45,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": f"GenLayer read helper failed: {exc}"}
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "unknown error").strip()
        return {"ok": False, "error": detail[-800:]}
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": "GenLayer read helper returned non-JSON output"}
    payload["method"] = "genlayer-js.readContract"
    return payload
