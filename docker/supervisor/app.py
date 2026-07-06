
from __future__ import annotations

import base64
import binascii
import json
import os
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler
from typing import Any, Callable, Iterator

from http_hardening import (
    BodyTooLargeError,
    BoundedThreadingHTTPServer,
    client_safe_error,
    read_request_body,
)
from session_auth import jwt_sub_from_authorization, resolve_storage_session_id

print(f"[Startup] Python {sys.version}", flush=True)

_SECRET_ID = os.environ.get("RUNTIME_CONFIG_SECRET_ID", "")
_config_ready = threading.Event()

def _load_runtime_config_background() -> None:
    if not _SECRET_ID:
        print("[Startup] RUNTIME_CONFIG_SECRET_ID not set — local-dev mode.", flush=True)
        _config_ready.set()
        return
    print(f"[Startup] Loading config from Secrets Manager: {_SECRET_ID}", flush=True)
    import boto3

    _sm = boto3.client(
        "secretsmanager",
        region_name=os.environ.get("AWS_REGION", "ap-south-1"),
    )
    try:
        _cfg = json.loads(_sm.get_secret_value(SecretId=_SECRET_ID)["SecretString"])
        for _key, _val in _cfg.items():
            os.environ.setdefault(_key, str(_val))
        print(f"[Startup] Loaded {len(_cfg)} config keys from Secrets Manager.", flush=True)
        if not os.environ.get("MODEL_ID") and os.environ.get("BEDROCK_MODEL_ID"):
            os.environ["MODEL_ID"] = os.environ["BEDROCK_MODEL_ID"]
    except Exception as exc:
        print(f"[Startup] WARNING: Could not load Secrets Manager config: {exc}", flush=True)
    finally:
        _config_ready.set()

threading.Thread(target=_load_runtime_config_background, daemon=True).start()

PORT = int(os.environ.get("PORT", "8080"))
REGION = os.environ.get("AWS_REGION", "ap-south-1")

def _allowed_origins() -> tuple[list[str], bool]:

    raw = os.environ.get("RCA_ALLOWED_ORIGINS", "")
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins, "*" in origins

_agent_init_lock = threading.Lock()
_agent_ready = False
_stream_query: Callable[..., Iterator[dict[str, Any]]] | None = None
_get_session_metrics: Callable[[str], dict | None] | None = None

def _init_supervisor() -> None:
    global _agent_ready, _stream_query, _get_session_metrics
    with _agent_init_lock:
        if _agent_ready:
            return
        print("[Startup] Loading supervisor agent (lazy)…", flush=True)
        import supervisor.agent as _agent_module
        from ddb_metrics_patch import patch_session_metrics
        from ddb_session_proxy import DynamoSessionDict

        _agent_module._session_messages = DynamoSessionDict()
        patch_session_metrics()
        from supervisor.agent import get_session_metrics, stream_query

        _stream_query = stream_query
        _get_session_metrics = get_session_metrics
        _agent_ready = True
        print("[Startup] Supervisor ready.", flush=True)

def _normalize_path(path: str) -> str:
    return path.split("?", 1)[0].rstrip("/") or "/"

def _decode_invocation_body(raw_body: bytes) -> bytes:
    if not raw_body:
        return raw_body
    text = raw_body.decode("utf-8", errors="replace").strip()
    if text.startswith("{") or text.startswith("["):
        return raw_body
    try:
        decoded = base64.b64decode(text, validate=True)
        if decoded:
            return decoded
    except (binascii.Error, ValueError):
        pass
    return raw_body

