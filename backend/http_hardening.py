from __future__ import annotations

import os
import threading
import traceback
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY_BYTES = 1 * 1024 * 1024

MAX_CONCURRENT_REQUESTS = int(os.environ.get("RCA_MAX_CONCURRENT_REQUESTS", "64"))

class BodyTooLargeError(Exception):
    pass

def read_request_body(handler: BaseHTTPRequestHandler) -> bytes:
    try:
        length = int(handler.headers.get("Content-Length", 0))
    except (TypeError, ValueError):
        length = 0
    if length > MAX_BODY_BYTES:
        raise BodyTooLargeError(
            f"Request body too large (limit {MAX_BODY_BYTES} bytes)"
        )
    if length <= 0:
        return b""
    return handler.rfile.read(length)

def client_safe_error(exc: BaseException, *, context: str = "") -> dict:
    error_id = uuid.uuid4().hex[:8]
    print(
        f"[Error {error_id}]{f' {context}:' if context else ''}\n"
        f"{''.join(traceback.format_exception(exc))}",
        flush=True,
    )
    return {"error": f"Internal error (ref: {error_id})"}

class BoundedThreadingHTTPServer(ThreadingHTTPServer):

    daemon_threads = True
    request_queue_size = 32

    connection_timeout = int(os.environ.get("RCA_CONNECTION_TIMEOUT_SECONDS", "900"))

    _BUSY_BODY = b'{"error": "Server busy, retry shortly"}'
    _BUSY_RESPONSE = (
        b"HTTP/1.1 503 Service Unavailable\r\n"
        b"Content-Type: application/json\r\n"
        + f"Content-Length: {len(_BUSY_BODY)}\r\n".encode()
        + b"Connection: close\r\n\r\n"
        + _BUSY_BODY
    )

    def __init__(self, *args, max_concurrent: int = MAX_CONCURRENT_REQUESTS, **kwargs):
        super().__init__(*args, **kwargs)
        self._request_slots = threading.BoundedSemaphore(max_concurrent)

    def process_request(self, request, client_address):
        if not self._request_slots.acquire(blocking=False):
            try:
                request.sendall(self._BUSY_RESPONSE)
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            request.settimeout(self.connection_timeout)
        except OSError:
            pass
        super().process_request(request, client_address)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()
