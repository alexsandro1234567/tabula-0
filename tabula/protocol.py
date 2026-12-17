"""Agent protocol.

A TABULA-0 agent is an interactive process, not a text prompt.  The same
three methods can be exposed over HTTP by a model endpoint:

    POST /reset  {"spec": {...}}          -> {"ok": true}
    POST /act    {"observation": {...}}   -> {"action": {...}}
    POST /meta   {"question": {...}}      -> {"answer": {...}}

The local Agent protocol is deliberately tiny so open-weight and closed
models can be evaluated with the same harness.
"""
from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, Protocol


class Agent(Protocol):
    def reset(self, spec: Dict[str, Any]) -> None:
        ...

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        ...

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        ...


class RemoteAgent:
    """Client for an HTTP agent endpoint."""

    def __init__(self, base_url: str, timeout: float = 60.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + path,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def reset(self, spec: Dict[str, Any]) -> None:
        self._post("/reset", {"spec": spec})

    def act(self, observation: Dict[str, Any]) -> Dict[str, Any]:
        return self._post("/act", {"observation": observation})

    def meta(self, question: Dict[str, Any]) -> Dict[str, Any]:
        return self._post("/meta", {"question": question})
