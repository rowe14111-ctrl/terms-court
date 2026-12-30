"""Local HTTP server for the Terms Court demo. No API keys required."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from terms_court.cases import list_cases, load_case
from terms_court.consenti import verify_blocksee
from terms_court.deployment import load_deployment, read_onchain_hearing
from terms_court.genlayer_rpc import NETWORKS, network_status, read_contract
from terms_court.hashes import format_terms_hash, sha256_hex
from terms_court.simulator import run_case, run_custom

ROOT = Path(__file__).resolve().parents[1]
WEB_DIST = ROOT / "web" / "dist"
WEB_PUBLIC = ROOT / "web" / "public"


class Handler(BaseHTTPRequestHandler):
    server_version = "TermsCourt/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print("[%s] %s" % (self.log_date_time_string(), fmt % args))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send(204, b"", "text/plain")

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in ("/favicon.ico", "/favicon.svg"):
            icon = WEB_DIST / "favicon.svg"
            if not icon.is_file():
                icon = WEB_PUBLIC / "favicon.svg"
            if icon.is_file():
                self._send(200, icon.read_bytes(), "image/svg+xml")
                return
        if parsed.path == "/api/health":
            self._json({"ok": True, "service": "terms-court"})
            return
        if parsed.path == "/api/cases":
            self._json({"cases": list_cases()})
            return
        if parsed.path == "/api/verify/blocksee":
            query = parse_qs(parsed.query)
            live = query.get("live", ["1"])[0] != "0"
            try:
                self._json(verify_blocksee(live=live))
            except Exception as exc:  # noqa: BLE001
                self._json({"ok": False, "error": str(exc)}, status=502)
            return
        if parsed.path == "/api/deployment":
            self._json(load_deployment())
            return
        if parsed.path == "/api/networks":
            statuses = []
            for name in NETWORKS:
                try:
                    statuses.append(network_status(name))
                except Exception as exc:  # noqa: BLE001
                    statuses.append({"network": name, "ok": False, "error": str(exc)})
            self._json({"networks": statuses})
            return
        if parsed.path.startswith("/api/fixture/"):
            rel = parsed.path[len("/api/fixture/") :]
            path = (ROOT / "fixtures" / rel).resolve()
            if not str(path).startswith(str((ROOT / "fixtures").resolve())) or not path.is_file():
                self._json({"error": "fixture not found"}, status=404)
                return
            data = path.read_bytes()
            self._send(200, data, "application/json; charset=utf-8")
            return
        self._static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._json({"error": "invalid JSON"}, status=400)
            return

        if parsed.path == "/api/onchain/hearing":
            try:
                case_id = payload.get("case_id") or ""
                network = payload.get("network") or "studionet"
                address = payload.get("address") or None
                if network not in NETWORKS:
                    raise ValueError("network must be studionet or studio-next")
                self._json(read_onchain_hearing(case_id, network=network, address=address))
            except Exception as exc:  # noqa: BLE001
                self._json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/simulate":
            try:
                case_id = payload.get("case_id")
                if case_id:
                    live = bool(payload.get("live_blocksee", True))
                    self._json(run_case(case_id, live_blocksee=live))
                else:
                    self._json(run_custom(payload))
            except Exception as exc:  # noqa: BLE001
                self._json({"error": str(exc)}, status=400)
            return

        if parsed.path == "/api/hash":
            body = payload.get("body") or ""
            self._json({"sha256": format_terms_hash(sha256_hex(body))})
            return

        if parsed.path == "/api/genlayer/read":
            try:
                network = payload.get("network") or "studionet"
                address = payload.get("address") or ""
                function_name = payload.get("function_name") or "list_agreements"
                args = payload.get("args") or []
                if network not in NETWORKS:
                    raise ValueError("network must be studionet or studio-next")
                if not address:
                    raise ValueError("contract address is required")
                self._json(read_contract(network, address, function_name, args))
            except Exception as exc:  # noqa: BLE001
                self._json({"ok": False, "error": str(exc)}, status=400)
            return

        self._json({"error": "not found"}, status=404)

    def _static(self, path: str) -> None:
        if path == "/":
            path = "/index.html"
        candidates = []
        if WEB_DIST.exists():
            candidates.append(WEB_DIST / path.lstrip("/"))
        candidates.append(WEB_PUBLIC / path.lstrip("/"))
        for candidate in candidates:
            resolved = candidate.resolve()
            allowed_roots = [WEB_DIST.resolve(), WEB_PUBLIC.resolve()]
            if any(str(resolved).startswith(str(root)) for root in allowed_roots if root.exists()):
                if resolved.is_file():
                    content_type = mimetypes.guess_type(str(resolved))[0] or "application/octet-stream"
                    self._send(200, resolved.read_bytes(), content_type)
                    return
        if path == "/index.html" and not WEB_DIST.exists():
            self._send(
                503,
                b"Web build missing. Run: cd web && npm install && npm run build",
                "text/plain; charset=utf-8",
            )
            return
        self._json({"error": "not found"}, status=404)

    def _json(self, payload: Any, status: int = 200) -> None:
        data = json.dumps(payload, default=str).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _send(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "content-type")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)


def serve(host: str = "127.0.0.1", port: int = 8787) -> None:
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"Terms Court listening on http://{host}:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    serve()
