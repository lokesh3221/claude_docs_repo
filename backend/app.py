
import sys
print(f"[Startup] Python {sys.version}", flush=True)

import json
import os
import uuid
from http.server import BaseHTTPRequestHandler

from http_hardening import (
    BodyTooLargeError,
    BoundedThreadingHTTPServer,
    client_safe_error,
    read_request_body,
)

print("[Startup] Importing supervisor...", flush=True)
from supervisor import get_session_metrics, stream_query
print("[Startup] Supervisor imported successfully.", flush=True)

PORT = int(os.environ.get("PORT", "8080"))
REGION = os.environ.get("AWS_REGION", "ap-south-1")

_ALLOWED_ORIGINS_RAW = os.environ.get("RCA_ALLOWED_ORIGINS", "*")
ALLOWED_ORIGINS = [o.strip() for o in _ALLOWED_ORIGINS_RAW.split(",") if o.strip()]
ALLOW_ANY_ORIGIN = "*" in ALLOWED_ORIGINS

print(f"[Startup] Port={PORT} | Region={REGION}", flush=True)
print(f"[Startup] CORS: {'any (*)' if ALLOW_ANY_ORIGIN else ALLOWED_ORIGINS}", flush=True)

class AgentHandler(BaseHTTPRequestHandler):

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def do_GET(self):
        if self.path in ("/ping", "/health"):
            self._send_json(200, {"status": "healthy", "service": "rca-diagnostic-agent"})
        elif self.path.startswith("/sessions/") and self.path.endswith("/metrics"):
            session_id = self.path[len("/sessions/") : -len("/metrics")]
            metrics = get_session_metrics(session_id)
            if metrics is None:
                self._send_json(404, {"error": f"No metrics recorded for session {session_id!r}"})
            else:
                self._send_json(200, metrics)
        else:
            self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:

            try:
                raw_body = read_request_body(self)
            except BodyTooLargeError as exc:
                self._send_json(413, {"error": str(exc)})
                return

            if self.path == "/invocations":
                self._handle_invocations(raw_body)
            else:
                self._send_json(404, {"error": "Not found"})
        except Exception as exc:

            try:
                self._send_json(500, client_safe_error(exc, context="POST"))
            except Exception:
                pass

    def _handle_invocations(self, raw_body: bytes) -> None:
        try:
            request = json.loads(raw_body.decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._send_json(400, {"error": f"Invalid JSON: {exc}"})
            return

        query = request.get("prompt") or request.get("query") or request.get("message", "")
        session_id = request.get("session_id") or str(uuid.uuid4())

        if not query or not query.strip():
            self._send_json(400, {"error": "Field 'prompt' (or 'query'/'message') is required."})
            return

        print(f"[Invocations] session={session_id} | query={query[:120]}", flush=True)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self._cors()
        self.end_headers()

        try:
            for event in stream_query(query.strip(), session_id):
                self._write_sse(json.dumps(event))
            self._write_sse("[DONE]")
        except TimeoutError as exc:

            self._write_sse(json.dumps({"type": "error", "text": str(exc)}))
        except Exception as exc:

            payload = client_safe_error(exc, context="stream_query")
            self._write_sse(json.dumps({"type": "error", "text": payload["error"]}))

    def _write_sse(self, data: str) -> None:
        try:
            self.wfile.write(f"data: {data}\n\n".encode())
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _cors(self) -> None:
        origin = self.headers.get("Origin", "")
        if ALLOW_ANY_ORIGIN:
            allow = "*"
        elif origin and origin in ALLOWED_ORIGINS:
            allow = origin
        else:
            allow = ""

        if allow:
            self.send_header("Access-Control-Allow-Origin", allow)
            if not ALLOW_ANY_ORIGIN:
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self._cors()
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

    server = BoundedThreadingHTTPServer(("", PORT), AgentHandler)
    print("=" * 70, flush=True)
    print("RCA Diagnostic Agent — Local Dev Server", flush=True)
    print(f"  Listening : http://localhost:{PORT}", flush=True)
    print(f"  Region    : {REGION}", flush=True)
    print(
        "  Endpoints : GET /ping, GET /sessions/<id>/metrics, "
        "POST /invocations (SSE)",
        flush=True,
    )
    print("=" * 70, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Shutting down.", flush=True)
        server.shutdown()

if __name__ == "__main__":
    run()
