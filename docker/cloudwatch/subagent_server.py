from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler

from subagent_bootstrap import (
    BodyTooLargeError,
    BoundedThreadingHTTPServer,
    bootstrap,
    client_safe_error,
    read_request_body,
)

bootstrap("cloudwatch")

from subagents.cloudwatch.agent import CloudWatchSubagent

PORT = int(os.environ.get("PORT", "8080"))
_agent = CloudWatchSubagent()

class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path in ("/ping", "/health"):
            self._json(200, {"status": "healthy", "service": "cloudwatch-subagent"})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path == "/invocations":
            self._handle_invocation()
        else:
            self._json(404, {"error": "not found"})

    def _handle_invocation(self) -> None:

        try:
            raw_body = read_request_body(self)
        except BodyTooLargeError as exc:
            self._json(413, {"error": str(exc)})
            return
        try:
            task = json.loads(raw_body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._json(400, {"error": "Request body must be valid JSON"})
            return

        try:
            result = _agent.run(task)
            body = result.model_dump_json().encode("utf-8")
        except Exception as exc:

            body = json.dumps(client_safe_error(exc, context="invocation")).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args) -> None:
        if "/ping" not in fmt and "/health" not in fmt:
            print(f"[HTTP] {self.address_string()} — {fmt % args}", flush=True)

if __name__ == "__main__":

    server = BoundedThreadingHTTPServer(("", PORT), Handler)
    print(f"[CloudWatch] Subagent server listening on port {PORT}", flush=True)
    server.serve_forever()
