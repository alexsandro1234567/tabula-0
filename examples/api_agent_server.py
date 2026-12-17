"""Minimal HTTP wrapper for the TABULA-0 agent protocol.

Run:
    python examples/api_agent_server.py --port 8765
Then:
    python -m tabula.cli remote --url http://127.0.0.1:8765 --levels 4 --families T1
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tabula import RandomAgent  # noqa: E402


class AgentHandler(BaseHTTPRequestHandler):
    agent = RandomAgent(seed=0)

    def _send(self, payload: Dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send({"error": "invalid json"}, 400)
            return
        if self.path == "/reset":
            self.agent.reset(body.get("spec", {}))
            self._send({"ok": True})
        elif self.path == "/act":
            self._send(self.agent.act(body.get("observation", {})))
        elif self.path == "/meta":
            self._send(self.agent.meta(body.get("question", {})))
        else:
            self._send({"error": "not found"}, 404)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), AgentHandler)
    print(f"agent endpoint: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