def _parse_invocation_request(raw_body: bytes) -> tuple[dict | None, str | None]:
    if not raw_body:
        return None, "Empty request body"
    body = _decode_invocation_body(raw_body)
    try:
        request = json.loads(body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON: {exc}"
    if not isinstance(request, dict):
        return None, "Request body must be a JSON object"
    nested = request.get("input")
    if isinstance(nested, dict):
        request = {**request, **nested}
    return request, None

class AgentHandler(BaseHTTPRequestHandler):

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def do_GET(self):
        path = _normalize_path(self.path)
        if path in ("/ping", "/health"):
            self._send_json(
                200,
                {"status": "Healthy", "time_of_last_update": int(time.time())},
            )
            return
        if path.startswith("/sessions/") and path.endswith("/metrics"):
            _init_supervisor()
            client_sid = path[len("/sessions/") : -len("/metrics")]
            user_sub = jwt_sub_from_authorization(self.headers.get("Authorization"))
            try:
                session_id = resolve_storage_session_id(
                    user_sub,
                    client_sid,
                    require_user=bool(_SECRET_ID),
                )
            except ValueError as exc:
                print(f"[Metrics] 400: {exc}", flush=True)
                self._send_json(400, {"error": str(exc)})
                return
            metrics = _get_session_metrics(session_id) if _get_session_metrics else None
            if metrics is None:
                self._send_json(404, {"error": f"No metrics recorded for session {session_id!r}"})
            else:
                self._send_json(200, metrics)
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:

            try:
                raw_body = read_request_body(self)
            except BodyTooLargeError as exc:
                self._send_json(413, {"error": str(exc)})
                return
            path = _normalize_path(self.path)
            if path == "/invocations":
                self._handle_invocations(raw_body)
            else:
                print(f"[HTTP] POST {self.path!r} -> 404", flush=True)
                self._send_json(404, {"error": "Not found"})
        except Exception as exc:

            try:
                self._send_json(500, client_safe_error(exc, context="POST"))
            except Exception:
                pass

    def _handle_invocations(self, raw_body: bytes) -> None:
        print(
            f"[Invocations] path={self.path!r} body_len={len(raw_body)} "
            f"content-type={self.headers.get('Content-Type')!r} "
            f"session-hdr={self.headers.get('X-Amzn-Bedrock-AgentCore-Runtime-Session-Id')!r}",
            flush=True,
        )
        request, err = _parse_invocation_request(raw_body)
        if err:
            print(f"[Invocations] 400: {err}", flush=True)
            self._send_json(400, {"error": err})
            return

        query = request.get("prompt") or request.get("query") or request.get("message", "")
        user_sub = jwt_sub_from_authorization(self.headers.get("Authorization"))
        try:
            session_id = resolve_storage_session_id(
                user_sub,
                request.get("session_id"),
                require_user=bool(_SECRET_ID),
            )
        except ValueError as exc:
            print(f"[Invocations] 400: {exc}", flush=True)
            self._send_json(400, {"error": str(exc)})
            return

        cancel_event = threading.Event()

        if not query or not query.strip():
            self._send_json(400, {"error": "Field 'prompt' (or 'query'/'message') is required."})
            return

        if _SECRET_ID and not _config_ready.wait(timeout=120):
            self._send_json(503, {"error": "Runtime config still loading; retry shortly."})
            return

        try:
            _init_supervisor()
        except Exception as exc:
            self._send_json(500, client_safe_error(exc, context="agent init"))
            return

        print(f"[Invocations] session={session_id} | query_len={len(query.strip())}", flush=True)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self._cors()
        self.end_headers()

        try:
            assert _stream_query is not None
            for event in _stream_query(query.strip(), session_id, cancel_event=cancel_event):
                self._write_sse(json.dumps(event), cancel_event)
            self._write_sse("[DONE]", cancel_event)
        except TimeoutError as exc:

            cancel_event.set()
            self._write_sse(json.dumps({"type": "error", "text": str(exc)}), cancel_event)
        except Exception as exc:

            cancel_event.set()
            payload = client_safe_error(exc, context="stream_query")
            self._write_sse(
                json.dumps({"type": "error", "text": payload["error"]}), cancel_event
            )

    def _write_sse(self, data: str, cancel_event: threading.Event | None = None) -> None:
        try:
            self.wfile.write(f"data: {data}\n\n".encode())
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            if cancel_event is not None:
                cancel_event.set()

    def _cors(self) -> None:
        origins, allow_any = _allowed_origins()
        origin = self.headers.get("Origin", "")
        if allow_any:
            allow = "*"
        elif origin and origin in origins:
            allow = origin
        else:
            allow = ""

        if allow:
            self.send_header("Access-Control-Allow-Origin", allow)
            if not allow_any:
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header(
                "Access-Control-Allow-Headers",
                "Content-Type, Authorization",
            )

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

def run() -> None:

    server = BoundedThreadingHTTPServer(("", PORT), AgentHandler)
    print("=" * 70, flush=True)
    print("RCA Diagnostic Agent — Production (AgentCore Runtime)", flush=True)
    print(f"  Listening : :{PORT}", flush=True)
    print(f"  Region    : {REGION}", flush=True)
    print(
        "  Endpoints : GET /ping (immediate), POST /invocations (SSE, lazy agent load)",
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
