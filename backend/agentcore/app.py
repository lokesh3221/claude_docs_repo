#!/usr/bin/env python3

import sys
print(f"[Startup] Python {sys.version}", flush=True)

import os
import json
import uuid
from http.server import HTTPServer, BaseHTTPRequestHandler

print("[Startup] Importing agent (loads Secrets Manager config)...", flush=True)
from agent import handle_query
from utils.cognito_auth import validate_cognito_token
print("[Startup] Agent imported successfully.", flush=True)

PORT   = int(os.environ["PORT"])
REGION = os.environ["AWS_REGION"]

print(f"[Startup] Port={PORT} | Region={REGION}", flush=True)


class AgentHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/ping", "/health"):
            self._send_json(200, {"status": "healthy", "service": "support-chatbot"})
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:
            length   = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(length)

            if self.path == "/invocations":
                self._handle_invocations(raw_body)
            else:
                self._send_json(404, {"error": "Not found"})

        except Exception as exc:
            import traceback
            traceback.print_exc()
            self._send_json(500, {"error": str(exc)})

    def _handle_invocations(self, raw_body: bytes):
        try:
            request = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._send_json(400, {"error": f"Invalid JSON: {exc}"})
            return

        query = request.get("prompt") or request.get("query", "")

        session_id    = request.get("session_id")
        context       = request.get("context") or {}
        reference_id = (
            request.get("reference_id")
            or context.get("account_id")
            or context.get("reference_id")
            or request.get("vin")
            or context.get("vin")
            or ""
        ).strip()
        mobile_number = (
            request.get("mobile_number")
            or context.get("mobile_number")
            or context.get("mobile")
            or ""
        ).strip()
        auth_token    = (request.get("auth_token") or context.get("auth_token") or "").strip()

        if not auth_token or not validate_cognito_token(auth_token):
            self._send_json(200, {
                "answer": "Authentication required. Please log in again to continue.",
                "auth_failed": True,
            })
            return

        if not session_id:
            session_id = str(uuid.uuid4())
            print(f"[Invocations] No session_id provided — generated: {session_id}", flush=True)

        if not query or not query.strip():
            self._send_json(400, {"error": "Field 'prompt' (or 'query') is required and must not be empty."})
            return

        print(f"[Invocations] session={session_id} | ref={reference_id or '-'} | mobile={mobile_number or '-'} | auth={'yes' if auth_token else 'no'} | query={query[:120]}", flush=True)

        result = handle_query(
            query=query.strip(),
            session_id=session_id,
            vin=reference_id,
            mobile_number=mobile_number,
            auth_token=auth_token,
            context=context if isinstance(context, dict) else {},
        )

        self._send_json(200, result)

    def _send_json(self, status: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError) as e:
            print(f"[HTTP] Client disconnected: {e}", flush=True)
        except Exception as e:
            err = str(e).lower()
            if "bad request version" in err or "malformed" in err:
                print(f"[HTTP] Ignoring malformed request: {e}", flush=True)
            else:
                raise

    def log_message(self, fmt, *args):
        if "/ping" not in fmt and "/health" not in fmt:
            print(f"[HTTP] {self.address_string()} — {fmt % args}", flush=True)


def run():
    server = HTTPServer(("", PORT), AgentHandler)
    print("=" * 70, flush=True)
    print("Support Chatbot - AgentCore Runtime", flush=True)
    print(f"  Listening on port : {PORT}", flush=True)
    print(f"  Region            : {REGION}", flush=True)
    print(f"  Model             : {os.environ['MODEL_ID']}", flush=True)
    print("  Endpoints:", flush=True)
    print(f"    GET  /ping        — health check", flush=True)
    print(f"    POST /invocations — agent query", flush=True)
    print("=" * 70, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Shutting down.", flush=True)
        server.shutdown()


if __name__ == "__main__":
    run()

