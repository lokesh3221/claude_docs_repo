import os
import threading
import time
from typing import Optional, Tuple

import requests

from utils.timing import ms_since

SPRINKLR_TOKEN_URL = os.environ.get("CRM_TOKEN_URL") or os.environ.get("SPRINKLR_TOKEN_URL", "")
SPRINKLR_CLIENT_ID = os.environ.get("CRM_CLIENT_ID") or os.environ.get("SPRINKLR_CLIENT_ID", "")
SPRINKLR_CLIENT_SECRET = os.environ.get("CRM_CLIENT_SECRET") or os.environ.get("SPRINKLR_CLIENT_SECRET", "")

_sprinklr_token: Optional[str] = None
_sprinklr_refresh: Optional[str] = None
_sprinklr_expires: float = 0.0
_sprinklr_lock = threading.Lock()


def get_sprinklr_tokens() -> Tuple[str, str]:
    if not SPRINKLR_TOKEN_URL:
        raise RuntimeError("External CRM not configured — CRM_TOKEN_URL is empty")
    global _sprinklr_token, _sprinklr_refresh, _sprinklr_expires
    with _sprinklr_lock:
        if _sprinklr_token and time.time() < _sprinklr_expires - 60:
            return _sprinklr_token, _sprinklr_refresh or ""
        t0 = time.perf_counter()
        resp = requests.post(
            SPRINKLR_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "client_id": SPRINKLR_CLIENT_ID,
                "client_secret": SPRINKLR_CLIENT_SECRET,
                "grant_type": "client_credentials",
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        _sprinklr_token = data["access_token"]
        _sprinklr_refresh = data.get("refresh_token", "")
        _sprinklr_expires = time.time() + int(data.get("expires_in", 28799))
        print(
            f"[CRM] Token refreshed in {ms_since(t0)} | has_refresh={bool(_sprinklr_refresh)}",
            flush=True,
        )
        return _sprinklr_token, _sprinklr_refresh
