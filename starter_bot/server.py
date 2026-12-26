"""The protocol server (jass-arena/1) on the standard library: GET /v1/info, GET /healthz, POST /v1/act.

Each POST /v1/act is one decision with everything the seat may see; the server keeps no state between requests.
Any language works the same way: answer {"action": <one of legal_actions>} within `time_budget_ms`.
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable

from . import strategy

PROTOCOL, RULESET = "jass-arena/1", "schieber-dup/1"
MAX_BODY_BYTES = 256 * 1024  # a request is a few KB; refuse anything far larger


def make_server(host: str, port: int, *, name: str, version: str, act: Callable[[dict], str] = strategy.act,
                extra_info: Callable[[], dict] | None = None, extra_get: dict[str, Callable[[], dict]] | None = None,
                max_concurrency: int | None = None) -> ThreadingHTTPServer:
    """A threaded server for `act`. `extra_info()` is added to every answer's `info` (at most 4 KB, kept in the
    benchmark's private records); `extra_get` serves more JSON endpoints (the egress probe)."""
    info = {"name": name, "version": version, "protocols": [PROTOCOL], "rulesets": [RULESET], "deterministic": True,
            "max_concurrency": max_concurrency or min(8, os.cpu_count() or 1)}
    extra_get = extra_get or {}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"  # keep-alive: the runner reuses connections

        def _send(self, status: int, payload: dict | None = None) -> None:
            body = json.dumps(payload).encode() if payload is not None else b""
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            path = self.path.split("?")[0]
            if path == "/v1/info":
                self._send(200, info)
            elif path == "/healthz":
                self._send(200, {"ok": True})
            elif path in extra_get:
                self._send(200, extra_get[path]())
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):  # noqa: N802
            if self.path.split("?")[0] != "/v1/act":
                self._send(404, {"error": "not found"})
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                self.close_connection = True
                self._send(413, {"error": "request too large"})
                return
            try:
                obs = json.loads(self.rfile.read(length))
                legal = obs["legal_actions"]
            except (ValueError, KeyError, TypeError):
                self._send(400, {"error": "expected a jass-arena/1 request"})
                return
            action = act(obs)
            self._send(200, {"action": action if action in legal else legal[0],
                             **({"info": extra_info()} if extra_info else {})})

        def log_message(self, *args):  # one line per decision would flood the logs
            pass

    return ThreadingHTTPServer((host, port), Handler)
